import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

from tejtex import build, pdfmap, pdftext, synctex
from tejtex.config import Config
from tejtex.layout import read

ROOT = Path(__file__).resolve().parent.parent / "corpus"
CMD = re.compile(r"\\([A-Za-z@]+)")
SKIP = {"textbf", "textit", "emph", "textsc", "texttt", "label", "ref", "cite", "url", "href", "mbox", "hbox", "small", "footnotesize", "centering", "item", "and", "newline", "protect", "relax", "bf", "it", "rm", "sc", "tt", "LaTeX", "TeX"}


def source(p):
    if "file" in p:
        return ROOT / p["file"]
    r = subprocess.run(["kpsewhich", "-var-value=TEXMFDIST"], capture_output=True, text=True)
    f = Path(r.stdout.strip()) / "doc" / p["dist"]
    return f if f.is_file() else None


def env_at(lines, n):
    depth = 0
    for i in range(n - 1, -1, -1):
        s = lines[i].split("%")[0]
        for kind, name in reversed(re.findall(r"\\(begin|end)\{([^}]*)\}", s)):
            if kind == "end":
                depth += 1
            elif depth:
                depth -= 1
            elif name != "document":
                return name
    return ""


def construct(texts, loc):
    if not loc:
        return "(no source line)", ""
    f, rng = loc.rsplit(":", 1)
    lo, hi = (int(x) for x in (rng.split("-") + [rng])[:2])
    lines = texts.get(f)
    if lines is None:
        return f"(generated: {Path(f).suffix or f})", ""
    seen = []
    for i in range(lo, min(hi, lo + 3) + 1):
        if 0 < i <= len(lines):
            seen += [c for c in CMD.findall(lines[i - 1].split("%")[0]) if c not in SKIP]
    env = env_at(lines, lo)
    name = f"\\{seen[0]}" if seen else (f"{{{env}}}" if env else "(text)")
    return name, env


def analyse(p, eng, work):
    src = source(p)
    d = Path(work) / p["name"]
    shutil.copytree(src.parent, d)
    tex = (d / src.name).resolve()
    cfg = Config(engine=eng)
    pdf = build.build_pdf(tex, cfg)
    lay = read(build.read_log(tex, pdf), pdf)
    docx, doc = build.compile_doc(tex, tex.with_suffix(".docx"), cfg)
    lines, shapes = pdftext.read_all(pdf, lay)
    sync = synctex.read(pdf, d)
    m = pdfmap.Mapper(doc, lines, shapes, sync, lay, d)
    m.run()
    texts = {}
    for f in d.rglob("*"):
        if f.suffix in (".tex", ".cls", ".sty") and f.is_file():
            texts[f.relative_to(d).as_posix()] = f.read_text("utf-8", "replace").splitlines()
    loose = []
    g = 0
    while g < len(m.gl):
        if m.owner[g] is None and m.line_of(g).region == "body":
            h = g
            while h < len(m.gl) and m.owner[h] is None and m.line_of(h).region == "body" and m.gline[h] == m.gline[g]:
                h += 1
            gs = list(range(g, h))
            loc = m.where(m.votes(gs))
            name, env = construct(texts, loc)
            loose.append({"page": m.line_of(g).page, "glyphs": len(gs), "src": loc, "construct": name, "env": env, "text": m.text_of(gs)})
            g = h
        else:
            g += 1
    els = []
    for e in m.els:
        if e.kind == "placeholder" or e.status in ("partial", "missing"):
            els.append({"id": e.id, "kind": e.kind, "name": e.name, "status": e.status, "note": e.note, "src": e.src})
    return {"name": p["name"], "class": p["class"], "glyphs": len(m.gl), "loose": loose, "elements": els}


def main():
    papers = json.loads((ROOT / "papers.json").read_text())
    want = sys.argv[1:]
    out = []
    with tempfile.TemporaryDirectory() as t:
        for p in papers:
            if want and p["name"] not in want:
                continue
            if source(p) is None:
                print(f"{p['name']}: not installed", file=sys.stderr)
                continue
            out.append(analyse(p, p["engine"], t))
            print(f"{p['name']}: {len(out[-1]['loose'])} loose runs, {len(out[-1]['elements'])} elements to review", file=sys.stderr)
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
