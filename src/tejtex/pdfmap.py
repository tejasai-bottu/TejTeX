import json
import logging
import re
import unicodedata
from collections import Counter
from dataclasses import asdict, dataclass, field
from difflib import SequenceMatcher
from pathlib import Path

from . import pdftext, synctex
from .ir import nodes as n

log = logging.getLogger("tejtex")
WORD = re.compile(r"\w+")
GAP = 0.12
DRAWN = {"tikzpicture", "pgfpicture", "circuitikz", "forest", "pspicture", "tikzcd", "tikz"}
OPENS = "[("
LABELS = {"heading", "list-item", "caption", "bib-entry", "footnote", "theorem"}
TEXTS = {"heading", "paragraph", "caption", "cell", "title", "author", "date", "code", "bib-entry", "theorem", "list-item", "footnote", "abstract"}
INLINE = {"math", "citation", "reference", "footnote-mark", "placeholder"}
FIXED = {"cell", "title", "author", "date", "code", "table"}
RANK = {"high": 3, "medium": 2, "low": 1, "none": 0}
DISPLAY = re.compile(r"\\begin\{(equation|align|gather|multline|eqnarray|flalign|alignat|displaymath|dmath|IEEEeqnarray)(\*?)\}|\\\[|\$\$")


@dataclass
class Box:
    page: int
    x0: float
    y0: float
    x1: float
    y1: float


@dataclass
class Element:
    id: int
    kind: str
    name: str
    parent: int = -1
    src: str = ""
    expected: str = ""
    found: str = ""
    boxes: list = field(default_factory=list)
    order: int = -1
    status: str = "missing"
    confidence: str = "none"
    same: str = ""
    note: str = ""
    style: str = ""
    font: str = ""
    size: float = 0.0
    first: float = 0.0
    last: float = 0.0
    own: Box = None
    first_font: str = ""
    first_size: float = 0.0


@dataclass
class Atom:
    el: int
    kind: str
    toks: list
    soft: bool = False
    text: str = ""
    hit: list = field(default_factory=list)
    node: object = None


@dataclass
class Tok:
    text: str
    first: int
    last: int


@dataclass
class Map:
    elements: list
    pages: int
    synctex: str
    glyphs: int
    claimed: int
    furniture: int
    loose: list

    def to_json(self):
        return json.dumps(asdict(self), indent=1, ensure_ascii=False)


def tokens(s):
    return [w.lower() for w in WORD.findall(unicodedata.normalize("NFKC", s))]


def short(s, k=48):
    s = " ".join(s.split())
    return s if len(s) <= k else s[:k - 1] + "…"


def word(t):
    return bool(WORD.fullmatch(t))


def squeeze(s):
    return "".join(w for w in tokens(s))


