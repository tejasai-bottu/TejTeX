import logging
from collections import Counter
from pathlib import Path

from . import backend, frontend, ir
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


def compile_doc(src, out, cfg):
    src, out = paths(src, out)
    ast, rep, s = frontend.read(src, cfg)
    doc = ir.build(ast, rep, s, cfg)
    for d in rep.diags:
        log.log(LEVELS.get(d.level, logging.INFO), "%s", d)
    if rep.diags:
        n = Counter(d.category or "other" for d in rep.diags)
        log.info("%d diagnostics: %s", len(rep.diags), ", ".join(f"{v} {k}" for k, v in sorted(n.items())))
    try:
        backend.write(doc, out)
    except OSError as e:
        raise TejtexError(f"cannot write {out}: {e.strerror or e}", Exit.FILE)
    return out, doc
