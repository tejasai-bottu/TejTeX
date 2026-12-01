import logging
import re
from dataclasses import dataclass, field

from pdfminer.pdfpage import PDFPage

log = logging.getLogger("tejtex")
BP = 72 / 72.27
INCH = 72.0
OPEN = "<tejtex "
CLOSE = "/tejtex>"
NUM = re.compile(r"-?\d*\.?\d+")
CLS = re.compile(r"^Document Class: (\S+)", re.M)
ENGINES = [("LuaHBTeX", "luatex"), ("LuaTeX", "luatex"), ("XeTeX", "xetex"), ("pdfTeX", "pdftex")]


@dataclass
class Page:
    n: int
    width: float = 0.0
    height: float = 0.0
    label: str = ""
    columns: int = 1
    column_width: float = 0.0
    column_sep: float = 0.0


@dataclass
class Layout:
    measured: bool = False
    engine: str = ""
    cls: str = ""
    options: list = field(default_factory=list)
    width: float = 0.0
    height: float = 0.0
    left: float = 0.0
    right: float = 0.0
    top: float = 0.0
    bottom: float = 0.0
    twoside: bool = False
    left_even: float = 0.0
    right_even: float = 0.0
    text_width: float = 0.0
    text_height: float = 0.0
    columns: int = 1
    column_width: float = 0.0
    column_sep: float = 0.0
    column_rule: float = 0.0
    head_top: float = 0.0
    head_height: float = 0.0
    head_sep: float = 0.0
    foot_skip: float = 0.0
    font: str = ""
    family: str = ""
    series: str = ""
    shape: str = ""
    encoding: str = ""
    size: float = 0.0
    leading: float = 0.0
    stretch: float = 1.0
    par_indent: float = 0.0
    par_skip: float = 0.0
    synctex: int = -1
    pages: list = field(default_factory=list)
    raw: dict = field(default_factory=dict)


def records(text):
    out = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        if lines[i].startswith(OPEN):
            s = lines[i]
            j = i
            while CLOSE not in s and j - i < 20 and j + 1 < len(lines):
                j += 1
                s += lines[j]
            if CLOSE in s:
                k, _, v = s[len(OPEN):s.index(CLOSE)].partition("=")
                out.append((k, v))
                i = j
        i += 1
    return out


def bp(s):
    m = NUM.match(s.strip())
    if not m:
        return 0.0
    return round(float(m[0]) * BP, 3)


def number(s, default):
    m = NUM.match(s.strip())
    return float(m[0]) if m else default


def sizes(pdf):
    out = []
    try:
        with open(pdf, "rb") as f:
            for p in PDFPage.get_pages(f):
                x0, y0, x1, y1 = p.cropbox
                w, h = round(float(x1 - x0), 3), round(float(y1 - y0), 3)
                if p.rotate in (90, 270):
                    w, h = h, w
                out.append((w, h))
    except Exception as e:
        log.warning("cannot read the page sizes from %s: %s", pdf, e)
        return []
    return out


def columns(cols, cw, cs, tw):
    if cols == 2:
        return 2
    if tw and 0 < cw < 0.6 * tw and abs(2 * cw + cs - tw) < 2:
        return 2
    return 1


def gutter(cols, cw, cs, tw):
    if cols != 2:
        return cw, cs
    if not 0 < cw < 0.6 * tw:
        cs = cs or 10.0
        cw = (tw - cs) / 2
    return cw, cs


def engine(text):
    head = text[:200]
    for name, e in ENGINES:
        if name in head:
            return e
    return ""


def read(text, pdf):
    lay = Layout()
    lay.engine = engine(text)
    m = CLS.search(text)
    if m:
        lay.cls = m[1]
    recs = records(text)
    raw = {k: v for k, v in recs if k != "page"}
    shipped = [v.split(",", 3) for k, v in recs if k == "page"]
    boxes = sizes(pdf)
    for i, (w, h) in enumerate(boxes):
        lay.pages.append(Page(i + 1, w, h))
    if len(shipped) == len(boxes):
        for p, rec in zip(lay.pages, shipped):
            p.columns = int(number(rec[0], 1))
            p.label = rec[-1].strip()
            if len(rec) == 4:
                p.column_width = bp(rec[1])
                p.column_sep = bp(rec[2])
    elif shipped:
        log.warning("the LaTeX log lists %d pages but the PDF has %d; page labels are not set", len(shipped), len(boxes))
    if boxes:
        lay.width, lay.height = boxes[0]
    if "probe" not in raw:
        return lay
    lay.measured = True
    lay.raw = raw
    if not boxes:
        lay.width = bp(raw["pagewidth"]) or bp(raw["paperwidth"])
        lay.height = bp(raw["pageheight"]) or bp(raw["paperheight"])
    lay.options = [o.strip() for o in raw["options"].split(",") if o.strip()]
    lay.text_width = bp(raw["textwidth"])
    lay.text_height = bp(raw["textheight"])
    lay.left = round(INCH + bp(raw["hoffset"]) + bp(raw["oddsidemargin"]), 3)
    lay.right = round(lay.width - lay.left - lay.text_width, 3)
    lay.twoside = raw["twoside"] == "1"
    lay.left_even = round(INCH + bp(raw["hoffset"]) + bp(raw["evensidemargin"]), 3)
    lay.right_even = round(lay.width - lay.left_even - lay.text_width, 3)
    lay.head_top = round(INCH + bp(raw["voffset"]) + bp(raw["topmargin"]), 3)
    lay.head_height = bp(raw["headheight"])
    lay.head_sep = bp(raw["headsep"])
    lay.top = round(lay.head_top + lay.head_height + lay.head_sep, 3)
    lay.bottom = round(lay.height - lay.top - lay.text_height, 3)
    lay.foot_skip = bp(raw["footskip"])
    lay.column_width = bp(raw["columnwidth"])
    lay.column_sep = bp(raw["columnsep"])
    lay.columns = columns(2 if raw["twocolumn"] == "1" else 1, lay.column_width, lay.column_sep, lay.text_width)
    lay.synctex = int(number(raw.get("synctex", ""), -1))
    for p in lay.pages:
        if not p.column_width:
            p.column_width, p.column_sep = lay.column_width, lay.column_sep
        p.columns = columns(p.columns, p.column_width, p.column_sep, lay.text_width)
        p.column_width, p.column_sep = gutter(p.columns, round(p.column_width, 3), round(p.column_sep, 3), lay.text_width)
    lay.column_rule = bp(raw["columnseprule"])
    lay.font = raw["fontname"]
    lay.family = raw["family"]
    lay.series = raw["series"]
    lay.shape = raw["shape"]
    lay.encoding = raw["encoding"]
    lay.size = bp(raw["size"])
    lay.leading = bp(raw["baselineskip"])
    lay.stretch = number(raw["stretch"], 1.0)
    lay.par_indent = bp(raw["parindent"])
    lay.par_skip = bp(raw["parskip"])
    return lay
