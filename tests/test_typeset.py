import io
import zipfile
from types import SimpleNamespace

from lxml import etree

from helpers import make as doc
from tejtex import backend, typeset
from tejtex.backend.check import check
from tejtex.ir.nodes import Footnote, Heading, Meta, Paragraph, TextRun
from tejtex.layout import Layout
from tejtex.typeset import Look, Typeset, clear, family, make

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def lay(**kw):
    x = Layout(measured=True, width=612, height=792, left=100, right=100, top=72, text_width=412, text_height=600,
               font="cmr10", family="cmr", size=10.95, leading=13.6, par_indent=17, par_skip=0)
    for k, v in kw.items():
        setattr(x, k, v)
    return x


def box(page, x0, y0, x1, y1):
    return SimpleNamespace(page=page, x0=x0, y0=y0, x1=x1, y1=y1)


def el(i, style, font, size, b, kind="paragraph", parent=-1, text="some words here"):
    return SimpleNamespace(id=i, kind=kind, style=style, font=font, size=size, status="mapped", boxes=[b], found=text, parent=parent,
                           first=b.y0 + 0.8 * size, last=b.y1 - 0.2 * size, own=None, first_font=font, first_size=size)


def test_fonts_map_to_installed_word_fonts():
    assert family("CMR10") == typeset.CM and family("LMRoman10-Regular") == typeset.CM and family("SFRM1200") == typeset.CM
    assert family("NimbusRomNo9L-Regu") == family("TeXGyreTermes-Regular") == "Times New Roman"
    assert family("LinLibertineT") == typeset.LIBERTINE
    assert family("CMTT10") == family("Inconsolatazi4-Regular") == "Consolas"
    assert family("TeXGyrePagella-Regular") == "Palatino Linotype"
    assert family("Unknown-Font") is None
    assert typeset.BOLD.search("CMBX12") and typeset.BOLD.search("NimbusRomNo9L-Medi") and not typeset.BOLD.search("CMR10")
    assert typeset.ITALIC.search("CMTI10") and typeset.ITALIC.search("LinLibertineTI") and not typeset.ITALIC.search("LMRoman10-Regular")


def test_without_a_measured_layout_nothing_changes():
    assert make(Layout()) is None


def test_body_from_the_layout_without_a_map():
    t = make(lay())
    n, b = t.looks["Normal"], t.looks["BodyText"]
    assert (n.font, n.size, n.leading, n.before, n.after) == (typeset.CM, 11.0, 13.6, 0, 0)
    assert (b.align, b.indent, b.after) == ("both", 17, 0)
    assert make(lay(font="ptmr7t", family="ptm", size=9.963)).looks["Normal"].font == "Times New Roman"


def test_styles_measured_from_the_element_map():
    m = SimpleNamespace(elements=[
        el(0, "Title", "CMR17", 17.2, box(1, 200, 100, 412, 117), "title"),
        el(1, "Heading1", "CMBX12", 14.3, box(1, 100, 200, 180, 214), "heading"),
        el(2, "BodyText", "CMR10", 10.9, box(1, 100, 230, 512, 300)),
        el(3, "Heading1", "CMBX12", 14.3, box(1, 100, 330, 200, 344), "heading"),
        el(4, "BodyText", "CMR10", 10.9, box(1, 100, 360, 512, 400)),
        el(5, "Caption", "CMR10", 10.0, box(1, 150, 420, 462, 430), "caption"),
    ])
    t = make(lay(), m)
    h = t.looks["Heading1"]
    assert (h.font, h.size, h.bold, h.italic, h.align) == (typeset.CM, 14.5, True, False, "left")
    assert h.before == round(30 - (13.6 - 10.95), 1) and h.after == round(16 - (13.6 - 10.95), 1)
    assert t.looks["Title"].align == "center" and t.looks["Title"].size == 17.0
    m.elements[0].boxes = [box(1, 102, 100, 510, 117)]
    assert make(lay(), m).looks["Title"].align == "center"
    assert t.looks["Caption"].align == "center" and t.looks["Caption"].size == 10.0


