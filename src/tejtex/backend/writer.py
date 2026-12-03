from docx.opc.constants import CONTENT_TYPE as CT
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.opc.packuri import PackURI
from docx.opc.part import XmlPart
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn
from docx.shared import Pt, Twips
from docx.text.paragraph import Paragraph as Para
from lxml import etree

from ..errors import Exit, TejtexError
from ..ir.nodes import (
    Anchor, BibEntry, Bibliography, Break, Cell, Citation, CodeBlock, Container, CrossReference, Document,
    Figure, Footnote, Heading, Hyperlink, Image, List, ListItem, Math, Meta, Paragraph, Placeholder, Quote,
    Row, Rule, Seq, Table, TextRun, Theorem, block_lines, flat, text, walk,
)
from .check import check
from .fonts import width
from .media import Media
from .numbering import build, left, link
from .package import clean, new, save
from .page import last, setup, split
from .styles import ensure, fit
from .tables import ends_with_table, finish, grid


NOTES = (
    '<w:footnotes xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
    '<w:footnote w:type="separator" w:id="-1"><w:p><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr>'
    '<w:r><w:separator/></w:r></w:p></w:footnote>'
    '<w:footnote w:type="continuationSeparator" w:id="0"><w:p><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr>'
    '<w:r><w:continuationSeparator/></w:r></w:p></w:footnote></w:footnotes>'
)


M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
LATER = {qn("w:" + k) for k in ("w", "kern", "position", "sz", "szCs", "highlight", "u", "effect", "bdr", "shd", "fitText", "vertAlign", "rtl", "cs",
                                 "em", "lang", "eastAsianLayout", "specVanish", "oMath")}


def name(items):
    k = next((i for i, x in enumerate(items) if isinstance(x, Break)), len(items))
    return text(items[:k]).strip()


def mel(tag, val=None):
    e = etree.Element(M + tag)
    if val is not None:
        e.set(M + "val", val)
    return e


def mrun(text):
    r = mel("r")
    t = mel("t")
    t.text = text
    r.append(t)
    return r


def simple(code, text):
    f = OxmlElement("w:fldSimple")
    f.set(qn("w:instr"), f" {code} ")
    r = OxmlElement("w:r")
    t = OxmlElement("w:t")
    t.text = text
    r.append(t)
    f.append(r)
    return f


def stop(kind):
    b = OxmlElement("w:br")
    if kind in ("page", "column"):
        b.set(qn("w:type"), kind)
    return b


def condense(r, val):
    pr = r.find(qn("w:rPr"))
    if pr is None:
        pr = OxmlElement("w:rPr")
        r.insert(0, pr)
    sp = OxmlElement("w:spacing")
    sp.set(qn("w:val"), str(val))
    after = next((c for c in pr if c.tag in LATER), None)
    if after is None:
        pr.append(sp)
    else:
        after.addprevious(sp)


def on(pr, tag, old):
    x = pr.find(qn(tag))
    return old if x is None else x.get(qn("w:val")) not in ("0", "false")


def gap(st, k):
    while st is not None:
        v = getattr(st.paragraph_format, k)
        if v is not None:
            return v.pt
        st = st.base_style
    return 0.0


def lead(st):
    while st is not None:
        v = st.paragraph_format.line_spacing
        if v is not None and not isinstance(v, float):
            return v.pt
        st = st.base_style
    return 0.0


def framed(p, x, y, w, space, h=0):
    pr = p.find(qn("w:pPr"))
    if pr is None:
        pr = OxmlElement("w:pPr")
        p.insert(0, pr)
    f = OxmlElement("w:framePr")
    for k, v in (("w", w), ("h", h), ("hRule", "atLeast"), ("hSpace", 0), ("vSpace", space), ("wrap", "around"), ("hAnchor", "page"),
                 ("vAnchor", "page"), ("x", x), ("y", y)):
        f.set(qn("w:" + k), v if isinstance(v, str) else str(round(v * 20)))
    k = 0
    for i, c in enumerate(pr):
        if c.tag in (qn("w:pStyle"), qn("w:keepNext"), qn("w:keepLines"), qn("w:pageBreakBefore")):
            k = i + 1
    pr.insert(k, f)


def floated(t, x, y, below):
    pr = t.find(qn("w:tblPr"))
    f = OxmlElement("w:tblpPr")
    for k, v in (("leftFromText", 0), ("rightFromText", 0), ("topFromText", 0), ("bottomFromText", below), ("vertAnchor", "page"),
                 ("horzAnchor", "page"), ("tblpX", x), ("tblpY", y)):
        f.set(qn("w:" + k), v if isinstance(v, str) else str(round(v * 20)))
    o = OxmlElement("w:tblOverlap")
    o.set(qn("w:val"), "never")
    k = 1 if pr.find(qn("w:tblStyle")) is not None else 0
    pr.insert(k, f)
    pr.insert(k + 1, o)


