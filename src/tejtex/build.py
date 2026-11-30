import logging
import os
import re
import signal
import subprocess
from pathlib import Path

from .compiler import compile_file, paths
from .errors import Exit, TejtexError

log = logging.getLogger("tejtex")
MODES = {"pdflatex": "-pdf", "xelatex": "-pdfxe", "lualatex": "-pdflua"}
MAGIC = re.compile(r"%\s*!\s*TEX\s+(?:TS-)?program\s*=\s*([\w-]+)", re.I)
ERR = re.compile(r"^(!.*|\S+:\d+: .*)$", re.M)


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


def command(src, cfg):
    cmd = [cfg.latexmk, "-interaction=nonstopmode", "-file-line-error"]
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
    kw = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
    try:
        p = subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **kw)
    except OSError as e:
        raise TejtexError(f"cannot run latexmk ({cmd[0]}): {e.strerror or e}", Exit.TOOLCHAIN)
    try:
        out, _ = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        stop(p)
        raise TejtexError(f"LaTeX build timed out after {timeout}s", Exit.LIMIT)
    return p.returncode, out.decode("utf-8", "replace")


def errors(src, out):
    log_file = src.with_suffix(".log")
    text = out
    if log_file.is_file():
        text = log_file.read_text("utf-8", "replace")
    return list(dict.fromkeys(ERR.findall(text)))[:3]


def find_pdf(src):
    pdf = src.with_suffix(".pdf")
    if pdf.is_file():
        return pdf
    found = [f for f in src.parent.rglob(src.stem + ".pdf") if f.is_file()]
    if not found:
        return None
    return max(found, key=lambda f: f.stat().st_mtime)


def build_pdf(src, cfg):
    cmd = command(src, cfg)
    log.debug("running %s in %s", " ".join(cmd), src.parent)
    code, out = run(cmd, src.parent, cfg.latex_timeout)
    log.debug("%s", out)
    if code != 0:
        msg = f"LaTeX build failed (latexmk exit code {code})"
        lines = errors(src, out)
        if lines:
            msg += ": " + " | ".join(lines)
        raise TejtexError(msg, Exit.CONVERT)
    pdf = find_pdf(src)
    if pdf is None:
        raise TejtexError(f"LaTeX build produced no PDF for {src.name}; check the latexmk settings (pdf_mode, out_dir)", Exit.CONVERT)
    return pdf


def build(src, out, cfg):
    src, out = paths(src, out)
    src = src.resolve()
    pdf = build_pdf(src, cfg)
    log.info("wrote %s", pdf)
    docx = compile_file(src, out, cfg)
    return pdf, docx