def test_numbered_headings_justified_abstract_and_title_block():
    m = SimpleNamespace(elements=[
        el(0, "Author", "CMR12", 12.0, box(1, 250, 100, 362, 112), "author"),
        el(1, "Author", "CMR12", 12.0, box(1, 380, 100, 480, 112), "author"),
        el(2, "", "CMBX12", 12.0, box(1, 100, 200, 512, 260), "abstract"),
        el(3, "Abstract", "CMR9", 9.0, box(1, 100, 220, 512, 260), parent=2),
        el(4, "Heading1", "CMBX12", 14.3, box(1, 118, 300, 200, 314), "heading"),
        el(5, "BodyText", "CMR10", 10.9, box(1, 100, 330, 512, 400)),
        el(6, "Heading1", "CMBX12", 14.3, box(1, 118, 430, 230, 444), "heading"),
        el(7, "BodyText", "CMR10", 10.9, box(1, 100, 460, 512, 500)),
    ])
    t = make(lay(), m)
    assert t.looks["Heading1"].align == "left"
    a = t.looks["Abstract"]
    assert (a.align, a.left, a.right, a.size, a.leading) == ("both", 0, 0, 9.0, round(13.6 * 9 / 10.95, 2))
    au = t.looks["Author"]
    assert (au.align, au.before, au.after) == ("center", None, None)
    assert t.looks["Heading1"].before == round(30 - (13.6 - 10.95), 1)
    assert t.looks["Heading1"].leading == round(13.6 * 14.3 / 10.95, 2)
    m.elements[3].boxes = [box(1, 130, 220, 482, 260)]
    a = make(lay(), m).looks["Abstract"]
    assert (a.left, a.right) == (30, 30)


def test_columns_frame_the_measures():
    geo = SimpleNamespace(columns=2, column=200, gap=12)
    m = SimpleNamespace(elements=[
        el(0, "Abstract", "LinLibertineT", 9.0, box(1, 100, 300, 301, 340)),
        el(1, "Heading1", "LinLibertineTB", 10.9, box(1, 312, 400, 380, 411), "heading"),
        el(2, "Caption", "LinLibertineT", 9.0, box(1, 160, 500, 452, 510), "caption"),
    ])
    t = make(lay(), m, geo)
    a = t.looks["Abstract"]
    assert (a.left, a.right, a.align) == (0, 0, "both")
    assert t.looks["Heading1"].align == "left" and t.looks["Caption"].align == "center"


def test_caption_spacing_only_inside_its_float():
    m = SimpleNamespace(elements=[
        el(0, "BodyText", "CMR10", 10.9, box(1, 100, 100, 512, 150)),
        el(1, "", "", 0, box(1, 150, 180, 462, 330), "figure"),
        el(2, "", "", 0, box(1, 150, 180, 462, 300), "image", parent=1),
        el(3, "Caption", "CMR10", 10.0, box(1, 150, 312, 462, 322), "caption", parent=1),
        el(4, "", "", 0, box(1, 150, 420, 462, 520), "table"),
        el(5, "Caption", "CMR10", 10.0, box(1, 150, 420, 462, 430), "caption", parent=4),
        el(6, "", "CMR10", 10.0, box(1, 160, 436, 200, 446), "cell", parent=4),
    ])
    c = make(lay(), m).looks["Caption"]
    assert c.before == round(12 - (13.6 - 10.95), 1) and c.after == round(6 - (13.6 - 10.95), 1)


def part(data, name):
    return etree.fromstring(zipfile.ZipFile(io.BytesIO(data)).read(name))


def style(root, sid):
    (s,) = [x for x in root.findall(W + "style") if x.get(W + "styleId") == sid]
    return s