def numbered(b):
    return bool(b.number and b.caption and isinstance(b.caption[0], Paragraph))


class Writer:
    def __init__(self, doc, geo=None, ts=None):
        self.doc = doc
        self.geo = geo
        self.ts = ts
        self.fresh = False
        m = doc.meta
        self.d = new(text(m.title), "; ".join(name(a) for a in m.authors))
        if geo:
            setup(self.d, geo)
        self.col = Pt(geo.column) if geo and geo.columns == 2 else None
        lab = ts.front.get("label") if ts else None
        if lab and not lab[1]:
            doc.ctx.styles.use("AbstractTitle")
        self.fns = []
        if any(isinstance(n, Math) and n.display and n.omml for n in walk(doc)):
            doc.ctx.styles.use("Equation")
        if any(isinstance(n, Footnote) for n in walk(doc)):
            doc.ctx.styles.use("FootnoteReference")
            doc.ctx.styles.use("FootnoteText")
        self.detail = bool(ts and "AuthorDetail" in ts.looks and doc.meta.authors)
        if self.detail:
            doc.ctx.styles.use("AuthorDetail")
        self.st = ensure(self.d, doc.ctx.styles)
        if ts:
            fit(self.st, ts)
        self.ids = build(self.d, doc.ctx.numbering)
        link(self.st, doc.ctx.numbering, self.ids)
        self.linked = doc.ctx.numbering.heading is not None
        self.media = Media(self.d, doc.ctx.rels.rels, self.col)
        for r in doc.ctx.rels.rels:
            if r.kind == "hyperlink":
                self.d.part.rels.add_relationship(RT.HYPERLINK, r.target, r.id, True)
        self.cuts = dict(ts.cuts) if ts else {}
        self.floats = dict(ts.floats) if ts else {}
        self.moved = {id(a["node"]) for v in self.floats.values() for a in v}
        self.placing = False
        self.flat = ts.flat if ts else set()
        self.heads = ts.heads if ts else {}
        self.box = self.d
        self.pending = []
        self.tail = None
        self.indent = None
        self.bid = 0
        self.inlink = False

    def para(self, s="", style=None):
        p = self.box.add_paragraph(style=self.st[style] if style else None)
        f = p.paragraph_format
        todo, self.pending = self.pending, []
        for kind, a, b in todo:
            if kind == "num":
                pr = p._p.get_or_add_pPr().get_or_add_numPr()
                pr.get_or_add_ilvl().val = b
                pr.get_or_add_numId().val = a
            elif kind == "term":
                f.left_indent = Twips(left(b))
                f.first_line_indent = Twips(-720)
                n = len(p.runs)
                self.inlines(p, a)
                for r in p.runs[n:]:
                    r.font.bold = True
                p.add_run(" ")
            elif kind == "thm":
                if a.number:
                    p.add_run(a.name + " ").bold = True
                    k = self.start(p, a.bookmark)
                    self.number(p, a.seq, a.number, True)
                else:
                    k = self.start(p, a.bookmark)
                    p.add_run(a.name).bold = True
                self.end(p, k)
                if a.title:
                    p.add_run(" (")
                    self.inlines(p, a.title)
                    p.add_run(")")
                p.add_run(".").bold = True
                p.add_run(" ")
            elif kind == "lead":
                p.add_run(a)
            elif kind == "label":
                r = p.add_run(a)
                r.font.bold, r.font.italic = b.bold, b.italic
            elif kind == "mark":
                self.end(p, self.start(p, a))
            elif kind == "fnmark" and a.number:
                r = p.add_run()
                r.style = self.st["FootnoteReference"]
                if a.number.isdigit():
                    r._r.append(OxmlElement("w:footnoteRef"))
                else:
                    r.text = a.number
                p.add_run("\t" if self.st["FootnoteText"].paragraph_format.tab_stops else " ")
        if self.indent and not any(k in ("num", "term") for k, _, _ in todo):
            f.left_indent = Twips(self.indent)
        if s:
            p.add_run(clean(s))
        return p

    def flush(self, style=None):
        if any(k != "mark" for k, _, _ in self.pending):
            self.para("", style)

    def start(self, p, name):
        if not name:
            return None
        self.bid += 1
        e = OxmlElement("w:bookmarkStart")
        e.set(qn("w:id"), str(self.bid))
        e.set(qn("w:name"), name)
        p._p.append(e)
        return self.bid

    def end(self, p, k):
        if k is not None:
            e = OxmlElement("w:bookmarkEnd")
            e.set(qn("w:id"), str(k))
            p._p.append(e)

    def fld(self, p, tag, bold, kind=None, text=None):
        e = OxmlElement(tag)
        if kind:
            e.set(qn("w:fldCharType"), kind)
        if text:
            e.set(qn("xml:space"), "preserve")
            e.text = text
        r = p.add_run()
        r.bold = bold
        r._r.append(e)

    def field(self, p, code, text, bold=None):
        self.fld(p, "w:fldChar", bold, "begin")
        self.fld(p, "w:instrText", bold, text=f" {code} ")
        self.fld(p, "w:fldChar", bold, "separate")
        p.add_run(clean(text)).bold = bold
        self.fld(p, "w:fldChar", bold, "end")

    def number(self, p, seq, text, bold=None):
        if seq is None:
            p.add_run(clean(text)).bold = bold
            return
        n = text
        if seq.within and "." in text:
            pre, _, n = text.rpartition(".")
            self.field(p, f"STYLEREF {seq.within} \\w", pre, bold)
            p.add_run(".").bold = bold
        reset = f" \\s {seq.within}" if seq.within else ""
        self.field(p, f"SEQ {seq.name} \\* ARABIC{reset}", n, bold)

    def link(self, p, items, attr, val, style=None):
        if self.inlink:
            self.inlines(p, items)
            return
        n = len(p._p)
        self.inlink = True
        self.inlines(p, items)
        self.inlink = False
        h = OxmlElement("w:hyperlink")
        h.set(qn(attr), val)
        if attr == "r:id":
            h.set(qn("w:history"), "1")
        for e in list(p._p)[n:]:
            h.append(e)
        p._p.append(h)
        if style:
            for r in h.iter(qn("w:r")):
                rp = r.get_or_add_rPr()
                if rp.style is None:
                    rp.style = style

    def block(self, b):
        if type(b) not in BLOCKS:
            raise TejtexError(f"the backend has no handler for {type(b).__name__}", Exit.INTERNAL)
        if id(b) in self.moved and not self.placing:
            return
        group = self.floats.pop(id(b), None)
        if group:
            body = self.d.element.body
            first = self.place(group)
            old = set(body)
            self.block(b)
            self.lift(next((k for k in body if k not in old and k.tag == qn("w:p")), None), first)
            return
        f = BLOCKS[type(b)]
        if type(b) not in (Paragraph, Heading):
            self.fresh = False
        if self.tail is not None and isinstance(b, Heading) and b.style in self.st:
            a = gap(self.tail.style, "space_after")
            self.tail.paragraph_format.space_after = Pt(max(a - gap(self.st[b.style], "space_before"), 0))
        self.tail = None
        if f:
            f(self, b)
            return
        for s in block_lines(b):
            self.para(s)

    def lift(self, p, first):
        pb = p.find(f"{qn('w:pPr')}/{qn('w:pageBreakBefore')}") if p is not None else None
        if pb is not None and first is not None and first.tag == qn("w:p"):
            pb.getparent().remove(pb)
            pr = first.find(qn("w:pPr"))
            pr.insert(1 if pr.find(qn("w:pStyle")) is not None else 0, pb)

    def place(self, group):
        body = self.d.element.body
        low = {}
        first = None
        self.placing = True
        for at in sorted(group, key=lambda a: (a["col"], a["y"])):
            b = at["node"]
            old = set(body)
            col, wide = self.col, self.media.wide
            if at["col"] == 0:
                self.col, self.media.wide = None, Pt(at["w"])
            self.block(b)
            self.col, self.media.wide = col, wide
            new = [k for k in body if k not in old]
            if not new:
                continue
            first = first if first is not None else new[0]
            keys = (1, 2) if at["col"] == 0 and self.col else (at["col"],)
            space = min(max(at["gap"], 4), 24)
            y = max([at["top"]] + [low.get(k, 0) for k in keys])
            pad = max(at["y"] - y, 0)
            tbls = [k for k in new if k.tag == qn("w:tbl")]
            if tbls:
                t = tbls[0]
                caps = [k for k in new[:new.index(t)] if k.tag == qn("w:p")]
                for k in new[new.index(t) + 1:]:
                    if k.tag == qn("w:p") and not len(k.findall(qn("w:r"))):
                        body.remove(k)
                if caps:
                    Para(caps[0], self.d._body).paragraph_format.space_before = Pt(pad)
                h = sum(self.tall(k, at["w"]) for k in caps)
                for k in caps:
                    framed(k, at["x"], y, at["w"], 0)
                ty = max(at["body"] - 2, y + h)
                floated(t, at["x"], ty, space)
                bottom = ty + self.high(t)
            else:
                ps = [k for k in new if k.tag == qn("w:p")]
                if ps:
                    Para(ps[0], self.d._body).paragraph_format.space_before = Pt(pad)
                h = sum(self.tall(k, at["w"]) for k in ps)
                for k in ps:
                    framed(k, at["x"], y, at["w"], space, max(at["y"] + at["h"] - y, 0))
                bottom = max(y + h, at["y"] + at["h"])
            for k in keys + ((0,) if at["col"] == 0 else ()):
                low[k] = bottom + space
        self.placing = False
        return first

    def tall(self, p, w):
        q = Para(p, self.d._body)
        font, size, bold, italic = base = self.look(q)
        size = size or 10
        line = max(lead(q.style), 1.17 * size)
        pics = [int(e.get("cy")) / 12700 for e in p.iter(qn("wp:extent"))]
        n, wd = 0, 0.0
        for r in list(p.iter(qn("w:r"))) + [None]:
            if r is None or r.find(qn("w:br")) is not None:
                n += max(1, -(-wd // max(w, 1)))
                wd = 0.0
                if r is None:
                    break
            if r.find(qn("w:drawing")) is not None:
                continue
            t = "".join(x.text or "" for x in r.iter(qn("w:t")))
            if t:
                f = self.face(r, base)
                v = width(t, *f)
                wd += v if v is not None else 0.5 * (f[1] or size) * len(t)
        fmt = q.paragraph_format
        extra = (fmt.space_before.pt if fmt.space_before is not None else gap(q.style, "space_before")) + gap(q.style, "space_after")
        return (sum(pics) + line if pics else n * line) + extra

    def high(self, t):
        h = 0.0
        for tr in t.findall(qn("w:tr")):
            row = 0.0
            for tc in tr.findall(qn("w:tc")):
                w = tc.find(f"{qn('w:tcPr')}/{qn('w:tcW')}")
                cw = int(w.get(qn("w:w"))) / 20 - 10.8 if w is not None else 100
                row = max(row, sum(self.tall(p, cw) for p in tc.findall(qn("w:p"))))
            h += row + 3
        return h

    def paragraph(self, b):
        parts, cur = [], []
        for x in b.inlines:
            if isinstance(x, Math) and x.display and x.omml:
                parts += [cur, x]
                cur = []
            else:
                cur.append(x)
        parts.append(cur)
        first = True
        prev = end = None
        for part in parts:
            if isinstance(part, Math):
                if first:
                    self.flush()
                group = self.floats.pop(id(part), None)
                fl = self.place(group) if group else None
                p = end = self.equation(part)
                self.lift(p._p if fl is not None else None, fl)
                if first:
                    self.before(p, b)
                if id(part) in self.flat:
                    self.flatten(p, fl)
                prev = part
            elif part and (len(parts) == 1 or any(not isinstance(x, TextRun) or x.text.strip() for x in part)):
                p = self.para("", b.style)
                if first:
                    self.before(p, b)
                    if self.ts and self.fresh and b.style == "BodyText":
                        p.paragraph_format.first_line_indent = Pt(0)
                else:
                    p.paragraph_format.first_line_indent = Pt(0)
                    if (1, "page", None) in self.cuts.get(id(prev), []):
                        p.paragraph_format.page_break_before = True
                self.inlines(p, part)
                t = p._p.find(f".//{qn('w:t')}")
                if not first and t is not None and t.text:
                    t.text = t.text.lstrip()
                end = None
            elif len(parts) == 1:
                p = self.para("", b.style)
                self.before(p, b)
            first = False
        self.fresh = False
        self.tail = end

    def flatten(self, p, fl):
        b = gap(p.style, "space_before") if p.paragraph_format.space_before is None else p.paragraph_format.space_before.pt
        p.paragraph_format.space_before = Pt(0)
        q = p._p.getprevious()
        if fl is not None or p.paragraph_format.page_break_before or q is None or q.tag != qn("w:p") \
                or q.find(f"{qn('w:pPr')}/{qn('w:framePr')}") is not None:
            return
        r = Para(q, self.d._body)
        a = gap(r.style, "space_after") if r.paragraph_format.space_after is None else r.paragraph_format.space_after.pt
        r.paragraph_format.space_after = Pt(max(a, b) if r.style.style_id == "Equation" else a + b)

    def equation(self, x):
        p = self.para("", "Equation")
        if (0, "page", None) in self.cuts.get(id(x), []):
            p.paragraph_format.page_break_before = True
        m = parse_xml(x.omml)
        if x.numbers:
            om = m.find(M + "oMath")
            if len(om) == 1 and om[0].tag == M + "m" and any(len(t) > 4 and t[4] > 0 for t in x.numbers):
                arr = mel("eqArr")
                for row in om[0].findall(M + "mr"):
                    e = mel("e")
                    for i, cell in enumerate(row.findall(M + "e")):
                        if i == 1:
                            e.append(mrun("&"))
                        e.extend(list(cell))
                    arr.append(e)
                om.replace(om[0], arr)
            arr = om.find(M + "eqArr") if len(om) == 1 else None
            if arr is None:
                arr, e = mel("eqArr"), mel("e")
                for c in list(om):
                    e.append(c)
                arr.append(e)
                om.append(arr)
            pr = arr.find(M + "eqArrPr")
            if pr is None:
                pr = mel("eqArrPr")
                arr.insert(0, pr)
            if pr.find(M + "maxDist") is None:
                pr.insert(1 if pr.find(M + "baseJc") is not None else 0, mel("maxDist", "1"))
            es = arr.findall(M + "e")
            for i, t in enumerate(x.numbers):
                row = t[4] if len(t) > 4 else i
                self.tag(es[min(row, len(es) - 1)], *t[:4])
        p._p.append(m)
        return p

    def tag(self, e, num, bm, label, seq):
        e.append(mrun("#"))
        d, de = mel("d"), mel("e")
        d.append(de)
        e.append(d)
        if bm:
            self.bid += 1
            k = OxmlElement("w:bookmarkStart")
            k.set(qn("w:id"), str(self.bid))
            k.set(qn("w:name"), bm)
            de.append(k)
        if seq is None:
            de.append(mrun(num))
        else:
            n = num
            if seq.within and "." in num:
                pre, _, n = num.rpartition(".")
                de.append(simple(f"STYLEREF {seq.within} \\w", pre))
                de.append(mrun("."))
            reset = f" \\s {seq.within}" if seq.within else ""
            de.append(simple(f"SEQ {seq.name} \\* ARABIC{reset}", n))
        if bm:
            k = OxmlElement("w:bookmarkEnd")
            k.set(qn("w:id"), str(self.bid))
            de.append(k)

    def items(self, b):
        self.flush("Compact")
        old = self.indent
        for it in b.items:
            if b.kind == "description":
                self.pending.append(("term", it.term, b.level))
            else:
                self.pending.append(("num", self.ids[it.num or b.num], b.level))
            self.indent = left(b.level)
            for x in it.blocks:
                self.block(x)
            self.flush("Compact")
        self.indent = old

    def caption(self, b, above=False):
        for i, x in enumerate(b.caption):
            if i == 0 and numbered(b):
                p = self.para("", x.style)
                p.add_run(f"{b.name} ")
                k = self.start(p, b.bookmark)
                self.number(p, b.seq, b.number)
                self.end(p, k)
                p.add_run(": ")
                self.inlines(p, x.inlines)
                if above:
                    p.paragraph_format.keep_with_next = True
            else:
                self.block(x)

    def table(self, b):
        self.caption(b, True)
        self.flush("Compact")
        if b.bookmark and not numbered(b):
            self.pending.append(("mark", b.bookmark, None))
        if not any(r.cells for r in b.rows):
            return
        if ends_with_table(self.box):
            self.para()
        t, cells = grid(self.box, b, self.col.twips if self.col and self.box is self.d else None)
        t.style = self.st[b.style]
        old = self.box, self.indent
        self.indent = None
        for r, c, rs, cs, cell in cells:
            box = t.cell(r, c)
            first = box.paragraphs[0]._p
            self.box = box
            for x in cell.blocks:
                self.block(x)
            finish(box, first, cell.align or (b.aligns[c] if c < len(b.aligns) else None), rs)
        self.box, self.indent = old

    def figure(self, b):
        if b.bookmark and not numbered(b):
            self.pending.append(("mark", b.bookmark, None))
        for x in b.blocks:
            self.block(x)
        self.caption(b)

    def theorem(self, b):
        self.pending.append(("thm", b, None))
        for x in b.blocks:
            self.block(x)
        self.flush()

    def container(self, b):
        if b.bookmark:
            self.pending.append(("mark", b.bookmark, None))
        for x in b.blocks:
            self.block(x)

    def quote(self, b):
        for x in b.blocks:
            self.block(x)

    def code(self, b):
        self.para(b.text, b.style)

    def bibliography(self, b):
        for e in b.entries:
            p = self.para("", "Bibliography")
            if e.number:
                p.add_run("[")
            k = self.start(p, e.bookmark)
            if e.number:
                self.number(p, e.seq, e.number)
            self.end(p, k)
            if e.number:
                p.add_run("] ")
            self.inlines(p, e.inlines)

    def heading(self, b):
        p = self.para("", b.style)
        self.before(p, b)
        if id(b) in self.heads:
            p.paragraph_format.space_before = Pt(self.heads[id(b)])
        if not b.number and self.linked and b.level <= 3:
            p._p.get_or_add_pPr().get_or_add_numPr().get_or_add_numId().val = 0
        k = self.start(p, b.bookmark)
        self.inlines(p, b.inlines)
        self.end(p, k)
        self.fresh = True

    def inlines(self, p, items):
        for x in items:
            if type(x) not in INLINES:
                raise TejtexError(f"the backend has no handler for {type(x).__name__}", Exit.INTERNAL)
            f = INLINES[type(x)]
            if f:
                f(self, p, x)
            else:
                s = clean(text([x]))
                if s:
                    p.add_run(s)

    def notice(self, b):
        self.para(b.text, "Placeholder")

    def before(self, p, b):
        for at, kind, room in self.cuts.get(id(b), []):
            if kind == "page":
                p.paragraph_format.page_break_before = True
            else:
                r = OxmlElement("w:r")
                r.append(stop(kind))
                p._p.insert(1 if p._p.pPr is not None else 0, r)

    def textrun(self, p, x):
        k = 0
        for at, kind, room in self.cuts.get(id(x), []):
            if kind == "hyphen":
                self.piece(p, x, x.text[k:at] + "-")
            else:
                self.piece(p, x, x.text[k:at].rstrip())
            self.fit(p, room)
            p.add_run()._r.append(stop(kind))
            k = at
        self.piece(p, x, x.text[k:])

    def fit(self, p, room):
        line = []
        for r in reversed(list(p._p.iter(qn("w:r"), M + "oMath"))):
            if r.tag == M + "oMath":
                return
            if r.find(qn("w:br")) is not None:
                break
            line.append(r)
        base = self.look(p)
        need = n = 0
        for r in line:
            s = "".join(t.text or "" for t in r.iter(qn("w:t")))
            font, size, bold, italic = self.face(r, base)
            if r.find(qn("w:footnoteReference")) is not None and not s:
                s = "1"
            w = width(s, font, size, bold, italic)
            if w is None:
                return
            need += w
            n += len(s)
        over = need - room + 0.5
        val = -int(20 * over / max(n, 1) + 1)
        if over > 0 and -val <= base[1]:
            for r in line:
                condense(r, val)

    def look(self, p):
        st, got = p.style, []
        while st is not None:
            if st.style_id in self.ts.looks:
                got.append(self.ts.looks[st.style_id])
            st = st.base_style
        got.append(self.ts.looks["Normal"])
        pick = lambda k: next((getattr(x, k) for x in got if getattr(x, k) is not None), None)
        return pick("font"), pick("size"), bool(pick("bold")), bool(pick("italic"))

    def face(self, r, base):
        font, size, bold, italic = base
        pr = r.find(qn("w:rPr"))
        if pr is None:
            return base
        st = pr.find(qn("w:rStyle"))
        st = st.get(qn("w:val")) if st is not None else ""
        f = pr.find(qn("w:rFonts"))
        z = pr.find(qn("w:sz"))
        if st == "VerbatimChar":
            font = "Consolas"
        if f is not None and f.get(qn("w:ascii")):
            font = f.get(qn("w:ascii"))
        if z is not None:
            size = int(z.get(qn("w:val"))) / 2
        if pr.find(qn("w:vertAlign")) is not None or st == "FootnoteReference":
            size *= 0.65
        return font, size, on(pr, "w:b", bold), on(pr, "w:i", italic)

    def piece(self, p, x, s):
        if not s:
            return
        r = p.add_run(clean(s))
        f = r.font
        if x.bold:
            f.bold = True
        if x.italic:
            f.italic = True
        if x.underline:
            f.underline = True
        if x.strike:
            f.strike = True
        if x.sup:
            f.superscript = True
        if x.sub:
            f.subscript = True
        if x.smallcaps:
            f.small_caps = True
        if x.code:
            r.style = self.st["VerbatimChar"]

    def image(self, p, x):
        inline = self.media.inline(x)
        if inline is None:
            r = p.add_run(clean(f"[image: {x.path}]"))
            r.style = self.st.get("PlaceholderChar")
        else:
            p.add_run()._r.add_drawing(inline)

    def math(self, p, x):
        for at, kind, room in [] if x.display else self.cuts.get(id(x), []):
            self.fit(p, room)
            p.add_run()._r.append(stop(kind))
        if x.omml:
            m = parse_xml(x.omml)
            p._p.append(m.find(M + "oMath") if x.display else m)
        else:
            p.add_run(clean(x.tex.strip()))
        for t in x.numbers:
            num, bm, _, sq = t[:4]
            p.add_run(" (")
            k = self.start(p, bm)
            self.number(p, sq, num)
            self.end(p, k)
            p.add_run(")")

    def xref(self, p, x):
        if x.bookmark and x.field:
            if x.before:
                p.add_run(clean(x.before))
            switch = "\\w \\h" if x.field == "paragraph" else "\\h"
            self.field(p, f"REF {x.bookmark} {switch} \\* CHARFORMAT", x.number)
            if x.after:
                p.add_run(clean(x.after))
        elif x.bookmark:
            self.link(p, [TextRun(x.text)], "w:anchor", x.bookmark)
        else:
            p.add_run(clean(x.text))

    def cite(self, p, x):
        if not x.numbers or not any(x.bookmarks):
            bm = next((b for b in x.bookmarks if b), None)
            if bm:
                self.link(p, [TextRun(x.text)], "w:anchor", bm)
            else:
                p.add_run(clean(x.text))
            return
        p.add_run("[")
        for i, (num, bm) in enumerate(zip(x.numbers, x.bookmarks)):
            if i:
                p.add_run(", ")
            if bm:
                self.field(p, f"REF {bm} \\h \\* CHARFORMAT", num)
            else:
                p.add_run(clean(num))
        p.add_run((", " + clean(x.suffix) if x.suffix else "") + "]")

    def hyperlink(self, p, x):
        if x.bookmark:
            self.link(p, x.inlines, "w:anchor", x.bookmark)
        elif x.rel:
            self.link(p, x.inlines, "r:id", x.rel, "Hyperlink")
        else:
            self.inlines(p, x.inlines)

    def anchor(self, p, x):
        self.end(p, self.start(p, x.bookmark))

    def brk(self, p, x):
        p.add_run().add_break()

    def placeholder(self, p, x):
        r = p.add_run(clean(x.text))
        r.style = self.st["PlaceholderChar"]

    def line(self, style, items):
        p = self.para("", style)
        k = next((i for i, x in enumerate(items) if isinstance(x, Break)), len(items)) if style == "Author" and self.detail else len(items)
        self.inlines(p, items[:k])
        n = len(p.runs)
        self.inlines(p, items[k:])
        for r in p.runs[n:]:
            if r._r.rPr is None or r._r.rPr.rStyle is None:
                r.style = self.st["AuthorDetail"]
        return p

    def space(self, p, x):
        if x is not None:
            p.get_or_add_pPr().get_or_add_spacing().before = Pt(x)

    def meta(self):
        m = self.doc.meta
        f = self.ts.front if self.ts else {}
        k = 0
        if m.title:
            p = self.line("Title", m.title)
            self.space(p._p, f.get("title"))
            if f.get("wide"):
                self.fit(p, f["wide"])
            k = self.cut(k, text(m.title))
        if f.get("rows"):
            self.people(f)
            k = self.cut(k, *[text(a) for a in m.authors])
        else:
            for i, a in enumerate(m.authors):
                self.space(self.line("Author", a)._p, f.get("authors", {}).get(i))
                k = self.cut(k, text(a))
        if m.date:
            self.space(self.line("Date", m.date)._p, f.get("date"))
            k = self.cut(k, text(m.date))
        lab = f.get("label")
        if lab and lab[1]:
            self.pending.append(("label", lab[0], self.ts.looks["AbstractTitle"]))
        elif lab:
            p = self.para(lab[0], "AbstractTitle")
            self.space(p._p, lab[2])
            first = id(m.abstract[0]) if m.abstract else None
            if any(kind == "page" for at, kind, room in self.cuts.get(first, [])):
                p.paragraph_format.page_break_before = True
                self.cuts[first] = [c for c in self.cuts[first] if c[0] >= 0]
        seen = set(self.d.element.body)
        for b in m.abstract:
            self.block(b)
        ps = [x for x in self.d.element.body if x.tag == qn("w:p") and x not in seen]
        if ps:
            self.space(ps[0], f.get("abstract"))
        if m.abstract:
            self.cut(k, "abstract")

    def people(self, f):
        rows = f["rows"]
        xs = sorted({x for row in rows for lo, hi, _ in row for x in (lo, hi)})
        t = self.d.add_table(len(rows), len(xs) - 1)
        tbl = t._tbl
        pr = tbl.tblPr
        look = pr.find(qn("w:tblLook"))
        w = pr.find(qn("w:tblW"))
        w.set(qn("w:w"), str(int(Pt(xs[-1] - xs[0]).twips)))
        w.set(qn("w:type"), "dxa")
        ind = OxmlElement("w:tblInd")
        ind.set(qn("w:w"), str(int(Pt(xs[0] - self.d.sections[-1].left_margin.pt).twips)))
        ind.set(qn("w:type"), "dxa")
        lay = OxmlElement("w:tblLayout")
        lay.set(qn("w:type"), "fixed")
        mar = OxmlElement("w:tblCellMar")
        for side in ("left", "right"):
            el = OxmlElement("w:" + side)
            el.set(qn("w:w"), "0")
            el.set(qn("w:type"), "dxa")
            mar.append(el)
        for el in (ind, lay, mar):
            look.addprevious(el)
        for i, col in enumerate(t.columns):
            col.width = Pt(xs[i + 1] - xs[i])
        old = self.box
        for r, row in enumerate(rows):
            for lo, hi, ids in row:
                a, z = xs.index(lo), xs.index(hi)
                box = t.cell(r, a).merge(t.cell(r, z - 1)) if z - a > 1 else t.cell(r, a)
                first = box.paragraphs[0]._p
                self.box = box
                for i in ids:
                    self.space(self.line("Author", self.doc.meta.authors[i])._p, f["authors"].get(i))
                finish(box, first, None, 1)
        for tr in tbl.tr_lst:
            c = 0
            for tc in tr.tc_lst:
                tc.width = Pt(xs[c + tc.grid_span] - xs[c])
                c += tc.grid_span
        self.box = old

    def cut(self, k, *items):
        n = k + sum(1 for s in items if s.strip())
        if self.geo and self.geo.columns == 2 and k < self.geo.lead <= n:
            self.flush()
            split(self.d)
        return n

    def footnote(self, p, x):
        self.fns.append(x)
        r = p.add_run()
        r.style = self.st["FootnoteReference"]
        ref = OxmlElement("w:footnoteReference")
        if not x.number.isdigit():
            ref.set(qn("w:customMarkFollows"), "1")
        ref.set(qn("w:id"), str(len(self.fns)))
        r._r.append(ref)
        if not x.number.isdigit():
            t = OxmlElement("w:t")
            t.text = x.number or "\u200b"
            r._r.append(t)

    def notes(self):
        if not self.fns:
            return
        root = parse_xml(NOTES)
        body = self.d.element.body
        for k, x in enumerate(self.fns, 1):
            old = set(body)
            self.pending.append(("fnmark", x, None))
            for b in x.blocks:
                self.block(b)
            self.flush("FootnoteText")
            fn = OxmlElement("w:footnote")
            fn.set(qn("w:id"), str(k))
            for el in [e for e in body if e not in old and e.tag != qn("w:sectPr")]:
                fn.append(el)
            root.append(fn)
        part = XmlPart(PackURI("/word/footnotes.xml"), CT.WML_FOOTNOTES, root, self.d.part.package)
        rels = self.d.part.rels
        for el in root.iter():
            for key in (qn("r:id"), qn("r:embed")):
                rid = el.get(key)
                if rid and rid in rels and rid not in part.rels:
                    rel = rels[rid]
                    part.rels.add_relationship(rel.reltype, rel.target_ref if rel.is_external else rel.target_part, rid, rel.is_external)
        self.d.part.relate_to(part, RT.FOOTNOTES)

    def first(self, f, on):
        seen = set(self.d.element.body)
        f()
        ps = [p for p in self.d.element.body if p.tag == qn("w:p") and p not in seen]
        if ps:
            ps[0].get_or_add_pPr().pageBreakBefore_val = on or None

    def run(self):
        lead = set(self.ts.lead) if self.ts else set()
        blocks = list(flat(self.doc.blocks)) if lead else self.doc.blocks
        rest = [b for b in blocks if id(b) not in lead]
        if lead:
            self.first(lambda: [self.block(b) for b in blocks if id(b) in lead], False)
            self.first(self.meta, True)
        else:
            self.meta()
        x = self.ts.front.get("next") if self.ts else None
        old = set(self.d.element.body)
        for i, b in enumerate(rest):
            if lead and i == 0:
                self.first(lambda: self.block(b), False)
            else:
                self.block(b)
            if x is not None:
                ps = [p for p in self.d.element.body if p.tag == qn("w:p") and p not in old]
                if ps:
                    if ps[0].style == x[0]:
                        self.space(ps[0], x[1])
                    x = None
        self.notes()
        if self.pending:
            self.para()
        if self.geo:
            last(self.d, self.geo)
        return save(self.d)


BLOCKS = {
    Paragraph: Writer.paragraph, Heading: Writer.heading, List: Writer.items, Table: Writer.table, Figure: Writer.figure,
    Theorem: Writer.theorem, Bibliography: Writer.bibliography, Quote: Writer.quote, Container: Writer.container,
    CodeBlock: Writer.code, Rule: None, Placeholder: Writer.notice,
}
INLINES = {
    TextRun: Writer.textrun, Break: Writer.brk, Placeholder: Writer.placeholder, Math: Writer.math, Citation: Writer.cite,
    CrossReference: Writer.xref, Hyperlink: Writer.hyperlink, Image: Writer.image, Footnote: Writer.footnote, Anchor: Writer.anchor,
}
PARTS = {Document, Meta, ListItem, Row, Cell, BibEntry, Seq}


def render(doc, geo=None, ts=None):
    data = Writer(doc, geo, ts).run()
    bad = check(data)
    if bad:
        raise TejtexError("the generated DOCX package is invalid: " + bad[0], Exit.INTERNAL)
    return data
