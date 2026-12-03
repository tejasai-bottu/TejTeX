import logging
import os
import re
import signal
import subprocess
from pathlib import Path

from . import furniture, geometry, layout, pdfmap, synctex, typeset
from .compiler import paths, read_doc, write_doc
from .errors import Exit, TejtexError

log = logging.getLogger("tejtex")
MODES = {"pdflatex": "-pdf", "xelatex": "-pdfxe", "lualatex": "-pdflua"}
MAGIC = re.compile(r"%\s*!\s*TEX\s+(?:TS-)?program\s*=\s*([\w-]+)", re.I)
ERR = re.compile(r"^(!.*|\S+:\d+: .*)$", re.M)
USED = "\\ifdefined\\AddToHook\\AddToHook{class/before}"
PRETEX = "-usepretex=" + USED + "{\\input{tejtex-probe}}\\fi"
TEX = Path(__file__).parent / "tex"


def engine(src):
    with open(src, encoding="utf-8", errors="replace") as f:
        for i, line in enumerate(f):
            if i == 20:
                break
            m = MAGIC.search(line)
            if m:
                return m[1].lower()
    return None


def rcfiles(src):
    home = Path.home()
    xdg = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
    files = [src.parent / "latexmkrc", src.parent / ".latexmkrc", home / ".latexmkrc", xdg / "latexmk" / "latexmkrc"]
    return [f for f in files if f.is_file()]


def command(src, cfg, probe=True, force=False):
    cmd = [cfg.latexmk, "-interaction=nonstopmode", "-file-line-error"]
    if probe:
        cmd += [PRETEX, "-synctex=1"]
    if force:
        cmd.append("-g")
    e = cfg.engine or engine(src)
    if e in MODES:
        cmd.append(MODES[e])
    elif e:
        log.warning("%s: unknown TeX program '%s' in the magic comment; using pdflatex", src.name, e)
        cmd.append("-pdf")
    elif not rcfiles(src):
        cmd.append("-pdf")
    cmd.append(src.name)
    return cmd


def stop(p):
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
    else:
        os.killpg(p.pid, signal.SIGKILL)
    p.communicate()


def run(cmd, cwd, timeout):
    log.debug("running %s in %s", " ".join(cmd), cwd)
    kw = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
    env = dict(os.environ)
    env["TEXINPUTS"] = str(TEX) + os.pathsep + env.get("TEXINPUTS", "")
    try:
        p = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **kw)
    except OSError as e:
        raise TejtexError(f"cannot run latexmk ({cmd[0]}): {e.strerror or e}", Exit.TOOLCHAIN)
    try:
        out, _ = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        stop(p)
        raise TejtexError(f"LaTeX build timed out after {timeout}s", Exit.LIMIT)
    out = out.decode("utf-8", "replace")
    log.debug("%s", out)
    return p.returncode, out


def read_log(src, pdf=None):
    files = [src.with_suffix(".log")]
    if pdf:
        files.append(pdf.with_suffix(".log"))
    for f in files:
        if f.is_file():
            return f.read_text("utf-8", "replace")
    return ""


def probed(text):
    return any(k == "probe" for k, v in layout.records(text))


def errors(src, out):
    text = read_log(src) or out
    return list(dict.fromkeys(ERR.findall(text)))[:3]


def find_pdf(src):
    pdf = src.with_suffix(".pdf")
    if pdf.is_file():
        return pdf
    found = [f for f in src.parent.rglob(src.stem + ".pdf") if f.is_file()]
    if not found:
        return None
    return max(found, key=lambda f: f.stat().st_mtime)


def latex(src, cfg, force):
    probe = True
    code, out = run(command(src, cfg, force=force), src.parent, cfg.latex_timeout)
    if code != 0 and not probed(read_log(src)):
        probe = False
        code, out = run(command(src, cfg, probe=False, force=True), src.parent, cfg.latex_timeout)
        if code == 0:
            log.warning("the LaTeX build works only without the layout probe; the layout is not measured")
    if code != 0:
        msg = f"LaTeX build failed (latexmk exit code {code})"
        lines = errors(src, out)
        if lines:
            msg += ": " + " | ".join(lines)
        raise TejtexError(msg, Exit.CONVERT)
    return probe


def stale(src, pdf):
    text = read_log(src, pdf)
    if USED not in text:
        return True
    on = dict(layout.records(text)).get("synctex", "1").strip()
    return on != "0" and synctex.find(pdf) is None


def build_pdf(src, cfg):
    probe = latex(src, cfg, False)
    pdf = find_pdf(src)
    if pdf and probe and stale(src, pdf):
        latex(src, cfg, True)
        pdf = find_pdf(src)
    if pdf is None:
        raise TejtexError(f"LaTeX build produced no PDF for {src.name}; check the latexmk settings (pdf_mode, out_dir)", Exit.CONVERT)
    return pdf


def build(src, out, cfg, map_out=None):
    src, out = paths(src, out)
    src = src.resolve()
    pdf = build_pdf(src, cfg)
    log.info("wrote %s", pdf)
    lay = layout.read(read_log(src, pdf), pdf)
    if not lay.measured:
        log.warning("the layout could not be measured (it needs LaTeX 2020-10 or newer and latexmk's standard commands)")
    doc = read_doc(src, cfg)
    m = None
    if map_out or lay.measured:
        m = make_map(doc, pdf, lay, src, cfg, bool(map_out))
    geo = geometry.make(lay, m)
    if geo:
        geo.furniture = furniture.make(lay, m)
        if geo.furniture and geo.furniture.header is not None:
            geo.header = max(geo.furniture.header, 0)
        if geo.furniture and geo.furniture.footer is not None:
            geo.footer = max(geo.furniture.footer, 0)
    ts = typeset.make(lay, m, geo)
    if ts and not cfg.reflow:
        ts.cuts = getattr(m, "cuts", {})
        ts.floats = typeset.floats(m, lay, geo) if m else {}
        ts.flat = typeset.flat(m, ts.floats)
        ts.heads = typeset.heads(m, ts.looks, lay, ts.floats) if m else {}
    write_doc(doc, out, geo, ts)
    if map_out and m is not None:
        write_map(m, src, Path(map_out))
    return pdf, out, lay


def make_map(doc, pdf, lay, src, cfg, loud):
    root = Path(cfg.root).resolve() if cfg.root else src.parent
    try:
        return pdfmap.make(doc, pdf, lay, src.parent, root)
    except Exception as e:
        log.log(logging.WARNING if loud else logging.DEBUG, "the element map could not be made: %s: %s", type(e).__name__, e)
        return None


def write_map(m, src, out):
    text = m.to_json() if out.suffix.lower() == ".json" else pdfmap.report(m, src.name)
    try:
        out.write_text(text, encoding="utf-8")
    except OSError as e:
        raise TejtexError(f"cannot write {out}: {e.strerror or e}", Exit.FILE)
    log.info("wrote %s", out)
    return m
