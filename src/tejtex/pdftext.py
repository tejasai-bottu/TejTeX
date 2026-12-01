import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field

from pdfminer.converter import PDFPageAggregator
from pdfminer.layout import LTChar, LTContainer, LTCurve, LTFigure, LTImage
from pdfminer.pdfinterp import PDFPageInterpreter, PDFResourceManager
from pdfminer.pdfpage import PDFPage

SAME = 0.1
SCRIPT = 0.5
ACCENT = 0.35
GAP = 0.12
EDGE = 1.0
SUBSET = re.compile(r"[A-Z]{6}\+")


@dataclass
class Span:
    text: str
    font: str
    size: float
    x0: float
    x1: float


@dataclass
class Glyph:
    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    font: str
    size: float
    base: float = 0.0


@dataclass
class Line:
    page: int
    region: str
    column: int
    x0: float
    x1: float
    y: float
    font: str
    size: float
    text: str
    spans: list = field(default_factory=list)
    glyphs: list = field(default_factory=list)


@dataclass
class Shape:
    page: int
    kind: str
    x0: float
    y0: float
    x1: float
    y1: float
    name: str = ""


class Device(PDFPageAggregator):
    def render_char(self, matrix, font, fontsize, scaling, rise, cid, ncs, graphicstate):
        adv = super().render_char(matrix, font, fontsize, scaling, rise, cid, ncs, graphicstate)
        c = self.cur_item._objs[-1]
        c.fontsize = fontsize * math.hypot(matrix[2], matrix[3])
        return adv


def chars(item):
    if isinstance(item, LTChar):
        yield item
    elif isinstance(item, LTContainer):
        for x in item:
            yield from chars(x)


def shapes(n, page):
    out = []
    h = page.height
    for o in page:
        if isinstance(o, (LTFigure, LTImage)):
            kind = "image"
        elif isinstance(o, LTCurve):
            kind = type(o).__name__[2:].lower()
        else:
            continue
        out.append(Shape(n, kind, round(o.x0, 3), round(h - o.y1, 3), round(o.x1, 3), round(h - o.y0, 3), getattr(o, "name", "") or ""))
    return out


def glyphs(pdf):
    out = []
    rm = PDFResourceManager()
    dev = Device(rm, laparams=None)
    run = PDFPageInterpreter(rm, dev)
    with open(pdf, "rb") as f:
        for n, p in enumerate(PDFPage.get_pages(f), 1):
            run.process_page(p)
            page = dev.get_result()
            cs = []
            skipped = 0
            for c in chars(page):
                if not c.get_text().strip():
                    continue
                if abs(c.matrix[1]) > 0.01 or abs(c.matrix[2]) > 0.01:
                    skipped += 1
                    continue
                cs.append(c)
            out.append((page.height, cs, skipped, shapes(n, page)))
    return out


def name(font):
    return font[7:] if SUBSET.match(font) else font


def rows(cs):
    out = []
    for c in sorted(cs, key=lambda c: -c.matrix[5]):
        if out and out[-1][0] - c.matrix[5] <= SAME:
            out[-1][1].append(c)
        else:
            out.append([c.matrix[5], [c]])
    return out


def main_size(cs):
    return Counter(round(c.fontsize, 2) for c in cs).most_common(1)[0][0]


def apart(a, b):
    x0 = min(c.x0 for c in a)
    x1 = max(c.x1 for c in a)
    return min(max(0, c.x0 - x1, x0 - c.x1) for c in b)


def merge(rs):
    sizes = [main_size(cs) for base, cs in rs]
    home = list(range(len(rs)))
    for i, (base, cs) in enumerate(rs):
        best = None
        for j in range(max(0, i - 6), min(len(rs), i + 7)):
            script = sizes[j] > sizes[i] and abs(rs[j][0] - base) <= SCRIPT * sizes[j] and apart(cs, rs[j][1]) <= SCRIPT * sizes[j]
            accent = j != i and sizes[j] >= sizes[i] and len(cs) <= 3 < len(rs[j][1]) and abs(rs[j][0] - base) <= ACCENT * sizes[j] and apart(cs, rs[j][1]) == 0
            if script or accent:
                key = (apart(cs, rs[j][1]), abs(rs[j][0] - base))
                if best is None or key < best[0]:
                    best = (key, j)
        if best:
            home[i] = best[1]
    out = {}
    for i, (base, cs) in enumerate(rs):
        h = home[i]
        while home[h] != h:
            h = home[h]
        out.setdefault(h, [rs[h][0], [], sizes[h]])[1].extend(cs)
    return [out[k] for k in sorted(out)]


def char(c):
    t = c.get_text()
    return "\ufffd" if t.startswith("(cid:") else unicodedata.normalize("NFKC", t)