def test_docx_styles_follow_the_typeset():
    t = Typeset({
        "Normal": Look(font="Cambria", size=11.0, before=0, after=0, leading=13.6),
        "BodyText": Look(align="both", indent=17, before=0, after=0),
        "Heading1": Look(font="Cambria", size=14.5, bold=True, italic=False, align="left", before=20, after=8),
        "Title": Look(font="Cambria", size=17, align="center"),
    })
    blocks = [Heading(1, [TextRun("Intro")], "Heading1", "1"), Paragraph("BodyText", [TextRun("first")]),
              Paragraph("BodyText", [TextRun("second")])]
    data = backend.render(doc(blocks, meta=Meta(title=[TextRun("T")])), None, t)
    assert check(data) == []
    st = part(data, "word/styles.xml")
    n = style(st, "Normal")
    f = n.find(f"{W}rPr/{W}rFonts")
    assert f.get(W + "ascii") == "Cambria" and f.get(W + "asciiTheme") is None
    assert n.find(f"{W}rPr/{W}sz").get(W + "val") == "22"
    sp = n.find(f"{W}pPr/{W}spacing")
    assert sp.get(W + "line") == "272" and sp.get(W + "lineRule") == "atLeast"
    h = style(st, "Heading1")
    assert h.find(f"{W}rPr/{W}color") is None and h.find(f"{W}rPr/{W}sz").get(W + "val") == "29"
    assert h.find(f"{W}pPr/{W}spacing").get(W + "before") == "400"
    assert style(st, "Title").find(f"{W}pPr/{W}pBdr") is None
    assert style(st, "BodyText").find(f"{W}pPr/{W}jc").get(W + "val") == "both"
    ps = part(data, "word/document.xml").findall(f".//{W}p")
    first, second = [p for p in ps if "".join(p.itertext()) in ("first", "second")]
    assert first.find(f"{W}pPr/{W}ind").get(W + "firstLine") == "0"
    assert second.find(f"{W}pPr/{W}ind") is None


def test_without_typeset_the_template_styles_stay():
    data = backend.render(doc([Heading(1, [TextRun("Intro")], "Heading1", "1"), Paragraph("BodyText", [TextRun("first")])]))
    st = part(data, "word/styles.xml")
    assert style(st, "Heading1").find(f"{W}rPr/{W}color") is not None
    assert part(data, "word/document.xml").find(f".//{W}ind") is None


def test_build_sets_body_font_size_and_leading(tmp_path, real_latexmk, real_pandoc):
    from tejtex.cli import main
    from tejtex.errors import Exit

    src = tmp_path / "main.tex"
    src.write_text(
        "\\documentclass{article}\n\\usepackage{mathptmx}\n\\begin{document}\n\\section{Intro}\n"
        + "Body text in Times at ten points. " * 30 + "\n\nA second paragraph that is indented.\n\\end{document}\n",
        encoding="utf-8",
    )
    assert main(["build", str(src), "-q"]) == Exit.OK
    data = src.with_suffix(".docx").read_bytes()
    st = part(data, "word/styles.xml")
    n = style(st, "Normal")
    assert n.find(f"{W}rPr/{W}rFonts").get(W + "ascii") == "Times New Roman"
    assert n.find(f"{W}rPr/{W}sz").get(W + "val") == "20"
    assert abs(int(n.find(f"{W}pPr/{W}spacing").get(W + "line")) - 239) <= 1
    h = style(st, "Heading1")
    assert h.find(f"{W}rPr/{W}b") is not None and h.find(f"{W}rPr/{W}rFonts").get(W + "ascii") == "Times New Roman"
    b = style(st, "BodyText")
    assert abs(int(b.find(f"{W}pPr/{W}ind").get(W + "firstLine")) - 299) <= 1


def front_map(runin=False):
    c = el(3, "", "CMBX10", 10.0, box(1, 100, 200, 512, 260), "abstract", text="Abstract")
    c.own = box(1, 280, 200, 332, 210)
    p = el(4, "Abstract", "CMR9", 9.0, box(1, 130, 220, 482, 260), parent=3)
    if runin:
        p.first = c.first
    return SimpleNamespace(elements=[
        el(0, "Title", "CMR17", 17.2, box(1, 200, 100, 412, 117), "title"),
        el(1, "Author", "CMR12", 12.0, box(1, 150, 140, 250, 166), "author"),
        el(2, "Author", "CMR12", 12.0, box(1, 362, 140, 462, 166), "author"),
        c, p,
        el(5, "Heading1", "CMBX12", 14.3, box(1, 100, 290, 200, 304), "heading"),
    ])


