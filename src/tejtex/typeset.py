import re
from collections import Counter
from dataclasses import dataclass, field
from statistics import median
from types import SimpleNamespace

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
FRONT = ["Title", "Author", "Date", "AbstractTitle", "Abstract"]
METRICS = {"Cambria": (0.9502, 0.2222), "Times New Roman": (0.9336, 0.2163), "Palatino Linotype": (1.0498, 0.2993),
           "Arial": (0.938, 0.2119), "Consolas": (0.9199, 0.251)}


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
    tab: float = None


@dataclass
class Typeset:
    looks: dict = field(default_factory=dict)
    front: dict = field(default_factory=dict)
    cuts: dict = field(default_factory=dict)
    lead: list = field(default_factory=list)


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
        lk.align = align(es, lay, geo, st in TITLE, getattr(m, "lines", []))
        if abs(lk.size - half(lay.size)) >= 0.5:
            lk.leading = round(lay.leading * size / lay.size, 2)
        if st in SPACED:
            near = pool if st != "Caption" else None
            above = [x for x in (space(e, near, every, -1, lay) for e in es) if x is not None]
            below = [x for x in (space(e, near, every, 1, lay) for e in es) if x is not None]
            lk.before = round(max(median(above) - gap, 0), 1) if above else None
            lk.after = round(max(median(below) - gap, 0), 1) if below else None
        if st in INDENTED:
            many = [e for e in es if lines(e.boxes[0], size) > 1]
            sides = [edges(e.boxes[0], lay, geo) for e in many]
            if sides:
                lk.left = round(max(median(a for a, b in sides), 0), 1)
                lk.right = round(max(median(b for a, b in sides), 0), 1)
            firsts = [e.own.x0 - e.boxes[0].x0 for e in many if e.own and e.own.page == e.boxes[0].page]
            if firsts:
                lk.indent = round(median(firsts), 1)
            elif lk.align != "center":
                lk.left, lk.right = 0, 0
        if st == "FootnoteText":
            notes(lk, es, every, lay, geo)
        looks[st] = lk
    eqs = [e for e in every.values() if e.kind == "equation"]
    pdf = getattr(m, "lines", [])
    if eqs and pdf:
        above = [x for x in (clear(e, pdf, -1, lay) for e in eqs) if x is not None]
        below = [x for x in (clear(e, pdf, 1, lay) for e in eqs) if x is not None]
        looks["Equation"] = Look(before=round(median(above), 1) if above else None, after=round(median(below), 1) if below else None)
    names = Counter((e.first_font, e.first_size) for e in els if e.style == "Author" and e.first_size > 0)
    if names:
        font, size = names.most_common(1)[0][0]
        lk = looks["Author"]
        head = Look(font=family(font) or body, size=half(size), bold=bool(BOLD.search(font)), italic=bool(ITALIC.search(font)), align=lk.align)
        if (head.size, head.bold, head.italic) != (lk.size, lk.bold, lk.italic):
            looks["AuthorDetail"] = Look(font=lk.font, size=lk.size, bold=lk.bold, italic=lk.italic)
            head.leading = lk.leading or lay.leading
            looks["Author"] = head
    front = plan(m, every, looks, lay, geo) if m else {}
    lead = getattr(m, "lead", []) if geo is None or geo.columns != 2 else []
    if "title" in front:
        for st in FRONT:
            lk = looks.setdefault(st, Look())
            lk.before, lk.after = 0, 0
    return Typeset(looks, front, lead=lead)


def metric(lk, looks):
    n = looks["Normal"]
    size = lk.size or n.size
    a, d = METRICS.get(lk.font or n.font, METRICS["Cambria"])
    return max(lk.leading or n.leading, (a + d) * size), d * size