class Mapper:
    def __init__(self, doc, lines, shapes, sync, lay, root):
        self.lay = lay
        self.sync = sync
        self.root = Path(root)
        self.lines = [x for p in lines for x in p]
        self.shapes = [s for p in shapes for s in p]
        self.pages = len(lines)
        self.gl = []
        self.gline = []
        for i, ln in enumerate(self.lines):
            for g in ln.glyphs:
                self.gl.append(g)
                self.gline.append(i)
        self.owner = [None] * len(self.gl)
        self.toks = self.cut()
        self.tokown = [None] * len(self.toks)
        self.els = []
        self.streams = []
        self.nums = {}
        self.heads = {}
        self.images = {}
        self.drawn = {}
        self.extra = {}
        self.how = {}
        self.conf_hint = {}
        self.drawn_count = {}
        self.byp = {}
        self.files = {}
        self.maths = []
        self.ranges = {}
        self.texts = {}
        self.flow = []
        self.nodes = {}
        self.formulas = {}
        self.streams.append(self.flow)
        self.meta(doc.meta)
        self.tops = []
        for b in n.flat(doc.blocks):
            k = len(self.els)
            self.blocks([b], self.flow, -1)
            self.tops.append((b, k, len(self.els)))

    def cut(self):
        out = []
        cur = None
        for i, g in enumerate(self.gl):
            li = self.gline[i]
            if not word(g.text):
                cur = None
                continue
            if cur is not None:
                p = self.gl[cur.last]
                if self.gline[cur.last] == li and g.x0 - p.x1 <= GAP * max(g.size, p.size) and abs(g.base - p.base) < 0.3:
                    cur.text += g.text.lower()
                    cur.last = i
                    continue
            cur = Tok(g.text.lower(), i, i)
            out.append(cur)
        return out

    def new(self, kind, name, parent, src="", expected="", style=""):
        e = Element(len(self.els), kind, short(name), parent, src or "", short(expected or "", 80), style=style or "")
        self.els.append(e)
        return e.id

    def put(self, stream, el, s, soft=False, node=None):
        t = tokens(s)
        if t or soft:
            stream.append(Atom(el, "t", t, soft, s, [None] * len(t), node))
        elif s.strip():
            stream.append(Atom(el, "p", [], False, s, []))

    def gap(self, stream, el):
        stream.append(Atom(el, "s", [], False, "", []))

    def meta(self, m):
        if n.text(m.title).strip():
            self.inlines(m.title, self.flow, self.new("title", "Title " + n.text(m.title), -1, "", n.text(m.title), "Title"))
        for a in m.authors:
            if n.text(a).strip():
                self.inlines(a, self.flow, self.new("author", "Author " + n.text(a), -1, "", n.text(a), "Author"))
        if n.text(m.date).strip():
            self.inlines(m.date, self.flow, self.new("date", "Date " + n.text(m.date), -1, "", n.text(m.date), "Date"))
        if m.abstract:
            e = self.new("abstract", "Abstract", -1)
            self.nodes[e] = m.abstract[0]
            self.put(self.flow, e, "Abstract", True)
            self.blocks(m.abstract, self.flow, e)

    def inlines(self, items, stream, own):
        for x in items:
            if isinstance(x, n.TextRun):
                self.put(stream, own, x.text, node=x)
            elif isinstance(x, n.Math):
                if x.display:
                    e = self.new("equation", "Equation " + " ".join(f"({t[0]})" for t in x.numbers if t and t[0]), own, "", x.tex)
                    self.nums[e] = [str(t[0]) for t in x.numbers if t and t[0]]
                else:
                    e = self.new("math", "Math " + x.tex, own, "", x.tex)
                self.formulas[e] = x
                self.gap(stream, e)
            elif isinstance(x, n.Citation):
                e = self.new("citation", "Citation " + (x.text or ""), own, x.src, x.text)
                self.put(stream, e, x.text or "", True)
            elif isinstance(x, n.CrossReference):
                e = self.new("reference", f"Reference {x.text or ''} ({x.label})", own, x.src, x.text)
                self.put(stream, e, x.text or "", True)
            elif isinstance(x, n.Hyperlink):
                self.inlines(x.inlines, stream, own)
            elif isinstance(x, n.Footnote):
                num = x.number or ""
                e = self.new("footnote-mark", f"Footnote mark {num}", own, "", num)
                self.put(stream, e, num, True)
                f = self.new("footnote", f"Footnote {num}", own, style="FootnoteText")
                s = []
                self.put(s, f, num, True)
                self.blocks(x.blocks, s, f)
                self.streams.append(s)
            elif isinstance(x, n.Image):
                e = self.new("image", "Image " + x.path, own, x.src)
                self.images[e] = x
                self.gap(stream, e)
            elif isinstance(x, n.Placeholder):
                self.gap(stream, self.hole(x, own))

    def hole(self, x, own):
        name = x.element.lstrip("\\")
        if name in DRAWN:
            e = self.new("tikz", "TikZ picture" if "tikz" in name else "Drawing " + name, own, x.src)
        else:
            e = self.new("placeholder", "Not converted: " + x.element, own, x.src, x.element)
        self.drawn[e] = x
        return e

    def has_words(self, items):
        return any(isinstance(x, n.TextRun) and tokens(x.text) for x in items) or any(isinstance(x, n.Hyperlink) and self.has_words(x.inlines) for x in items)

    def blocks(self, items, stream, parent):
        for b in items:
            if isinstance(b, n.Heading):
                t = n.text(b.inlines)
                e = self.new("heading", f"Heading {b.number or ''} {t}", parent, b.src, t, b.style)
                self.nodes[e] = b
                self.heads[e] = b.number or ""
                self.put(stream, e, b.number or "", True)
                self.inlines(b.inlines, stream, e)
            elif isinstance(b, n.Paragraph):
                if self.has_words(b.inlines):
                    t = n.text(b.inlines)
                    e = self.new("paragraph", "Paragraph " + t, parent, "", t, b.style)
                    self.nodes[e] = b
                    self.inlines(b.inlines, stream, e)
                else:
                    self.inlines(b.inlines, stream, parent)
            elif isinstance(b, n.List):
                e = self.new("list", f"List ({b.kind})", parent)
                for k, it in enumerate(b.items, 1):
                    i = self.new("list-item", f"Item {k}", e)
                    if it.label:
                        self.put(stream, i, it.label, True)
                    if it.term:
                        self.inlines(it.term, stream, i)
                    self.blocks(it.blocks, stream, i)
            elif isinstance(b, n.Table):
                self.table(b, parent)
            elif isinstance(b, n.Figure):
                self.figure(b, parent)
            elif isinstance(b, n.Theorem):
                e = self.new("theorem", f"{b.name} {b.number or ''}", parent, b.src)
                self.put(stream, e, b.name)
                self.put(stream, e, b.number or "", True)
                self.inlines(b.title, stream, e)
                self.blocks(b.blocks, stream, e)
            elif isinstance(b, (n.Container, n.Quote)):
                self.blocks(b.blocks, stream, parent)
            elif isinstance(b, n.CodeBlock):
                self.put(stream, self.new("code", "Code " + b.text, parent, "", b.text, "SourceCode"), b.text)
            elif isinstance(b, n.Placeholder):
                self.gap(stream, self.hole(b, parent))
            elif isinstance(b, n.Bibliography):
                e = self.new("bibliography", "Bibliography", parent)
                for en in b.entries:
                    x = self.new("bib-entry", f"[{en.number}] " + n.text(en.inlines), e, "", n.text(en.inlines), "Bibliography")
                    self.put(stream, x, en.number, True)
                    self.inlines(en.inlines, stream, x)

    def caption(self, b, e):
        if not b.caption:
            return
        t = " ".join(n.text(p.inlines) for p in b.caption if isinstance(p, n.Paragraph))
        c = self.new("caption", f"{b.name} {b.number or ''} caption", e, "", t, next((p.style for p in b.caption if isinstance(p, n.Paragraph)), "Caption"))
        s = []
        self.put(s, c, f"{b.name} {b.number or ''}", True)
        for p in b.caption:
            if isinstance(p, n.Paragraph):
                self.inlines(p.inlines, s, c)
        self.streams.append(s)

    def table(self, b, parent):
        e = self.new("table", f"{b.name} {b.number or ''}".strip(), parent, b.src)
        self.caption(b, e)
        s = []
        for r, row in enumerate(b.rows, 1):
            for k, cell in enumerate(row.cells, 1):
                ce = self.new("cell", f"{b.name} {b.number or ''} cell {r},{k}", e)
                size = len(s)
                for p in cell.blocks:
                    if isinstance(p, n.Paragraph):
                        self.inlines(p.inlines, s, ce)
                    else:
                        self.blocks([p], s, ce)
                if len(s) == size:
                    self.els[ce].status = "empty"
                self.els[ce].expected = short(" ".join(n.text(p.inlines) for p in cell.blocks if isinstance(p, n.Paragraph)), 80)
        self.streams.append(s)

    def figure(self, b, parent):
        e = self.new("figure", f"{b.name} {b.number or ''}".strip(), parent, b.src)
        self.caption(b, e)
        s = []
        self.blocks(b.blocks, s, e)
        self.streams.append(s)

    def block(self, el):
        while el >= 0 and self.els[el].kind in INLINE:
            el = self.els[el].parent
        return el

    def locked(self, el):
        while el >= 0:
            if self.els[el].kind in FIXED:
                return False
            el = self.els[el].parent
        return True

    def starts(self, at):
        t = unicodedata.normalize("NFKC", at.text)
        if at.node is None or len(t) != len(at.text):
            return None
        out = [m.start() for m in WORD.finditer(t)]
        return out if len(out) == len(at.toks) else None

    def ahead(self):
        top = [x.page for e in self.els if e.parent == -1 and e.kind in ("title", "author", "date", "abstract")
               and e.status in ("mapped", "partial") for x in e.boxes]
        out = []
        for b, lo, hi in self.tops if top else []:
            ps = [x.page for e in self.els[lo:hi] if e.status in ("mapped", "partial") for x in e.boxes]
            if not ps or min(ps) >= min(top):
                break
            out.append(id(b))
        return out

    def breaks(self):
        out = {}
        self.free = {self.block(e.parent) for e in self.els if e.kind == "placeholder" or e.kind in ("math", "equation") and not self.formulas[e.id].omml}
        hits, words, prev = Counter(), Counter(), {}
        for s in self.streams:
            for at in s:
                if at.kind == "t" and at.node is not None:
                    b = self.block(at.el)
                    words[b] += len(at.toks)
                    for j in at.hit:
                        if j is None:
                            continue
                        hits[b] += 1
                        if j < prev.get(b, -1):
                            self.free.add(b)
                        prev[b] = j
        self.free |= {b for b in words if hits[b] < 0.95 * words[b]}
        for s in self.streams:
            main = s is self.flow
            last = None
            for at in s:
                if at.kind == "s" and self.els[at.el].kind == "equation":
                    e = self.els[at.el]
                    li, end = self.line_at(e), self.line_at(e, -1)
                    if li is None or end is None or not self.locked(at.el) or self.block(e.parent) in self.free:
                        last = None
                        continue
                    if last is not None:
                        self.mark(out, last, (at, 0, li), None, main)
                    last = (at, 0, end, None)
                    continue
                if at.kind == "s" and self.els[at.el].kind not in INLINE:
                    last = None
                if at.kind == "s" and at.el in self.formulas and last is not None:
                    li = self.line_at(self.els[at.el])
                    if li is not None and li != last[2] and self.block(at.el) == self.block(last[0].el) and self.block(at.el) not in self.free:
                        x, y = self.lines[last[2]], self.lines[li]
                        if (x.page, x.column) == (y.page, y.column):
                            out.setdefault(id(self.formulas[at.el]), []).append((0, "line", x.x1 - x.x0))
                    if li is not None:
                        last = (last[0], last[1], li, None)
                if at.kind != "t":
                    continue
                fixed = not self.locked(at.el)
                spots = None if fixed else self.starts(at)
                for k, j in enumerate(at.hit):
                    if j is None:
                        continue
                    t = self.toks[j]
                    li = self.gline[t.first]
                    if last is not None and li != last[2] and not fixed:
                        self.mark(out, last, (at, k, li), spots, main)
                    nxt = j + 1 < len(self.toks) and self.toks[j + 1]
                    if spots and nxt and self.block(at.el) not in self.free and at.toks[k] != t.text and at.toks[k] == t.text + nxt.text and self.tokown[j + 1] == at.el \
                            and self.gline[nxt.first] != li:
                        ln = self.lines[li]
                        out.setdefault(id(at.node), []).append((spots[k] + len(t.text), "hyphen", ln.x1 - ln.x0))
                        li = self.gline[nxt.first]
                    last = (at, k, li, spots)
        return {k: sorted(v) for k, v in out.items()}

    def line_at(self, e, k=0):
        if e.status not in ("mapped", "partial") or not e.boxes:
            return None
        b = e.boxes[k]
        for i in range(len(self.lines)) if k == 0 else reversed(range(len(self.lines))):
            ln = self.lines[i]
            if ln.page == b.page and ln.region == "body" and b.y0 - 1 <= ln.y <= b.y1 + 1 and ln.x0 <= b.x1 and ln.x1 >= b.x0:
                return i
        return None

    def mark(self, out, a, b, spots, main):
        x, y = self.lines[a[2]], self.lines[b[2]]
        if (x.page, x.column) == (y.page, y.column):
            kind = "line"
        elif main and x.page != y.page and x.column == y.column == 0:
            kind = "page"
        else:
            return
        if self.els[b[0].el].kind == "equation":
            if kind == "page":
                out.setdefault(id(self.formulas[b[0].el]), []).append((0, kind, None))
            return
        eq = self.els[a[0].el].kind == "equation"
        if self.block(self.els[a[0].el].parent if eq else a[0].el) != self.block(b[0].el):
            node = self.nodes.get(self.block(b[0].el))
            if kind != "line" and node is not None:
                out.setdefault(id(node), []).append((-1, kind, None))
        elif self.block(b[0].el) in self.free:
            return
        elif eq:
            if kind == "page":
                out.setdefault(id(self.formulas[a[0].el]), []).append((1, kind, None))
        elif spots:
            out.setdefault(id(b[0].node), []).append((spots[b[1]], kind, x.x1 - x.x0))
        elif a[3]:
            at, k = a[0], a[1]
            out.setdefault(id(at.node), []).append((a[3][k] + len(at.toks[k]), kind, x.x1 - x.x0))

    def body(self, j):
        return self.lines[self.gline[self.toks[j].first]].region == "body"

    def page_of(self, j):
        return self.lines[self.gline[self.toks[j].first]].page

    def match(self, atoms, spread=None):
        a = []
        who = []
        for i, at in enumerate(atoms):
            for k, t in enumerate(at.toks):
                if at.hit[k] is None:
                    a.append(t)
                    who.append((i, k))
        if not a:
            return 0
        free = [j for j in range(len(self.toks)) if self.tokown[j] is None and self.body(j)]
        b = [self.toks[j].text for j in free]
        found = [x for x in SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks() if x.size]
        big = [x for x in found if x.size >= 2]
        keep = []
        for x in found:
            i, k = who[x.a]
            if x.size >= 2 or len(a) == 1:
                keep.append(x)
            elif any(abs(x.a - (y.a + y.size)) <= 3 and abs(x.b - (y.b + y.size)) <= 3 or abs(y.a - (x.a + 1)) <= 3 and abs(y.b - (x.b + 1)) <= 3 for y in big):
                keep.append(x)
        if spread is not None and keep:
            top = max(keep, key=lambda x: x.size)
            home = self.page_of(free[top.b])
            keep = [x for x in keep if abs(self.page_of(free[x.b]) - home) <= spread]
        keep = self.alone(keep, atoms, who, free)
        done = 0
        for x in keep:
            for d in range(x.size):
                i, k = who[x.a + d]
                j = free[x.b + d]
                atoms[i].hit[k] = j
                self.tokown[j] = atoms[i].el
                done += 1
        return done

    def alone(self, keep, atoms, who, free):
        mine = {}
        for j, o in enumerate(self.tokown):
            if o is not None:
                mine.setdefault(o, []).append(j)
        count = Counter(atoms[i].el for i, k in who)
        by = {}
        for x in keep:
            by.setdefault(atoms[who[x.a][0]].el, []).append(x)
        out = []
        for x in keep:
            el = atoms[who[x.a][0]].el
            a, b = free[x.b], free[x.b + x.size - 1]
            spots = [(free[y.b], free[y.b + y.size - 1]) for y in by[el] if y is not x] + [(j, j) for j in mine.get(el, [])]
            if x.size <= 2 and spots:
                near = min(max(s - b, a - e) for s, e in spots)
                if near > count[el] + len(mine.get(el, [])) + 40:
                    continue
            out.append(x)
        return out

    def seek(self, at, a, b, lo=0, hi=None):
        hi = len(at.toks) if hi is None else hi
        want = at.toks[lo:hi]
        spots = []
        for j in range(max(a, 0), min(b, len(self.toks)) - len(want) + 1):
            if all(self.tokown[j + d] is None and self.toks[j + d].text == t for d, t in enumerate(want)):
                spots.append(j)
        if len(spots) != 1:
            return False
        for d in range(len(want)):
            at.hit[lo + d] = spots[0] + d
            self.tokown[spots[0] + d] = at.el
        return True

    def take(self, at, lo, hi, js):
        k = hi - lo
        for d in range(k):
            at.hit[lo + d] = js[min(len(js) - 1, round(d * (len(js) - 1) / max(k - 1, 1)))]
        for j in js:
            self.tokown[j] = at.el
        return True

    def stretch(self, j, step, want):
        js = []
        got = ""
        while 0 <= j < len(self.toks) and self.tokown[j] is None and len(got) < len(want):
            js.append(j)
            got = got + self.toks[j].text if step > 0 else self.toks[j].text + got
            j += step
        return (sorted(js), got) if got == want else (None, got)

    def adjacent(self, at, lo, hi, k=0, e=None):
        e = len(at.toks) if e is None else e
        want = "".join(at.toks[k:e])
        if hi is not None:
            for gap in range(3):
                js, got = self.stretch(hi - 1 - gap, -1, want)
                if js and all(self.tokown[x] is None for x in range(js[-1] + 1, hi)):
                    return self.take(at, k, e, js)
        if lo is not None:
            for gap in range(3):
                js, got = self.stretch(lo + 1 + gap, 1, want)
                if js and all(self.tokown[x] is None for x in range(lo + 1, js[0])):
                    return self.take(at, k, e, js)
        return False

    def holes(self, atoms):
        for at in atoms:
            hs = [h for h in at.hit if h is not None]
            if at.kind != "t" or at.soft or not hs or len(hs) == len(at.hit):
                continue
            k = 0
            while k < len(at.hit):
                if at.hit[k] is not None:
                    k += 1
                    continue
                e = k
                while e < len(at.hit) and at.hit[e] is None:
                    e += 1
                lo = at.hit[k - 1] if k > 0 else None
                hi = at.hit[e] if e < len(at.hit) else None
                if not self.adjacent(at, lo, hi, k, e) and (e - k >= 2 or len(at.toks[k]) >= 4):
                    self.seek(at, min(hs) - 60, max(hs) + 60, k, e)
                k = e

    def again(self, atoms):
        for rep in range(2):
            all_hits = [h for b in atoms for h in b.hit if h is not None]
            for i, at in enumerate(atoms):
                if at.kind != "t" or at.soft or not at.toks or any(h is not None for h in at.hit):
                    continue
                lo = next((max(h for h in b.hit if h is not None) for b in reversed(atoms[:i]) if any(h is not None for h in b.hit)), None)
                hi = next((min(h for h in b.hit if h is not None) for b in atoms[i + 1:] if any(h is not None for h in b.hit)), None)
                if self.adjacent(at, lo, hi):
                    continue
                if lo is not None or hi is not None:
                    a = lo + 1 if lo is not None else hi - 60
                    b = hi if hi is not None else lo + 60
                    if self.seek(at, a, b):
                        continue
                    mine = [h for x in atoms if x.el == at.el for h in x.hit if h is not None]
                    if mine and self.seek(at, min(mine) - 30, max(mine) + 30):
                        continue
                    near = [v for v in (lo, hi) if v is not None]
                    if (len(at.toks) >= 2 or len(at.toks[0]) >= 4) and self.seek(at, min(near) - 30, max(near) + 30):
                        continue
                if atoms is not self.flow and all_hits and (len(at.toks) >= 2 or len(at.toks[0]) >= 4):
                    if self.seek(at, min(all_hits) - 10, max(all_hits) + 10):
                        continue
                if len(at.toks) >= 3 and rep == 0 and self.match([at], 0) < 3:
                    for k, h in enumerate(at.hit):
                        if h is not None:
                            self.tokown[h] = None
                            at.hit[k] = None

    def claim(self):
        for s in self.streams:
            for at in s:
                for h in at.hit:
                    if h is not None:
                        t = self.toks[h]
                        for g in range(t.first, t.last + 1):
                            self.owner[g] = at.el

    def ends(self, at):
        hs = [h for h in at.hit if h is not None]
        if not hs:
            return None
        return self.toks[min(hs)].first, self.toks[max(hs)].last

    def hole_atom(self, at):
        if at.kind == "s":
            return True
        return at.soft and self.els[at.el].kind in INLINE and all(h is None for h in at.hit)

    def gaps(self, atoms):
        i = 0
        while i < len(atoms):
            if not self.hole_atom(atoms[i]):
                i += 1
                continue
            j = i + 1
            while j < len(atoms):
                k = j
                while k < len(atoms) and atoms[k].kind == "p":
                    k += 1
                if k < len(atoms) and self.hole_atom(atoms[k]):
                    j = k + 1
                else:
                    break
            group = atoms[i:j]
            p = i - 1
            while p >= 0 and self.ends(atoms[p]) is None:
                p -= 1
            q = j
            while q < len(atoms) and self.ends(atoms[q]) is None:
                q += 1
            quiet = lambda xs: all(x.kind == "p" for x in xs)
            left = i == 0 or p >= 0 and quiet(atoms[p + 1:i]) and atoms[p].hit[-1] is not None
            right = j == len(atoms) or q < len(atoms) and quiet(atoms[j:q]) and atoms[q].hit[0] is not None
            clean = left and right and not (i == 0 and j == len(atoms))
            lead = "".join(x.text for x in atoms[max(p, 0):i] if x.kind == "p") if p >= 0 else ""
            tail = "".join(x.text for x in atoms[j:q] if x.kind == "p") if q < len(atoms) else ""
            self.fill(group, atoms[p] if p >= 0 else None, atoms[q] if q < len(atoms) else None, clean, lead, tail)
            i = j

    def fill(self, group, before, after, clean, plead="", ptail=""):
        seps = []
        slots = []
        for at in group:
            if at.kind == "p":
                if slots:
                    seps.append((len(slots), at.text))
            elif not self.extra.get(at.el):
                slots.append(at)
        group = slots
        if not group:
            return
        if before is None and after is None:
            for at in group:
                self.how[at.el] = "no text before or after it was found"
            return
        if before is not None:
            a = self.ends(before)[1] + 1
        else:
            b0 = self.ends(after)[0]
            a = b0
            while a > 0 and self.owner[a - 1] is None and self.line_of(a - 1).page == self.line_of(b0).page:
                a -= 1
        if after is not None:
            b = self.ends(after)[0]
        else:
            b = a
            while b < len(self.gl) and self.owner[b] is None and self.line_of(b).page == self.line_of(max(a - 1, 0)).page:
                b += 1
        lead = [c for c in (before.text.rstrip()[-3:] if before else "") + plead if not c.isspace() and not word(c)]
        tail = [c for c in ptail + (after.text.lstrip()[:3] if after else "") if not c.isspace() and not word(c)]
        rng = list(range(a, b))
        while rng and not word(self.gl[rng[0]].text) and self.gl[rng[0]].text in lead:
            lead.remove(self.gl[rng[0]].text)
            rng.pop(0)
        while rng and not word(self.gl[rng[-1]].text) and self.gl[rng[-1]].text in tail and self.gl[rng[-1]].text not in ")]":
            tail.remove(self.gl[rng[-1]].text)
            rng.pop()
        rng = [g for g in rng if self.line_of(g).region == "body"]
        mine = [g for g in rng if self.owner[g] is None]
        first = group[0].el
        kind = self.els[first].kind
        if not rng or not mine:
            for at in group:
                self.how[at.el] = "nothing between the text before and after it"
            return
        pages = {self.lines[self.gline[g]].page for g in mine}
        rows = {self.gline[g] for g in mine}
        most = 30 if any(self.els[at.el].kind in ("equation", "tikz", "placeholder", "image") for at in group) else 3
        follow = sorted(pages) == list(range(min(pages), max(pages) + 1))
        multi = len(group) > 1 and all(self.els[at.el].kind in ("equation", "math") for at in group) and self.sync.ok
        spread = follow and (kind == "placeholder" and len(pages) <= 3 or multi and len(pages) <= 2)
        if len(pages) > 1 and not spread or len(rows) > most * len(group) or len(mine) < (0.5 if multi else 0.8) * len(rng):
            near = self.beside(before, after) if len(group) == 1 and kind in INLINE else []
            if near:
                for g in near:
                    self.owner[g] = first
                self.how[first] = "on the same line as the text next to it"
                return
            for at in group:
                self.how[at.el] = f"the PDF text between its neighbours is not contiguous ({len(pages)} pages, {len(rows)} lines, {len(rng) - len(mine)} of {len(rng)} glyphs taken)"
            return
        how = "between its neighbours" if clean else "between its neighbours (neighbour text only partly found)"
        if len(group) > 1 and all(self.els[at.el].kind in INLINE for at in group):
            parts = self.cut_at(mine, group, seps)
            if parts:
                for at, part in zip(group, parts):
                    for g in part:
                        self.owner[g] = at.el
                    self.how[at.el] = how + "; split at the punctuation between it and its neighbour"
                return
        if len(group) > 1 and all(self.els[at.el].kind in ("equation", "math") for at in group):
            parts = self.split(mine, len(group))
            if parts is None and len(pages) > 1:
                for at in group:
                    self.how[at.el] = "several equations across a page break could not be told apart"
                return
            if parts:
                for at, part in zip(group, parts):
                    for g in part:
                        self.owner[g] = at.el
                    self.how[at.el] = how + "; split from the equations next to it"
                return
        for g in mine:
            self.owner[g] = first
        self.how[first] = how
        for at in group[1:]:
            self.how[at.el] = f"shares its place with element {first}"

    def cut_at(self, gs, group, seps):
        if self.sync.ok and all(self.els[at.el].kind == "math" for at in group):
            rows = {self.gline[g] for g in gs}
            spans = []
            for m in self.maths:
                for li in rows:
                    ln = self.lines[li]
                    if m.page == ln.page and abs(m.base - ln.y) < 0.6 and m.x1 > ln.x0 and m.x0 < ln.x1:
                        spans.append(m)
                        break
            spans.sort(key=lambda m: (m.base, m.x0))
            if len(spans) == len(group):
                out = [[g for g in gs if sp.x0 - 0.5 <= (self.gl[g].x0 + self.gl[g].x1) / 2 <= sp.x1 + 0.5 and abs(self.lines[self.gline[g]].y - sp.base) < 0.6] for sp in spans]
                if all(out):
                    return out
        if len(seps) != len(group) - 1:
            return None
        out = []
        start = 0
        for k, sep in seps:
            want = "".join(c for c in sep if not c.isspace())
            hit = None
            for i in range(start + 1, len(gs)):
                s = ""
                j = i
                while j < len(gs) and len(s) < len(want):
                    s += self.gl[gs[j]].text
                    j += 1
                after = gs[j] if j < len(gs) else None
                spaced = after is None or self.gline[after] != self.gline[gs[j - 1]] or self.gl[after].x0 - self.gl[gs[j - 1]].x1 >= 0.2 * self.gl[after].size
                if s == want and spaced:
                    hit = (i, j)
                    break
            if hit is None or not want:
                return None
            out.append(gs[start:hit[0]])
            start = hit[1]
        out.append(gs[start:])
        return out if all(out) else None

    def beside(self, before, after):
        out = []
        if before is not None:
            g = self.ends(before)[1] + 1
            while g < len(self.gl) and self.owner[g] is None and self.gline[g] == self.gline[g - 1]:
                out.append(g)
                g += 1
        if not out and after is not None:
            g = self.ends(after)[0] - 1
            while g >= 0 and self.owner[g] is None and self.gline[g] == self.gline[g + 1]:
                out.insert(0, g)
                g -= 1
        return out

    def envs(self, f):
        if f in self.ranges:
            return self.ranges[f]
        out = []
        try:
            text = (self.root / f).read_text("utf-8", "replace")
        except OSError:
            text = ""
        clean = "\n".join(t.split("%")[0] if "\\%" not in t else t for t in text.splitlines())
        for m in DISPLAY.finditer(clean):
            if m[1]:
                end = clean.find("\\end{" + m[1] + m[2] + "}", m.end())
            elif m[0] == "\\[":
                end = clean.find("\\]", m.end())
            else:
                end = clean.find("$$", m.end())
            if end < 0:
                continue
            a = clean.count("\n", 0, m.start()) + 1
            b = clean.count("\n", 0, end) + 1
            if not out or a > out[-1][1]:
                out.append((a, b))
        self.ranges[f] = out
        return out

    def split(self, gs, k):
        rows = []
        for g in gs:
            if not rows or rows[-1][0] != self.gline[g]:
                rows.append((self.gline[g], []))
            rows[-1][1].append(g)
        if len(rows) < k:
            return None
        if self.sync.ok:
            keys = []
            for li, part in rows:
                v = self.votes(part)
                keys.append(v.most_common(1)[0][0] if v else None)
            cuts = [i for i in range(1, len(rows)) if keys[i] and keys[i - 1] and keys[i] != keys[i - 1]]
            if len(cuts) == k - 1:
                return self.parts(rows, cuts)
            ids = []
            for key in keys:
                hit = "out"
                if key:
                    for n, (a, b) in enumerate(self.envs(key[0])):
                        if a <= key[1] <= b:
                            hit = (key[0], n)
                            break
                else:
                    hit = ids[-1] if ids else "out"
                ids.append(hit)
            envs = []
            for x in ids:
                if x != "out" and x not in envs:
                    envs.append(x)
            if len(envs) == k:
                return [[g for (li, part), x in zip(rows, ids) if x == env for g in part] for env in envs]
        if len({self.lines[li].page for li, part in rows}) > 1:
            return None
        def gap(i):
            a = self.glyph_box(rows[i - 1][1])
            b = self.glyph_box(rows[i][1])
            return b.y0 - a.y1
        cuts = sorted(sorted(range(1, len(rows)), key=gap, reverse=True)[:k - 1])
        return self.parts(rows, cuts)

    def parts(self, rows, cuts):
        out = []
        last = 0
        for c in cuts + [len(rows)]:
            out.append([g for li, part in rows[last:c] for g in part])
            last = c
        return out

    def line_of(self, g):
        return self.lines[self.gline[g]]

    def prefix(self):
        first = {}
        for g, o in enumerate(self.owner):
            if o is not None and o not in first:
                first[o] = g
        for el, g in first.items():
            e = self.label_of(el)
            if e is None:
                continue
            k = g - 1
            while k >= 0 and self.gline[k] == self.gline[g] and self.owner[k] is None and self.gl[k + 1].x0 - self.gl[k].x1 < 2.5 * self.gl[k].size:
                self.owner[k] = e
                k -= 1

    def tidy(self):
        self.prefix()
        g = 0
        while g < len(self.gl):
            if self.owner[g] is not None or self.line_of(g).region != "body":
                g += 1
                continue
            h = g
            while h < len(self.gl) and self.owner[h] is None and self.line_of(h).region == "body":
                h += 1
            left = self.owner[g - 1] if g > 0 else None
            right = self.owner[h] if h < len(self.gl) else None
            span = {self.gline[k] for k in range(g, h)}
            same = g > 0 and h < len(self.gl) and self.line_of(g - 1).page == self.line_of(h).page
            if left is not None and left == right and same and h - g <= 40 and len(span) <= 2:
                for k in range(g, h):
                    self.owner[k] = left
            g = h
        for g, o in enumerate(self.owner):
            if o is not None or word(self.gl[g].text) or self.line_of(g).region != "body":
                continue
            prev = self.owner[g - 1] if g > 0 and self.gline[g - 1] == self.gline[g] else None
            nxt = self.owner[g + 1] if g + 1 < len(self.gl) and self.gline[g + 1] == self.gline[g] else None
            self.owner[g] = (nxt or prev) if self.gl[g].text in OPENS else (prev if prev is not None else nxt)

    def label_of(self, el):
        while el is not None and el >= 0:
            e = self.els[el]
            if e.kind in LABELS:
                return el
            if e.kind not in ("paragraph",):
                return None
            el = e.parent
        return None

    def glyph_box(self, gs):
        return Box(self.line_of(gs[0]).page, min(self.gl[g].x0 for g in gs), min(self.gl[g].y0 for g in gs), max(self.gl[g].x1 for g in gs), max(self.gl[g].y1 for g in gs))

    def owned(self):
        out = {}
        for g, o in enumerate(self.owner):
            if o is not None:
                out.setdefault(o, []).append(g)
        return out

    def add(self, el, box):
        self.extra.setdefault(el, []).append(box)

    def path(self, src):
        rel = src.rsplit(":", 2)[0] if src.count(":") >= 2 else src
        return self.root / rel, rel

    def records(self, page, y0, y1, x0, x1):
        out = Counter()
        for r in self.byp.get(page, []):
            if y0 - 1 <= r.y <= y1 + 1 and x0 - 2 <= r.x <= x1 + 2:
                f = self.files.get(r.tag)
                if f:
                    out[(f, r.line)] += 1
        return out

    def votes(self, gs):
        out = Counter()
        rows = {}
        for g in gs:
            rows.setdefault(self.gline[g], []).append(g)
        for li, part in rows.items():
            b = self.glyph_box(part)
            ln = self.lines[li]
            v = self.records(b.page, min(b.y0, ln.y), max(b.y1, ln.y), b.x0, b.x1)
            if v:
                out[v.most_common(1)[0][0]] += 1
        return out

    def where(self, votes):
        if not votes:
            return ""
        files = Counter()
        for (f, line), k in votes.items():
            files[f] += k
        f = files.most_common(1)[0][0]
        ls = sorted(line for (g, line) in votes if g == f)
        return f"{f}:{ls[0]}" if ls[0] == ls[-1] else f"{f}:{ls[0]}-{ls[-1]}"

    def index(self):
        self.byp = {}
        self.files = {}
        if not self.sync.ok:
            return
        for t, p in self.sync.inputs.items():
            q = Path(p if Path(p).is_absolute() else Path(self.sync.root) / p)
            try:
                rel = q.resolve().relative_to(self.root.resolve())
            except (ValueError, OSError):
                continue
            if q.suffix == ".tex":
                self.files[t] = rel.as_posix()
        for r in self.sync.recs:
            if r.kind in "xkg$":
                self.byp.setdefault(r.page, []).append(r)
        self.maths = self.sync.maths()

    def hboxes(self, page, b, cs):
        out = []
        for r in self.sync.recs:
            if r.page != page or r.kind != "(" or r.h + r.d <= 0 or r.w <= 0:
                continue
            y0, y1 = r.y - r.h, r.y + r.d
            if y0 < b.y0 - 3 or y1 > b.y1 + 3 or r.x + r.w < b.x0 or r.x > b.x1:
                continue
            if any(r.x - 1 <= x <= r.x + r.w + 1 and y0 - 1 <= y <= y1 + 1 for x, y in cs):
                out.append(Box(page, r.x, y0, r.x + r.w, y1))
        return out

    def equations(self, own):
        for el, want in list(self.nums.items()) + [(e.id, None) for e in self.els if e.kind == "equation" and e.id not in self.nums]:
            gs = own.get(el, [])
            if not gs:
                continue
            b = self.glyph_box(gs)
            cs = [((self.gl[g].x0 + self.gl[g].x1) / 2, (self.gl[g].y0 + self.gl[g].y1) / 2) for g in gs]
            hb = self.hboxes(b.page, b, cs) if self.sync.ok else []
            if hb:
                self.add(el, Box(b.page, min(a.x0 for a in hb), min(a.y0 for a in hb), max(a.x1 for a in hb), max(a.y1 for a in hb)))
                self.conf_hint[el] = "high"
            rows = {}
            for g in gs:
                rows.setdefault(self.gline[g], []).append(g)
            taken = set()
            for num in want or []:
                k = self.new("equation-number", f"Equation number ({num})", el, "", f"({num})")
                hit = None
                for li, part in rows.items():
                    part = sorted(part, key=lambda g: self.gl[g].x0)
                    s = "".join(self.gl[g].text for g in part)
                    at = s.rfind(f"({num})")
                    if at < 0:
                        continue
                    pos = 0
                    pick = []
                    for g in part:
                        if at <= pos < at + len(num) + 2:
                            pick.append(g)
                        pos += len(self.gl[g].text)
                    if pick and (part[-1] in pick or part[0] in pick):
                        hit = pick
                        break
                if not hit:
                    hit = self.tag_at_end(rows, taken)
                if hit:
                    taken.update(hit)
                    for g in hit:
                        self.owner[g] = k
                    self.how[k] = "found inside its equation"
                else:
                    self.how[k] = f"({num}) was not found in the equation"

    def tag_at_end(self, rows, taken):
        for li, part in rows.items():
            part = sorted(part, key=lambda g: self.gl[g].x0)
            if not part or self.gl[part[-1]].text != ")" or part[-1] in taken:
                continue
            k = len(part) - 2
            while k >= 0 and self.gl[part[k]].text != "(" and len(part) - k <= 10:
                k -= 1
            if k >= 0 and self.gl[part[k]].text == "(" and (k == 0 or self.gl[part[k]].x0 - self.gl[part[k - 1]].x1 > 2 * self.gl[part[k]].size):
                return part[k:]
        return None

    def pictures(self):
        used = set()
        for el, img in self.images.items():
            pick = None
            how = ""
            if self.sync.ok and img.src:
                f, rel = self.path(img.src)
                line = int(img.src.split(":")[-2]) if img.src.count(":") >= 2 else 0
                boxes = self.sync.boxes(f, line) if line else []
                for s in self.shapes:
                    if s.kind != "image" or id(s) in used:
                        continue
                    for a in boxes:
                        if a.page == s.page and abs((a.y1 - a.y0) - (s.y1 - s.y0)) <= 1 and a.x0 - 1 <= s.x0 and s.x1 <= a.x1 + 1:
                            pick, how = s, "SyncTeX line box of \\includegraphics has its size"
                            break
                    if pick:
                        break
            if pick is None:
                pick, how = self.near(el, used)
            if pick:
                used.add(id(pick))
                self.add(el, Box(pick.page, pick.x0, pick.y0, pick.x1, pick.y1))
                self.how[el] = how
                self.conf_hint[el] = "high" if how.startswith("SyncTeX") else "medium"
            else:
                self.how[el] = "no image in the PDF could be matched"

    def near(self, el, used):
        e = self.els[el]
        cap = next((c for c in self.els if c.parent == e.parent and c.kind == "caption"), None)
        own = self.owned()
        gs = own.get(cap.id, []) if cap else []
        if not gs:
            return None, ""
        b = self.glyph_box(gs)
        best = None
        for s in self.shapes:
            if s.kind != "image" or id(s) in used or s.page != b.page:
                continue
            if s.x1 < b.x0 - 40 or s.x0 > b.x1 + 40:
                continue
            d = min(abs(b.y0 - s.y1), abs(s.y0 - b.y1))
            if best is None or d < best[0]:
                best = (d, s)
        if best and best[0] < 120:
            return best[1], "nearest image to its caption"
        return None, ""

    def end_line(self, x):
        f, rel = self.path(x.src)
        try:
            text = f.read_text("utf-8", "replace").splitlines()
            start = int(x.src.split(":")[-2])
        except (OSError, ValueError, IndexError):
            return f, 0
        name = x.element.lstrip("\\")
        if name == "tikz":
            return f, start
        depth = 0
        for i in range(start - 1, len(text)):
            t = text[i].split("%")[0]
            depth += t.count("\\begin{" + name + "}") - t.count("\\end{" + name + "}")
            if depth <= 0 and "\\end{" + name + "}" in t:
                return f, i + 1
        return f, 0

    def drawings(self, own, late):
        for el, x in self.drawn.items():
            e = self.els[el]
            if e.kind != "tikz" or (late and self.extra.get(el)):
                continue
            box = None
            if not late and self.sync.ok and x.src:
                f, line = self.end_line(x)
                cands = [a for a in self.sync.boxes(f, line) if a.kind == "(" and (a.y1 - a.y0) > 1 and (a.x1 - a.x0) > 1] if line else []
                if cands:
                    a = cands[0]
                    box = Box(a.page, a.x0, a.y0, a.x1, a.y1)
                    self.how[el] = f"SyncTeX box of line {line}"
            if late:
                gs = own.get(el, [])
                if gs:
                    box = self.glyph_box(gs)
                    self.how[el] = "text between its neighbours"
            if box is None:
                continue
            inside = [s for s in self.shapes if s.page == box.page and s.x0 >= box.x0 - 1 and s.x1 <= box.x1 + 1 and s.y0 >= box.y0 - 1 and s.y1 <= box.y1 + 1]
            self.add(el, box)
            self.drawn_count[el] = len(inside)
            for g, o in enumerate(self.owner):
                if o is None:
                    gb = self.gl[g]
                    if self.line_of(g).page == box.page and box.x0 - 1 <= gb.x0 and gb.x1 <= box.x1 + 1 and box.y0 - 1 <= gb.y0 and gb.y1 <= box.y1 + 1:
                        self.owner[g] = el

    def run(self):
        self.index()
        self.match(self.flow)
        for s in self.streams[1:]:
            self.match(s, 1)
        for s in self.streams:
            self.again(s)
            self.holes(s)
        self.claim()
        self.prefix()
        self.pictures()
        self.drawings({}, False)
        for s in self.streams:
            self.gaps(s)
        self.equations(self.owned())
        self.drawings(self.owned(), True)
        self.tidy()
        self.rules(self.owned())
        self.finish(self.owned())

    def rules(self, own):
        for t in self.els:
            if t.kind != "table":
                continue
            gs = [g for c in self.els if c.parent == t.id and c.kind == "cell" for g in own.get(c.id, [])]
            if not gs:
                continue
            pages = Counter(self.line_of(g).page for g in gs)
            page = pages.most_common(1)[0][0]
            b = self.glyph_box([g for g in gs if self.line_of(g).page == page])
            lines = [x for x in self.shapes if x.page == page and x.kind in ("line", "rect") and b.y0 - 8 <= x.y0 and x.y1 <= b.y1 + 8 and min(x.x1, b.x1) - max(x.x0, b.x0) > 0.5 * max(x.x1 - x.x0, 1)]
            if lines:
                self.add(t.id, Box(page, min([b.x0] + [x.x0 for x in lines]), min([b.y0] + [x.y0 for x in lines]), max([b.x1] + [x.x1 for x in lines]), max([b.y1] + [x.y1 for x in lines])))
                self.how[t.id] = f"{len(lines)} rules"

    def fragments(self, gs):
        rows = {}
        for g in gs:
            rows.setdefault(self.gline[g], []).append(g)
        return [self.glyph_box(part) for part in rows.values()]

    def inside(self, g, b):
        c = self.gl[g]
        x = (c.x0 + c.x1) / 2
        y = (c.y0 + c.y1) / 2
        return b.x0 < x < b.x1 and b.y0 < y < b.y1

    def foreign(self, u, a, b, fam):
        for li in self.on_page.get(u.page, []):
            y0, y1 = self.span[li]
            if y1 < u.y0 or y0 > u.y1:
                continue
            for g in self.at[li]:
                o = self.owner[g]
                if o is not None and o not in fam and self.inside(g, u) and not self.inside(g, a) and not self.inside(g, b):
                    return True
        return False

    def cluster(self, boxes, fam=None):
        out = []
        for b in sorted(boxes, key=lambda b: (b.page, b.y0, b.x0)):
            out.append(Box(b.page, round(b.x0, 2), round(b.y0, 2), round(b.x1, 2), round(b.y1, 2)))
        changed = True
        while changed:
            changed = False
            for i in range(len(out)):
                for j in range(i + 1, len(out)):
                    a, b = out[i], out[j]
                    if a.page == b.page and a.x0 <= b.x1 + 2 and b.x0 <= a.x1 + 2 and a.y0 <= b.y1 + 4 and b.y0 <= a.y1 + 4:
                        u = Box(a.page, min(a.x0, b.x0), min(a.y0, b.y0), max(a.x1, b.x1), max(a.y1, b.y1))
                        if fam is not None and self.foreign(u, a, b, fam):
                            continue
                        out[i] = u
                        del out[j]
                        changed = True
                        break
                if changed:
                    break
        return sorted(out, key=lambda b: (b.page, b.x0 > self.lay.left + self.lay.text_width / 2 if self.lay.measured else 0, b.y0))

    def finish(self, own):
        kids = {}
        for e in self.els:
            kids.setdefault(e.parent, []).append(e.id)
        atoms = {}
        for s in self.streams:
            for at in s:
                atoms.setdefault(at.el, []).append(at)
        every = {}
        self.at = {}
        for g, li in enumerate(self.gline):
            self.at.setdefault(li, []).append(g)
        self.on_page = {}
        self.span = {}
        for li, gs in self.at.items():
            self.on_page.setdefault(self.lines[li].page, []).append(li)
            self.span[li] = (min(self.gl[g].y0 for g in gs), max(self.gl[g].y1 for g in gs))

        def tree(el):
            out = {el}
            for k in kids.get(el, []):
                out |= tree(k)
            return out

        def gather(el):
            if el in every:
                return every[el]
            gs = list(own.get(el, []))
            ex = list(self.extra.get(el, []))
            for k in kids.get(el, []):
                if self.els[k].kind == "footnote" and self.els[el].kind != "footnote":
                    gather(k)
                    continue
                a, b = gather(k)
                gs += a
                ex += b
            every[el] = (gs, ex)
            return every[el]

        for e in self.els:
            gs, ex = gather(e.id)
            e.boxes = self.cluster(self.fragments(gs) + ex, tree(e.id))
            if gs:
                e.order = min(gs)
                ys = sorted((self.lines[self.gline[g]].page, self.lines[self.gline[g]].y) for g in gs)
                e.first, e.last = ys[0][1], ys[-1][1]
            elif ex:
                e.order = self.first_after(ex[0])
            mine = sorted(own.get(e.id, []))
            e.found = short(self.text_of(mine), 80)
            if mine:
                e.own = self.glyph_box([g for g in mine if self.gline[g] == self.gline[mine[0]]])
            ws = [g for g in mine if word(self.gl[g].text)] or mine
            if ws:
                e.font, e.size = Counter((self.gl[g].font, round(self.gl[g].size, 1)) for g in ws).most_common(1)[0][0]
                e.first_font, e.first_size = self.gl[ws[0]].font, round(self.gl[ws[0]].size, 1)
        for e in sorted(self.els, key=lambda e: -self.depth(e)):
            self.judge(e, own, kids, atoms)

    def typed(self, src, words, slack=1):
        try:
            f, rng = src.split(":")[:2]
            lo, hi = (int(x) for x in (rng.split("-") + [rng])[:2])
        except ValueError:
            return True
        if f not in self.texts:
            try:
                self.texts[f] = (self.root / f).read_text("utf-8", "replace").splitlines()
            except OSError:
                self.texts[f] = None
        lines = self.texts[f]
        if lines is None:
            return True
        have = set(tokens(" ".join(lines[max(lo - 1 - slack, 0):hi + slack])))
        long = [w for w in words if len(w) >= 4] or words
        return any(w in have for w in long)

    def search(self, words):
        long = sorted({w for w in words if len(w) >= 4}, key=len, reverse=True)[:6]
        if not long:
            return ""
        best = []
        top = 0
        for f in sorted(set(self.files.values())):
            self.typed(f"{f}:1", [])
            for i, t in enumerate(self.texts.get(f) or [], 1):
                have = set(tokens(t.split("%")[0]))
                k = sum(w in have for w in long)
                if k > top:
                    best, top = [(f, i)], k
                elif k == top and k:
                    best.append((f, i))
        if top < min(2, len(long)) or not best:
            return ""
        rows = [i for f, i in best]
        f = best[0][0]
        if len({x for x, i in best}) > 1 or max(rows) - min(rows) > 10:
            return ""
        lines = self.texts.get(f) or []
        lo, hi = min(rows), max(rows)
        if len(rows) > 1:
            while lo > 1 and set(tokens(lines[lo - 2].split("%")[0])) & set(long):
                lo -= 1
            while hi < len(lines) and set(tokens(lines[hi].split("%")[0])) & set(long):
                hi += 1
        return f"{f}:{lo}" + (f"-{hi}" if hi > lo else "")

    def before(self, src, words):
        try:
            f, rng = src.split(":")[:2]
            hi = int(rng.split("-")[-1])
        except ValueError:
            return ""
        lines = self.texts.get(f) or []
        if not words:
            return ""
        hits = []
        for i in range(min(hi, len(lines)), max(hi - 80, 0), -1):
            line = lines[i - 1].split("%")[0]
            t = tokens(line)
            if any(t[k:k + len(words)] == words for k in range(len(t) - len(words) + 1)):
                hits.append(i)
            if "\\begin{" in line:
                break
        return f"{f}:{hits[0]}" if len(hits) == 1 else ""

    def depth(self, e):
        d = 0
        while e.parent >= 0:
            d += 1
            e = self.els[e.parent]
        return d

    def first_after(self, b):
        for g, x in enumerate(self.gl):
            ln = self.line_of(g)
            if ln.page > b.page or ln.page == b.page and ln.y >= b.y1:
                return g
        return len(self.gl)

    def text_of(self, gs):
        out = []
        last = None
        for g in gs:
            if last is not None and (self.gline[g] != self.gline[last] or self.gl[g].x0 - self.gl[last].x1 > GAP * self.gl[g].size):
                out.append(" ")
            out.append(self.gl[g].text)
            last = g
        return "".join(out)

    def judge(self, e, own, kids, atoms):
        mine = own.get(e.id, [])
        votes = self.votes(mine) if mine and self.sync.ok else Counter()
        if votes and not e.src:
            e.src = self.where(votes)
        elif votes and e.src:
            at = self.where(votes)
            try:
                line = int(e.src.split(":")[1])
                lo, hi = [int(x) for x in (at.split(":")[1].split("-") + [at.split(":")[1].split("-")[0]])[:2]]
                if not lo - 3 <= line <= hi + 3:
                    e.note = f"SyncTeX places it at {at}"
            except (ValueError, IndexError):
                pass
        sync = "high" if votes and not e.note else "medium"
        located = bool(e.boxes)
        k = e.kind
        if e.status == "empty":
            e.confidence = "none"
            e.note = "empty cell: no position, none is invented"
            return
        if k in ("math", "citation", "reference", "footnote-mark", "placeholder", "equation", "image", "tikz", "equation-number"):
            return self.slot(e, located, mine, sync, kids)
        hard = [h for at in atoms.get(e.id, []) if at.kind == "t" and not at.soft for h in at.hit]
        if not hard:
            return self.group(e, kids)
        words = [t for at in atoms.get(e.id, []) if at.kind == "t" and not at.soft for t in at.toks]
        if votes and not self.typed(e.src, words, 0 if e.kind == "cell" else 1):
            at = self.search(words) or self.before(e.src, words)
            if at:
                e.note = f"typed at {at}, typeset at {e.src}"
                e.src = at
            else:
                e.note = f"SyncTeX gives {e.src}, which does not contain its text; source not given"
                e.src = ""
                sync = "medium"
        n = len(hard)
        found = sum(h is not None for h in hard)
        ends = found == n if n <= 3 else (hard[0] is not None or hard[1] is not None) and (hard[-1] is not None or hard[-2] is not None)
        if found == n:
            e.status, e.confidence, e.same = "mapped", sync, "yes"
        elif ends and found >= 0.8 * n:
            e.status, e.confidence, e.same = "mapped", sync, "no"
            e.note = e.note or f"{n - found} of {n} words differ from the document model"
        elif found:
            e.status = "partial"
            e.confidence = "medium" if found >= 0.5 * n and votes else "low"
            e.note = e.note or f"only {found} of {n} words found; its extent is uncertain"
        elif located:
            e.status, e.confidence = "partial", "low"
            e.note = e.note or "no words matched; located through neighbouring text only"
        else:
            e.status, e.confidence = "missing", "none"
            e.note = e.note or "its text was not found in the PDF"
        if e.status == "mapped" and self.heads.get(e.id):
            first = min(self.toks[h].first for h in hard if h is not None)
            head = squeeze(self.text_of([g for g in sorted(mine) if g < first]))
            want = squeeze(self.heads[e.id])
            if not head.endswith(want):
                e.same = "no"
                e.note = (e.note + "; " if e.note else "") + f"the PDF numbers it '{short(self.text_of([g for g in sorted(mine) if g < first]), 20)}', the document model '{self.heads[e.id]}'"

    def slot(self, e, located, mine, sync, kids):
        how = self.how.get(e.id, "")
        clean = how.startswith("between its neighbours") and "partly" not in how
        k = e.kind
        if not located:
            e.status, e.confidence = "missing", "none"
            e.note = how or "not found"
            return
        if k == "tikz":
            e.status = "partial"
            e.confidence = "high" if how.startswith("SyncTeX") and self.drawn_count.get(e.id) else "medium"
            e.note = f"outer box only ({how}); {self.drawn_count.get(e.id, 0)} drawn shapes inside, not mapped individually"
            return
        if k == "placeholder":
            e.status, e.confidence = "partial", "medium" if clean else "low"
            e.note = "not converted; only the place of its PDF output is known"
            return
        if k == "image":
            e.status, e.confidence = "mapped", self.conf_hint.get(e.id, "medium")
            e.note = how
            return
        if k == "equation-number":
            p = self.els[e.parent]
            e.status, e.confidence = "mapped", "high" if self.conf_hint.get(p.id) == "high" else "medium"
            got = self.text_of(sorted(mine))
            e.same = "yes" if squeeze(got) == squeeze(e.expected) else "no"
            if e.same == "no":
                e.note = f"the PDF shows '{got}', the document model has '{e.expected}'"
            return
        if k == "equation":
            missing = [self.els[c].name for c in kids.get(e.id, []) if self.els[c].kind == "equation-number" and not self.els[c].boxes]
            if any(self.els[c].same == "no" for c in kids.get(e.id, [])):
                e.same = "no"
            box = self.conf_hint.get(e.id) == "high"
            if not clean:
                e.status, e.confidence = "partial", "low"
                e.note = how
            elif missing:
                e.status, e.confidence = "partial", "medium"
                e.note = "missing " + ", ".join(missing)
            else:
                e.status = "mapped"
                e.confidence = "high" if box else "medium"
                e.note = "" if box else "no SyncTeX box"
            return
        if k == "math":
            e.status = "mapped" if clean else "partial"
            e.confidence = sync if clean else "low"
            e.note = "" if clean else how
            return
        got = squeeze(self.text_of(sorted(mine)))
        want = squeeze(e.expected)
        direct = how == ""
        if direct or clean or how.startswith("on the same line"):
            e.status, e.confidence = "mapped", sync
        else:
            e.status, e.confidence = "partial", "low"
            e.note = how
        e.same = "yes" if got == want else "no"
        if got != want:
            e.note = (e.note + "; " if e.note else "") + f"the PDF shows '{short(self.text_of(sorted(mine)), 30)}', the document model has '{short(e.expected, 30)}'"

    def group(self, e, kids):
        cs = [self.els[c] for c in kids.get(e.id, []) if self.els[c].status != "empty"]
        if not cs:
            if e.boxes:
                e.status, e.confidence = "partial", "low"
            return
        ok = [c for c in cs if c.status == "mapped"]
        seen = [c for c in cs if c.status in ("mapped", "partial")]
        if len(ok) == len(cs):
            e.status = "mapped"
        elif seen:
            e.status = "partial"
            e.note = f"{len(ok)} of {len(cs)} parts mapped"
            if any(c.kind == "tikz" for c in cs):
                e.note += "; contains drawn graphics (outer box only)"
        else:
            e.status = "missing"
            e.note = e.note or "none of its parts was located"
        e.confidence = min((c.confidence for c in seen), key=lambda c: RANK[c], default="none")
        if e.status == "missing":
            e.confidence = "none"

    def result(self):
        body = [g for g in range(len(self.gl)) if self.line_of(g).region == "body"]
        loose = []
        g = 0
        while g < len(self.gl):
            if self.owner[g] is None and self.line_of(g).region == "body":
                h = g
                while h < len(self.gl) and self.owner[h] is None and self.line_of(h).region == "body":
                    h += 1
                loose.append(f"p{self.line_of(g).page}: {short(self.text_of(list(range(g, h))), 60)}")
                g = h
            else:
                g += 1
        why = "complete" if self.sync.complete else (self.sync.why or "none")
        return Map(self.els, self.pages, why, len(body), sum(self.owner[g] is not None for g in body), len(self.gl) - len(body), loose)


