import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field

from pdfminer.converter import PDFPageAggregator
from pdfminer.layout import LTChar, LTContainer
from pdfminer.pdfinterp import PDFPageInterpreter, PDFResourceManager
from pdfminer.pdfpage import PDFPage

SAME = 0.1
SCRIPT = 0.5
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


def glyphs(pdf):
    out = []
    rm = PDFResourceManager()
    dev = Device(rm, laparams=None)
    run = PDFPageInterpreter(rm, dev)
    with open(pdf, "rb") as f:
        for p in PDFPage.get_pages(f):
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
            out.append((page.height, cs, skipped))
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
            if sizes[j] > sizes[i] and abs(rs[j][0] - base) <= SCRIPT * sizes[j]:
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


def spans(cs):
    out = []
    prev = None
    for c in sorted(cs, key=lambda c: c.x0):
        t = c.get_text()
        t = "\ufffd" if t.startswith("(cid:") else unicodedata.normalize("NFKC", t)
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
    return Line(n, region, column, x0, x1, round(height - base, 3), font, size, "".join(s.text for s in ss), ss)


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


def page_lines(n, height, cs, lay, columns):
    left = lay.left_even if lay.twoside and n % 2 == 0 else lay.left
    g0 = left + lay.column_width
    g1 = g0 + lay.column_sep
    parts = {"head": [], "foot": [], "margin": [], 0: [], 1: [], 2: []}
    for base, row in rows(cs):
        r = region(lay, left, height, base, row)
        if r != "body":
            parts[r].append([base, row])
        elif columns != 2 or any(c.x0 < g1 - 0.5 and c.x1 > g0 + 0.5 for c in row):
            parts[0].append([base, row])
        else:
            a = [c for c in row if (c.x0 + c.x1) / 2 < (g0 + g1) / 2]
            b = [c for c in row if (c.x0 + c.x1) / 2 >= (g0 + g1) / 2]
            if a:
                parts[1].append([base, a])
            if b:
                parts[2].append([base, b])
    out = [line(n, "head", 0, r, height) for r in merge(parts["head"])]
    wide = [line(n, "body", 0, r, height) for r in merge(parts[0])]
    body = [(2 * i + 1, 0, x.y, x) for i, x in enumerate(wide)]
    for col in (1, 2):
        for r in merge(parts[col]):
            x = line(n, "body", col, r, height)
            body.append((2 * sum(w.y < x.y for w in wide), col, x.y, x))
    out += [x for band, col, y, x in sorted(body, key=lambda t: t[:3])]
    for r in ("foot", "margin"):
        out += [line(n, r, 0, x, height) for x in merge(parts[r])]
    return out


def read(pdf, lay):
    out = []
    for i, (height, cs, skipped) in enumerate(glyphs(pdf)):
        columns = lay.pages[i].columns if i < len(lay.pages) else lay.columns
        out.append(page_lines(i + 1, height, cs, lay, columns))
    return out