def plan(m, every, looks, lay, geo):
    metas = [e for e in m.elements if e.parent == -1 and e.kind in ("title", "author", "date", "abstract")]
    ab = next((e for e in metas if e.kind == "abstract"), None)
    kids = [every[k.id] for k in m.elements if ab and k.parent == ab.id and k.id in every and every[k.id].first > 0]
    label = None
    if ab and ab.id in every and kids:
        a = every[ab.id]
        if a.found.strip() and len(a.found.strip()) <= 30 and a.own:
            label = (a.found.strip(), abs(kids[0].first - a.first) < 1)
            looks["AbstractTitle"] = Look(font=family(a.font) or looks["Normal"].font, size=half(a.size), bold=bool(BOLD.search(a.font)),
                                          italic=bool(ITALIC.search(a.font)), align=align([SimpleNamespace(boxes=[a.own], size=a.size)], lay, geo),
                                          leading=round(lay.leading * a.size / lay.size, 2))
    if not any(e.kind == "title" for e in metas) or any(e.id not in every for e in metas if e.kind != "abstract") or \
            any(every[e.id].first <= 0 or every[e.id].boxes[0].page != 1 for e in metas if e.kind != "abstract"):
        return {"label": label + (None,)} if label else {}
    style = {"title": "Title", "author": "Author", "date": "Date"}
    word = {}

    def put(e, st):
        word[e.id] = (st, *metric(looks.get(st, Look()), looks))

    def bottom(e):
        if e.id in word:
            return e.last + word[e.id][2]
        if e.last > 0:
            return e.last + metric(looks["Normal"], looks)[1]
        return max(b.y1 for b in e.boxes if b.page == 1)

    def before(e, y):
        h, d = word[e.id][1:]
        return round(max(e.first - (h - d) - y, 0), 1)

    out = {"authors": {}}
    authors = [e for e in metas if e.kind == "author"]
    for e in metas:
        if e.kind in style:
            put(e, style[e.kind])
    title = next((e for e in metas if e.kind == "title"), None)
    if title:
        out["title"] = before(title, lay.top)
        t = every[title.id]
        if abs(t.first - t.last) < 1:
            out["wide"] = round(t.boxes[0].x1 - t.boxes[0].x0, 1)
    rows = grid(authors)
    prev = bottom(title) if title else lay.top
    for row in rows:
        low = prev
        for cell in row:
            y = prev
            for e in cell:
                out["authors"][authors.index(e)] = before(e, y)
                y = bottom(e)
            low = max(low, y)
        prev = low
    if any(len(row) > 1 for row in rows):
        out["rows"] = [[edges_of(cell, row, lay) + ([authors.index(e) for e in cell],) for cell in row] for row in rows]
    date = next((e for e in metas if e.kind == "date"), None)
    if date:
        out["date"] = before(date, prev)
        prev = bottom(date)

    def start(x):
        q = above(x, every)
        return bottom(q) if q and top(q, every).kind not in META else prev

    if label:
        out["label"] = label + (None,)
    if ab and ab.id in every and kids and every[ab.id].boxes[0].page == kids[0].boxes[0].page == 1:
        a, first = every[ab.id], kids[0]
        put(first, "Abstract")
        if label and label[1]:
            out["label"] = label + (0,)
            out["abstract"] = before(first, start(a))
        elif label:
            put(a, "AbstractTitle")
            out["label"] = label + (before(a, start(a)),)
            out["abstract"] = before(first, a.first + word[a.id][2])
        else:
            out["abstract"] = before(first, start(first))
        for k in kids[1:]:
            put(k, "Abstract")
        prev = bottom(kids[-1])
    nxt = next((e for e in m.elements if e.parent == -1 and e.kind not in META and e.style), None)
    if nxt and nxt.id in every and nxt.first > 0:
        put(nxt, nxt.style)
        out["next"] = (nxt.style, before(nxt, start(nxt)))
    return out


def grid(authors):
    cells = [[e] for e in authors]
    rows = []
    for cell in sorted(cells, key=lambda c: c[0].boxes[0].y0):
        if rows and cell[0].boxes[0].y0 < max(c[-1].boxes[0].y1 for c in rows[-1]):
            rows[-1].append(cell)
        else:
            rows.append([cell])
    return [sorted(row, key=lambda c: c[0].boxes[0].x0) for row in rows]


