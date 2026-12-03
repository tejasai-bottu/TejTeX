import logging
from collections import Counter
from pathlib import Path

from . import backend, frontend, ir, maths
from .errors import Exit, TejtexError

log = logging.getLogger("tejtex")
LEVELS = {"info": logging.INFO, "warning": logging.WARNING, "error": logging.ERROR}


def paths(src, out):
    src = Path(src)
    out = Path(out) if out else src.with_suffix(".docx")
    if not src.is_file():
        raise TejtexError(f"input file not found: {src}", Exit.FILE)
    if src.suffix.lower() != ".tex":
        raise TejtexError(f"input must be a .tex file: {src}", Exit.FILE)
    if out.suffix.lower() != ".docx":
        raise TejtexError(f"output must be a .docx file: {out}", Exit.FILE)
    if not out.parent.is_dir():
        raise TejtexError(f"output folder not found: {out.parent}", Exit.FILE)
    return src, out


def compile_file(src, out, cfg):
    return compile_doc(src, out, cfg)[0]


def read_doc(src, cfg):
    ast, rep, s = frontend.read(src, cfg)
    doc = ir.build(ast, rep, s, cfg)
    maths.convert(doc, ast["pandoc-api-version"], cfg)
    for d in rep.diags:
        log.log(LEVELS.get(d.level, logging.INFO), "%s", d)
    if rep.diags:
        n = Counter(d.category or "other" for d in rep.diags)
        log.info("%d diagnostics: %s", len(rep.diags), ", ".join(f"{v} {k}" for k, v in sorted(n.items())))
    return doc


def write_doc(doc, out, geo=None, ts=None):
    try:
        backend.write(doc, out, geo, ts)
    except OSError as e:
        raise TejtexError(f"cannot write {out}: {e.strerror or e}", Exit.FILE)


def compile_doc(src, out, cfg):
    src, out = paths(src, out)
    doc = read_doc(src, cfg)
    write_doc(doc, out)
    return out, doc