def make(doc, pdf, lay, folder, root):
    lines, shapes = pdftext.read_all(pdf, lay)
    sync = synctex.read(pdf, folder)
    m = Mapper(doc, lines, shapes, sync, lay, root)
    m.run()
    out = m.result()
    out.lines = m.lines
    out.cuts = m.breaks()
    out.lead = m.ahead()
    out.tops = m.tops
    out.formulas = m.formulas
    return out


def pages_of(e):
    ps = sorted({b.page for b in e.boxes})
    if not ps:
        return ""
    return str(ps[0]) if len(ps) == 1 else f"{ps[0]}-{ps[-1]}"


def summary(m):
    kinds = Counter(e.kind for e in m.elements)
    rows = ["| Kind | Elements | Mapped (high) | Mapped (medium) | Partial | Missing | Empty | Text differs |", "|---|---|---|---|---|---|---|---|"]
    for k in sorted(kinds):
        es = [e for e in m.elements if e.kind == k]
        c = Counter((e.status, e.confidence) for e in es)
        mapped_hi = c[("mapped", "high")]
        mapped_md = sum(v for (s, f), v in c.items() if s == "mapped" and f != "high")
        part = sum(v for (s, f), v in c.items() if s == "partial")
        miss = sum(v for (s, f), v in c.items() if s == "missing")
        empty = sum(v for (s, f), v in c.items() if s == "empty")
        rows.append(f"| {k} | {len(es)} | {mapped_hi} | {mapped_md} | {part} | {miss} | {empty} | {sum(e.same == 'no' for e in es)} |")
    return "\n".join(rows)


