import re
from collections import Counter
from dataclasses import dataclass, field
from statistics import median

SERIF = "Times New Roman"
CM = "Cambria"
LIBERTINE = "Times New Roman"
FONTS = [
    (r"TT\d|TT$|Mono|Inconsolata|Courier|Cursor|Typewriter|txtt", "Consolas"),
    (r"Times|NimbusRom|Termes|newtx|ntx|STIX|^ptm|^txr", "Times New Roman"),
    (r"Palatino|Pagella|Palladio|^ppl", "Palatino Linotype"),
    (r"Helvetica|Arial|NimbusSan|Heros|^phv", "Arial"),
    (r"Libertin", "libertine"),
    (r"^(CM|LM|SF|EC|TC|cm|lm|ec)|LMRoman|LatinModern", "cm"),
]
BOLD = re.compile(r"BX|Bold|Medi|TB$|Semibold|Black|Heavy|Demi|bx")
ITALIC = re.compile(r"(TI|SL|SI)(\d|$)|Ital|Oblique|-I$|TI-")
SPACED = {"Caption", "Heading1", "Heading2", "Heading3", "Heading4", "Heading5"}
META = {"title", "author", "date", "abstract", "footnote"}
INDENTED = {"Abstract"}
TITLE = {"Title", "Author", "Date"}


@dataclass
class Look:
    font: str = None
    size: float = None
    bold: bool = None
    italic: bool = None
    align: str = None
    before: float = None
    after: float = None
    indent: float = None
    leading: float = None
    left: float = None
    right: float = None


@dataclass
class Typeset:
    looks: dict = field(default_factory=dict)


def family(name):
    for pat, f in FONTS:
        if re.search(pat, name or ""):
            return {"cm": CM, "libertine": LIBERTINE}.get(f, f)
    return None


def half(x):
    return round(x * 2) / 2


def make(lay, m=None, geo=None):
    if not lay.measured or lay.size <= 0:
        return None
    every = {e.id: e for e in (m.elements if m else []) if e.status in ("mapped", "partial") and e.boxes}
    els = [e for e in every.values() if e.size > 0]
    bodies = Counter()
    for e in els:
        if e.style == "BodyText":
            bodies[e.font] += len(e.found)
    body = family(bodies.most_common(1)[0][0]) if bodies else None
    body = body or family(lay.font) or family(lay.family) or SERIF
    gap = max(lay.leading - lay.size, 0)
    looks = {
        "Normal": Look(font=body, size=half(lay.size), before=0, after=0, leading=lay.leading),
        "BodyText": Look(align="both", indent=lay.par_indent, before=0, after=lay.par_skip),
        "Compact": Look(indent=0),
    }
    pool = [e for e in every.values() if top(e, every).kind not in META]
    for st in sorted({e.style for e in els} - {"BodyText", ""}):
        es = [e for e in els if e.style == st]
        w = Counter()
        for e in es:
            w[(e.font, e.size)] += max(len(e.found), 1)
        font, size = w.most_common(1)[0][0]
        lk = Look(font=family(font) or body, size=half(size), bold=bool(BOLD.search(font)), italic=bool(ITALIC.search(font)))
        lk.align = align(es, lay, geo, st in TITLE)
        if abs(lk.size - half(lay.size)) >= 0.5:
            lk.leading = round(lay.leading * size / lay.size, 2)
        if st in SPACED:
            near = pool if st != "Caption" else None
            above = [x for x in (space(e, near, every, -1) for e in es) if x is not None]
            below = [x for x in (space(e, near, every, 1) for e in es) if x is not None]
            lk.before = round(max(median(above) - gap, 0), 1) if above else None
            lk.after = round(max(median(below) - gap, 0), 1) if below else None
        if st in INDENTED:
            sides = [edges(e.boxes[0], lay, geo) for e in es if lines(e.boxes[0], size) > 1]
            if sides:
                lk.left = round(max(median(a for a, b in sides), 0), 1)
                lk.right = round(max(median(b for a, b in sides), 0), 1)
        looks[st] = lk
    return Typeset(looks)


def top(e, every):
    while e.parent in every:
        e = every[e.parent]
    return e


def lines(b, size):
    return round((b.y1 - b.y0) / (1.2 * size))


def frame(b, lay, geo):
    if geo is None or geo.columns != 2:
        return lay.left, lay.left + lay.text_width
    g0 = lay.left + geo.column
    g1 = g0 + geo.gap
    edge = geo.gap / 4
    if b.x0 < g1 - edge and b.x1 > g0 + edge:
        return lay.left, lay.left + lay.text_width
    return (lay.left, g0) if b.x0 < g0 else (g1, lay.left + lay.text_width)


def edges(b, lay, geo):
    x0, x1 = frame(b, lay, geo)
    return b.x0 - x0, x1 - b.x1


def align(es, lay, geo, loose=False):
    votes = Counter()
    for e in es:
        b = e.boxes[0]
        a, z = edges(b, lay, geo)
        if a > 6 and z > 6 and (loose or abs(a - z) <= 3 + 0.2 * (a + z)):
            votes["center"] += 1
        elif lines(b, e.size) > 1 and z < 3:
            votes["both"] += 1
        else:
            votes["left"] += 1
    return votes.most_common(1)[0][0]


def space(e, near, every, way):
    b = e.boxes[0] if way < 0 else e.boxes[-1]
    if near is None:
        root = top(e, every)
        near = [f for f in every.values() if top(f, every) is root]
    best = None
    for f in near:
        if f is e or under(f, e, every) or under(e, f, every):
            continue
        for c in f.boxes:
            if c.page != b.page or c.x1 <= b.x0 or c.x0 >= b.x1:
                continue
            d = b.y0 - c.y1 if way < 0 else c.y0 - b.y1
            if d >= -0.5 and (best is None or d < best):
                best = d
    return best


def under(e, f, every):
    while e.parent in every:
        e = every[e.parent]
        if e is f:
            return True
    return False