def edges_of(cell, row, lay):
    mid = [(min(e.boxes[0].x0 for e in c) + max(e.boxes[0].x1 for e in c)) / 2 for c in row]
    i = row.index(cell)
    if len(row) == 1:
        return lay.left, lay.left + lay.text_width
    lo = (mid[i - 1] + mid[i]) / 2 if i > 0 else None
    hi = (mid[i] + mid[i + 1]) / 2 if i + 1 < len(row) else None
    lo = lo if lo is not None else 2 * mid[i] - hi
    hi = hi if hi is not None else 2 * mid[i] - lo
    return round(lo, 1), round(hi, 1)


def above(e, every):
    b = e.boxes[0]
    best = None
    for f in every.values():
        if f is e or under(f, e, every) or under(e, f, every):
            continue
        for c in f.boxes:
            if c.page == b.page and c.x1 > b.x0 and c.x0 < b.x1 and c.y1 <= b.y0 + 0.5 and (best is None or c.y1 > best[0]):
                best = (c.y1, f)
    return best[1] if best else None


def top(e, every):
    while e.parent in every:
        e = every[e.parent]
    return e


def lines(b, size):
    return round((b.y1 - b.y0) / (1.2 * size))


def notes(lk, es, every, lay, geo):
    marks, texts, plain = [], [], []
    for e in es:
        f = every.get(e.parent)
        if e.kind == "paragraph" and e.own and f and f.kind == "footnote":
            x0 = frame(e.own, lay, geo)[0]
            if f.own and f.found.strip():
                marks.append(f.own.x0 - x0)
                texts.append(e.own.x0 - x0)
            else:
                plain.append(e.own.x0 - x0)
    if marks:
        a, b = median(marks), median(texts)
        if a >= 0 and b - a >= 3:
            lk.indent, lk.tab = round(a, 1), round(b, 1)
    elif plain and median(plain) >= 0:
        lk.indent = round(median(plain), 1)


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


def align(es, lay, geo, loose=False, pdf=()):
    votes = Counter()
    for e in es:
        b = e.boxes[0]
        a, z = edges(b, lay, geo)
        if not loose and lines(b, e.size) > 1 and flush(b, pdf):
            votes["both"] += 1
        elif a > 6 and z > 6 and (loose or abs(a - z) <= 3 + 0.2 * (a + z)) or loose and abs(a - z) <= 3:
            votes["center"] += 1
        elif lines(b, e.size) > 1 and z < 3:
            votes["both"] += 1
        else:
            votes["left"] += 1
    return votes.most_common(1)[0][0]


def flush(b, pdf):
    ls = sorted((x for x in pdf if x.page == b.page and b.y0 <= x.y <= b.y1 + 1 and x.x0 >= b.x0 - 1 and x.x1 <= b.x1 + 1), key=lambda x: x.y)
    return len(ls) > 2 and all(abs(x.x1 - b.x1) <= 1 for x in ls[:-1])


def clear(e, pdf, way, lay):
    b = e.boxes[0] if way < 0 else e.boxes[-1]
    col = 1 if b.x0 + b.x1 < 2 * lay.left + lay.text_width else 2
    best = None
    for x in pdf:
        if x.page != b.page or x.region != "body" or x.column not in (0, col) or not x.glyphs:
            continue
        if way < 0 and x.y < b.y0:
            d = b.y0 - max(g.y1 for g in x.glyphs)
        elif way > 0 and x.y - x.size > b.y1:
            d = min(g.y0 for g in x.glyphs) - b.y1
        else:
            continue
        if d >= 0 and (best is None or d < best):
            best = d
    return best


def column(c, lay):
    left = lay.left_even if lay.twoside and c.page % 2 == 0 and lay.left_even else lay.left
    if lay.columns != 2:
        return left, left + lay.text_width
    if c.x0 + c.x1 < 2 * left + lay.text_width:
        return left, left + lay.column_width
    return left + lay.text_width - lay.column_width, left + lay.text_width


def space(e, near, every, way, lay):
    b = e.boxes[0] if way < 0 else e.boxes[-1]
    if near is None:
        root = top(e, every)
        near = [f for f in every.values() if top(f, every) is root]
    best = None
    for f in near:
        if f is e or under(f, e, every) or under(e, f, every):
            continue
        for c in f.boxes:
            x0, x1 = column(c, lay) if f.kind == "equation" else (c.x0, c.x1)
            if c.page != b.page or x1 <= b.x0 or x0 >= b.x1:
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