def test_title_block_from_the_pdf_baselines():
    t = make(lay(), front_map())
    f = t.front
    assert f["title"] == round(113.76 - (13.6 * 17.2 / 10.95 - 0.2222 * 17) - 72, 1)
    assert f["wide"] == 212
    assert f["rows"] == [[(94.0, 306.0, [0]), (306.0, 518.0, [1])]]
    assert f["authors"][0] == f["authors"][1] > 0
    text, runin, gap = f["label"]
    assert (text, runin) == ("Abstract", False) and gap > 0 and f["abstract"] > 0 and f["next"][0] == "Heading1" and f["next"][1] > 0
    lab = t.looks["AbstractTitle"]
    assert (lab.bold, lab.align, lab.size) == (True, "center", 10.0)
    assert all((t.looks[s].before, t.looks[s].after) == (0, 0) for s in typeset.FRONT)
    assert make(lay(), front_map(True)).front["label"][:2] == ("Abstract", True)


def test_one_line_title_too_wide_for_word_is_condensed(monkeypatch):
    from tejtex.backend import writer
    monkeypatch.setattr(writer, "width", lambda s, *a: 8.0 * len(s))
    t = make(lay(), front_map())
    meta = Meta(title=[TextRun("A title of thirty characters.")], authors=[[TextRun("A")], [TextRun("B")]])
    sp = lambda data: part(data, "word/document.xml").find(f".//{W}r/{W}rPr/{W}spacing")
    assert sp(backend.render(doc([], meta=meta), None, t)).get(W + "val") == "-15"
    t.front["wide"] = 250
    assert sp(backend.render(doc([], meta=meta), None, t)) is None
    m = front_map()
    m.elements[0].last += 20
    assert "wide" not in make(lay(), m).front


def test_title_block_needs_every_title_element_on_page_one():
    m = front_map()
    m.elements[1].boxes = [box(2, 150, 140, 250, 166)]
    assert make(lay(), m).front == {"label": ("Abstract", False, None)}
    m = front_map()
    m.elements[4].boxes = [box(3, 130, 220, 482, 260)]
    f = make(lay(), m).front
    assert "rows" in f and f["label"] == ("Abstract", False, None) and "abstract" not in f
    m.elements = m.elements[1:]
    assert make(lay(), m).front == {"label": ("Abstract", False, None)}


def test_docx_title_block_with_authors_side_by_side():
    from tejtex.geometry import Geometry

    t = make(lay(), front_map())
    geo = Geometry(612, 792, 72, 72, 100, 100, 30, 30, columns=2, column=200, gap=12, lead=3)
    meta = Meta(title=[TextRun("T")], authors=[[TextRun("A")], [TextRun("B")]],
                abstract=[Paragraph("Abstract", [TextRun("short")])])
    data = backend.render(doc([Heading(1, [TextRun("Intro")], "Heading1", "1"), Paragraph("BodyText", [TextRun("x")])], meta=meta), geo, t)
    assert check(data) == []
    body = part(data, "word/document.xml").find(f"{W}body")
    kids = [k for k in body if k.tag != W + "sectPr"]
    assert [k.tag for k in kids[:3]] == [W + "p", W + "tbl", W + "p"]
    title, tbl, brk = kids[:3]
    assert title.find(f"{W}pPr/{W}spacing").get(W + "before") == str(round(t.front["title"] * 20))
    cells = tbl.findall(f"{W}tr/{W}tc")
    assert ["".join(c.itertext()) for c in cells] == ["A", "B"]
    assert all(c.find(f"{W}p/{W}pPr/{W}pStyle").get(W + "val") == "Author" for c in cells)
    assert tbl.find(f"{W}tblPr/{W}tblInd").get(W + "w") == str(round((94 - 100) * 20))
    assert [c.tag for c in tbl.find(f"{W}tblPr")][-4:] == [W + "tblInd", W + "tblLayout", W + "tblCellMar", W + "tblLook"]
    assert len(tbl.findall(f"{W}tblPr/{W}tblW")) == 1
    assert brk.find(f"{W}pPr/{W}sectPr") is not None and brk.find(f"{W}pPr/{W}spacing").get(W + "lineRule") == "exact"
    label = kids[3]
    assert "".join(label.itertext()) == "Abstract" and label.find(f"{W}pPr/{W}pStyle").get(W + "val") == "AbstractTitle"
    head = kids[5]
    assert "".join(head.itertext()).endswith("Intro") and head.find(f"{W}pPr/{W}spacing").get(W + "before") == str(round(t.front["next"][1] * 20))