def spans(cs):
    out = []
    prev = None
    for c in sorted(cs, key=lambda c: c.x0):
        t = char(c)
        f = name(c.fontname)
        s = round(c.fontsize, 3)
        gap = prev is not None and c.x0 - prev.x1 > GAP * max(prev.fontsize, c.fontsize)
        if out and out[-1].font == f and out[-1].size == s:
            out[-1].text += (" " if gap else "") + t
            out[-1].x1 = round(c.x1, 3)
        else:
            if gap:
                out[-1].text += " "
            out.append(Span(t, f, s, round(c.x0, 3), round(c.x1, 3)))
        prev = c
    return out


def line(n, region, column, row, height):
    base, cs, size = row
    ss = spans(cs)
    font = Counter(name(c.fontname) for c in cs).most_common(1)[0][0]
    x0 = round(min(c.x0 for c in cs), 3)
    x1 = round(max(c.x1 for c in cs), 3)
    gs = [Glyph(char(c), round(c.x0, 3), round(height - c.y1, 3), round(c.x1, 3), round(height - c.y0, 3), name(c.fontname), round(c.fontsize, 3), round(height - c.matrix[5], 3)) for c in sorted(cs, key=lambda c: c.x0)]
    return Line(n, region, column, x0, x1, round(height - base, 3), font, size, "".join(s.text for s in ss), ss, gs)


def region(lay, left, height, base, cs):
    if not lay.measured:
        return "body"
    y = height - base
    if y < lay.top:
        return "head"
    if y > lay.top + lay.text_height + EDGE:
        return "foot"
    if max(c.x1 for c in cs) < left - EDGE or min(c.x0 for c in cs) > left + lay.text_width + EDGE:
        return "margin"
    return "body"


def page_lines(n, height, cs, lay, columns, width=0.0, sep=0.0):
    left = lay.left_even if lay.twoside and n % 2 == 0 else lay.left
    g0 = left + (width or lay.column_width)
    g1 = g0 + (sep or lay.column_sep)
    parts = {"head": [], "foot": [], "margin": [], "body": [], 0: [], 1: [], 2: []}
    for base, row in rows(cs):
        parts[region(lay, left, height, base, row)].append([base, row])
    edge = (g1 - g0) / 4
    for base, row, size in merge(parts["body"]):
        if columns != 2 or any(c.x0 < g1 - edge and c.x1 > g0 + edge for c in row):
            parts[0].append([base, row, size])
        else:
            a = [c for c in row if (c.x0 + c.x1) / 2 < (g0 + g1) / 2]
            b = [c for c in row if (c.x0 + c.x1) / 2 >= (g0 + g1) / 2]
            if a:
                parts[1].append([base, a, main_size(a)])
            if b:
                parts[2].append([base, b, main_size(b)])
    out = [line(n, "head", 0, r, height) for r in merge(parts["head"])]
    wide = [line(n, "body", 0, r, height) for r in parts[0]]
    body = [(2 * i + 1, 0, x.y, x) for i, x in enumerate(wide)]
    for col in (1, 2):
        for r in parts[col]:
            x = line(n, "body", col, r, height)
            body.append((2 * sum(w.y < x.y for w in wide), col, x.y, x))
    out += [x for band, col, y, x in sorted(body, key=lambda t: t[:3])]
    for r in ("foot", "margin"):
        out += [line(n, r, 0, x, height) for x in merge(parts[r])]
    return out


def split(n, height, cs, lay, width, sep):
    left = lay.left_even if lay.twoside and n % 2 == 0 else lay.left
    g0 = left + width
    g1 = g0 + sep
    edge = sep / 4
    mid = (g0 + g1) / 2
    cross = right = starts = 0
    for base, row in rows(cs):
        if region(lay, left, height, base, row) != "body":
            continue
        if any(c.x0 < g1 - edge and c.x1 > g0 + edge for c in row):
            cross += 1
            continue
        r = [c.x0 for c in row if (c.x0 + c.x1) / 2 > mid]
        if r:
            right += 1
            starts += g1 - 6 <= min(r) <= g1 + 40
    return right >= 5 and starts >= 0.6 * right and cross <= 0.25 * right


def read_all(pdf, lay):
    lines = []
    graphics = []
    two = next((p for p in lay.pages if p.columns == 2), None)
    for i, (height, cs, skipped, sh) in enumerate(glyphs(pdf)):
        if i < len(lay.pages):
            p = lay.pages[i]
            if p.columns == 1 and two and split(i + 1, height, cs, lay, two.column_width, two.column_sep):
                p = two
            lines.append(page_lines(i + 1, height, cs, lay, p.columns, p.column_width, p.column_sep))
        else:
            lines.append(page_lines(i + 1, height, cs, lay, lay.columns))
        graphics.append(sh)
    return lines, graphics


def read(pdf, lay):
    return read_all(pdf, lay)[0]