def report(m, title):
    out = [f"# Element map: {title}", ""]
    share = 100 * m.claimed / m.glyphs if m.glyphs else 0
    out.append(f"{len(m.elements)} elements on {m.pages} pages. SyncTeX: {m.synctex}. Body text attributed to an element: {m.claimed} of {m.glyphs} glyphs ({share:.1f}%); page furniture (running heads, page numbers, margins): {m.furniture} glyphs.")
    out += ["", summary(m), "", "## Elements", "", "Status says how certain the position is: **mapped** = the element's place in the PDF is known; **partial** = only part of it, or only its outer box, was located; **missing** = not located; **empty** = nothing to locate. Confidence: **high** = found in the PDF text and confirmed by SyncTeX (or by a SyncTeX box for non-text elements); **medium** = one source only; **low** = inferred from neighbouring text. Text matches: whether the text in the PDF is the text of the document model (numbers included); a difference is a conversion problem, not a position problem.", ""]
    out.append("| # | Element | Kind | Page | Reading order | Confidence | Status | Text matches | Note | Source |")
    out.append("|---|---|---|---|---|---|---|---|---|---|")
    ranks = {e.id: i + 1 for i, e in enumerate(sorted([e for e in m.elements if e.order >= 0], key=lambda e: (e.order, e.id)))}
    for e in m.elements:
        name = e.name.replace("|", "\\|")
        note = e.note.replace("|", "\\|")
        out.append(f"| {e.id} | {name} | {e.kind} | {pages_of(e)} | {ranks.get(e.id, '')} | {e.confidence} | {e.status} | {e.same} | {note} | {e.src} |")
    if m.loose:
        out += ["", "## PDF text not attributed to any element", ""]
        out += [f"- {x}" for x in m.loose[:40]]
        if len(m.loose) > 40:
            out.append(f"- … {len(m.loose) - 40} more")
    return "\n".join(out) + "\n"