def test_first_body_space_only_on_the_measured_paragraph():
    t = make(lay(), front_map())
    meta = Meta(title=[TextRun("T")], authors=[[TextRun("A")], [TextRun("B")]], abstract=[Paragraph("Abstract", [TextRun("short")])])
    data = backend.render(doc([Paragraph("BodyText", [TextRun("running head")]), Heading(1, [TextRun("Intro")], "Heading1", "1")], meta=meta), None, t)
    ps = part(data, "word/document.xml").findall(f".//{W}p")
    (p,) = [p for p in ps if "running head" in "".join(p.itertext())]
    assert p.find(f"{W}pPr/{W}spacing") is None


def test_run_in_abstract_label():
    t = make(lay(), front_map(True))
    meta = Meta(title=[TextRun("T")], authors=[[TextRun("A")], [TextRun("B")]], abstract=[Paragraph("Abstract", [TextRun("short")])])
    data = backend.render(doc([Paragraph("BodyText", [TextRun("x")])], meta=meta), None, t)
    ps = part(data, "word/document.xml").findall(f".//{W}p")
    (ab,) = [p for p in ps if "short" in "".join(p.itertext())]
    r = ab.find(f"{W}r")
    assert "".join(r.itertext()) == "Abstract" and r.find(f"{W}rPr/{W}b") is not None


def test_author_blocks_form_rows_and_affiliations_get_their_own_size():
    def au(i, b):
        e = el(i, "Author", "CMR10", 10.0, b, "author")
        e.first_font, e.first_size = "CMR12", 12.0
        return e

    m = SimpleNamespace(elements=[el(0, "Title", "CMR17", 17.2, box(1, 200, 100, 412, 117), "title"),
                                  au(1, box(1, 100, 140, 200, 215)), au(2, box(1, 300, 140, 400, 180)), au(3, box(1, 100, 225, 200, 260))])
    t = make(lay(), m)
    assert [[ids for lo, hi, ids in row] for row in t.front["rows"]] == [[[0], [1]], [[2]]]
    assert (t.looks["Author"].size, t.looks["AuthorDetail"].size) == (12.0, 10.0)


def test_abstract_first_line_indent():
    m = SimpleNamespace(elements=[el(0, "Abstract", "CMR9", 9.0, box(1, 100, 200, 512, 240))])
    m.elements[0].own = box(1, 115, 200, 512, 209)
    lk = make(lay(), m).looks["Abstract"]
    assert (lk.indent, lk.left, lk.right) == (15, 0, 0)


def test_footnote_mark_and_text_starts():
    m = SimpleNamespace(elements=[
        el(0, "FootnoteText", "CMR6", 6.0, box(1, 110, 700, 300, 709), "footnote", text="1"),
        el(1, "FootnoteText", "CMR8", 8.0, box(1, 114.4, 701, 300, 709), parent=0),
        el(2, "FootnoteText", "CMR6", 6.0, box(1, 100, 711, 512, 729), "footnote", text="2"),
        el(3, "FootnoteText", "CMR8", 8.0, box(1, 100, 712, 512, 729), parent=2),
    ])
    for i, x in ((0, 110), (1, 114.4), (2, 110), (3, 114.4)):
        m.elements[i].own = box(1, x, m.elements[i].boxes[0].y0, x + 4, m.elements[i].boxes[0].y0 + 8)
    lk = make(lay(), m).looks["FootnoteText"]
    assert (lk.indent, lk.tab) == (10, 14.4)
    m.elements[0].found = m.elements[2].found = ""
    lk = make(lay(), m).looks["FootnoteText"]
    assert (lk.indent, lk.tab) == (14.4, None)


