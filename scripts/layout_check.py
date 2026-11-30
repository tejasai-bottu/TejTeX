import json
import shutil
import statistics
import sys
import tempfile
from pathlib import Path

from pdfminer.high_level import extract_pages
from pdfminer.layout import LTChar, LTContainer

from tejtex.cli import main
from tejtex.layout import BP

TOL = 0.3
TEXT = "\n\\section{One}\n" + ("The quick brown fox jumps over the lazy dog and runs on. " * 40 + "\n\n") * 8 + "\\end{document}\n"
CASES = [
    ("a4-1in", None, "\\documentclass[a4paper,11pt]{article}\n\\usepackage[margin=1in]{geometry}"),
    ("uneven", None, "\\documentclass{article}\n\\usepackage[letterpaper,left=2cm,right=3cm,top=2.5cm,bottom=1.5cm]{geometry}"),
    ("twocolumn", None, "\\documentclass[twocolumn]{article}\n\\usepackage[a4paper,margin=2cm,columnsep=20pt]{geometry}"),
    ("defaults-12pt", None, "\\documentclass[12pt]{article}"),
    ("spread-1.5", None, "\\documentclass{article}\n\\linespread{1.5}"),
    ("report-twoside", None, "\\documentclass[twoside]{report}\n\\usepackage[a4paper,inner=3cm,outer=2cm]{geometry}"),
    ("xelatex", "xelatex", "\\documentclass[a4paper]{article}\n\\usepackage[margin=1in]{geometry}"),
    ("lualatex", "lualatex", "\\documentclass[a4paper]{article}\n\\usepackage[margin=1in]{geometry}"),
]


def chars(item):
    if isinstance(item, LTChar):
        if item.get_text().strip():
            yield item
    elif isinstance(item, LTContainer):
        for x in item:
            yield from chars(x)


def rows(page):
    out = {}
    for c in chars(page):
        out.setdefault(round(c.matrix[5], 1), []).append(c)
    return sorted(out.items(), reverse=True)


def check(src, eng):
    src = Path(src)
    out = src.with_suffix(".layout.json")
    args = ["build", str(src), "--layout", str(out), "-q"] + (["--engine", eng] if eng else [])
    if main(args) != 0:
        print(f"{src.name}: build failed")
        return False
    lay = json.loads(out.read_text())
    out.unlink()
    if not lay["measured"]:
        print(f"{src.name}: layout not measured")
        return False
    pages = list(extract_pages(str(src.with_suffix(".pdf")), laparams=None))
    h = lay["height"]
    skip = float(lay["raw"]["topskip"].split("pt")[0]) * BP
    total = 0
    inside = 0
    for i, p in enumerate(pages):
        left = lay["left_even"] if lay["twoside"] and (i + 1) % 2 == 0 else lay["left"]
        for c in chars(p):
            total += 1
            x = left - TOL <= c.x0 and c.x1 <= left + lay["text_width"] + TOL
            y = h - lay["top"] - lay["text_height"] - TOL <= c.matrix[5] <= h - lay["top"] - skip + TOL
            inside += x and y
    print(f"{src.name}: {lay['engine']} {lay['cls']} {lay['width']}x{lay['height']} pages={len(pages)} columns={lay['columns']} font={lay['font']}")
    print(f"  characters inside the measured text block: {inside}/{total} ({100 * inside / total:.1f}%)")
    return lay, pages


def exact(name, eng, pre, folder):
    d = folder / name
    d.mkdir()
    src = d / "main.tex"
    src.write_text(pre + "\n\\begin{document}" + TEXT, encoding="utf-8")
    r = check(src, eng)
    if not r:
        return False
    lay, pages = r
    h = lay["height"]
    left = lay["left_even"] if lay["twoside"] else lay["left"]
    body = [(y, cs) for y, cs in rows(pages[1]) if y >= h - lay["top"] - lay["text_height"] - TOL]
    foot = [(y, cs) for y, cs in rows(pages[1]) if y < h - lay["top"] - lay["text_height"] - TOL]
    col = [(y, cs) for y, cs in body if min(c.x0 for c in cs) < left + lay["column_width"]]
    first = [cs for y, cs in col]
    ys = [y for y, cs in col]
    skip = float(lay["raw"]["topskip"].split("pt")[0]) * BP
    got = [
        ("left edge", left, min(c.x0 for y, cs in body for c in cs)),
        ("right edge", left + lay["text_width"], max(c.x1 for y, cs in body for c in cs)),
        ("first baseline", h - lay["top"] - skip, ys[0]),
        ("line pitch", lay["leading"], statistics.median(a - b for a, b in zip(ys, ys[1:]))),
        ("paragraph indent", left + lay["par_indent"], min(x for x in (min(c.x0 for c in cs) for cs in first) if x > left + TOL)),
    ]
    if foot:
        got.append(("page number baseline", h - lay["top"] - lay["text_height"] - lay["foot_skip"], foot[0][0]))
    if lay["columns"] == 2:
        edge = left + lay["column_width"] + lay["column_sep"]
        got.append(("column 1 right edge", left + lay["column_width"], max(c.x1 for y, cs in body for c in cs if c.x0 < edge - TOL)))
        got.append(("column 2 left edge", edge, min(c.x0 for y, cs in body for c in cs if c.x0 > left + lay["column_width"])))
    ok = True
    for what, want, have in got:
        good = abs(want - have) <= TOL
        ok = ok and good
        print(f"  {'OK  ' if good else 'FAIL'} {what}: layout {want:.2f}  pdf {have:.2f}  diff {have - want:+.2f}")
    return ok


if __name__ == "__main__":
    args = sys.argv[1:]
    ok = True
    if args:
        eng = None
        if args[0] == "--engine":
            eng = args[1]
            args = args[2:]
        for a in args:
            a = Path(a).resolve()
            with tempfile.TemporaryDirectory() as t:
                shutil.copytree(a.parent, Path(t) / "copy")
                ok = bool(check(Path(t) / "copy" / a.name, eng)) and ok
    else:
        with tempfile.TemporaryDirectory() as t:
            for name, eng, pre in CASES:
                ok = exact(name, eng, pre, Path(t)) and ok
    sys.exit(0 if ok else 1)