def test_footnote_text_after_a_tab_when_the_style_has_one():
    note = Footnote("1", [Paragraph("FootnoteText", [TextRun("A note.")])])
    blocks = [Paragraph("BodyText", [TextRun("Text"), note])]
    t = Typeset({"Normal": Look(font="Cambria", size=10.0), "FootnoteText": Look(size=8.0, indent=10, tab=14.4)})
    data = backend.render(doc(blocks), None, t)
    assert check(data) == []
    st = style(part(data, "word/styles.xml"), "FootnoteText")
    assert st.find(f"{W}pPr/{W}tabs/{W}tab").get(W + "pos") == "288"
    assert st.find(f"{W}pPr/{W}ind").get(W + "firstLine") == "200"
    fn = [f for f in part(data, "word/footnotes.xml") if f.get(W + "id") == "1"][0]
    runs = fn.findall(f".//{W}r")
    assert runs[0].find(W + "footnoteRef") is not None and runs[1].find(W + "tab") is not None
    plain = backend.render(doc(blocks))
    fn = [f for f in part(plain, "word/footnotes.xml") if f.get(W + "id") == "1"][0]
    assert fn.findall(f".//{W}r")[1].find(f"{W}t").text == " "


def test_indented_block_with_flush_lines_is_justified():
    b = box(1, 130, 300, 482, 340)
    e = SimpleNamespace(boxes=[b], size=10.0)
    ln = lambda y, x0, x1: SimpleNamespace(page=1, y=y, x0=x0, x1=x1)
    full = [ln(308, 145, 482), ln(320, 130, 482), ln(332, 130, 482), ln(344, 130, 300)]
    assert typeset.align([e], lay(), None, False, full) == "both"
    ragged = [ln(308, 150, 462), ln(320, 130, 482), ln(332, 160, 452), ln(344, 230, 382)]
    assert typeset.align([e], lay(), None, False, ragged) == "center"


def test_heading_space_counts_a_centred_equation_above_it():
    m = SimpleNamespace(elements=[
        el(0, "BodyText", "CMR10", 10.9, box(1, 100, 200, 512, 230)),
        el(1, "", "CMR10", 10.9, box(1, 250, 240, 360, 260), "equation", 0),
        el(2, "Heading1", "CMBX12", 14.3, box(1, 100, 280, 200, 294), "heading"),
        el(3, "BodyText", "CMR10", 10.9, box(1, 100, 310, 512, 400)),
    ])
    h = make(lay(), m).looks["Heading1"]
    assert h.before == round(20 - (13.6 - 10.95), 1)
    m.elements[1].boxes = [box(1, 400, 240, 470, 260)]
    assert make(lay(columns=2, column_width=200, column_sep=12), m).looks["Heading1"].before == round(50 - (13.6 - 10.95), 1)


def test_equation_space_is_the_visible_gap_to_the_lines_around():
    B = SimpleNamespace
    lay = B(left=72, text_width=400)
    e = B(boxes=[B(page=1, x0=200, x1=300, y0=300, y1=320)])
    pdf = [B(page=1, region="body", column=0, y=y, size=10, glyphs=[B(y0=y - 9, y1=y + 2)]) for y in (250, 290, 340, 380)]
    pdf.append(B(page=1, region="footer", column=0, y=330, size=10, glyphs=[B(y0=321, y1=332)]))
    pdf.append(B(page=2, region="body", column=0, y=295, size=10, glyphs=[B(y0=286, y1=297)]))
    assert clear(e, pdf, -1, lay) == 8
    assert clear(e, pdf, 1, lay) == 11
    pdf[1].column = 2
    assert clear(e, pdf, -1, lay) == 48
