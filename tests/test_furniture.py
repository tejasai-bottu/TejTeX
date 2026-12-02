import io
import zipfile
from types import SimpleNamespace

from lxml import etree

from helpers import W, make, notes, part, refs
from tejtex import backend, furniture
from tejtex.backend.check import check
from tejtex.geometry import Geometry
from tejtex.ir.nodes import Cell, Footnote, Hyperlink, Meta, Paragraph, Row, Table, TextRun
from tejtex.layout import Layout, Page


def lay(n, twoside=False, labels=None):
    x = Layout(measured=True, width=612, height=792, left=72, right=72, top=72, text_width=468, text_height=648, twoside=twoside,
               left_even=90 if twoside else 0)
    x.pages = [Page(i + 1, label=(labels or [str(i + 1) for i in range(n)])[i]) for i in range(n)]
    return x


def ln(page, region, y, *spans):
    return SimpleNamespace(page=page, region=region, y=y, glyphs=[], spans=[SimpleNamespace(text=t, font=f, size=10.0, x0=a, x1=b) for t, f, a, b in spans])


def test_head_line_split_at_wide_gaps_between_glyphs():
    gs = [SimpleNamespace(text=c, font="NimbusRomNo9L-Regu", size=7.0, x0=49 + 5 * i, x1=53 + 5 * i) for i, c in enumerate("VOL. 14")]
    gs.insert(4, None)
    gs = [g for g in gs if g]
    gs.append(SimpleNamespace(text="1", font="NimbusRomNo9L-Regu", size=7.0, x0=530, x1=534))
    line = SimpleNamespace(page=1, region="head", y=31, glyphs=gs, spans=[])
    f = furniture.make(lay(1), SimpleNamespace(pages=1, lines=[line]))
    assert [(x.align, x.before, x.page) for x in f.head["odd"][0]] == [("left", "VOL. 14", False), ("right", "", True)]


def test_centred_page_numbers_in_the_footer():
    m = SimpleNamespace(pages=3, lines=[ln(i, "foot", 760, (str(i), "CMR10", 303, 309)) for i in (1, 2, 3)])
    f = furniture.make(lay(3), m)
    assert [(x.align, x.page, x.font, x.size) for x in f.foot["odd"][0]] == [("center", True, "Cambria", 10.0)]
    assert (f.first, f.even, f.head["odd"]) == (False, False, [])
    assert f.footer == round(792 - 760 - 0.2222 * 10, 1)


def test_two_sided_running_heads_with_a_plain_first_page():
    m = SimpleNamespace(pages=4, lines=[
        ln(2, "head", 60, ("Conference 2018", "LinBiolinumT", 90, 170), ("Trovato et al.", "LinBiolinumT", 490, 558)),
        ln(3, "head", 60, ("The Title", "LinBiolinumT", 72, 120), ("Conference 2018", "LinBiolinumT", 460, 540)),
        ln(4, "head", 60, ("Conference 2018", "LinBiolinumT", 90, 170), ("Trovato et al.", "LinBiolinumT", 490, 558)),
    ])
    f = furniture.make(lay(4, twoside=True), m)
    assert f.first and f.even and f.head["first"] == []
    assert [(x.align, x.before) for x in f.head["odd"][0]] == [("left", "The Title"), ("right", "Conference 2018")]
    assert [(x.align, x.before) for x in f.head["even"][0]] == [("left", "Conference 2018"), ("right", "Trovato et al.")]
    assert f.header == round(60 - 0.9336 * 10, 1)


def test_page_number_in_a_running_head_and_roman_labels():
    m = SimpleNamespace(pages=2, lines=[ln(i, "head", 40, ("JOURNAL, VOL. 14", "NimbusRomNo9L-Regu", 72, 200),
                                           ({1: "i", 2: "ii"}[i], "NimbusRomNo9L-Regu", 532, 540)) for i in (1, 2)])
    f = furniture.make(lay(2, labels=["i", "ii"]), m)
    assert [(x.align, x.before, x.page) for x in f.head["odd"][0]] == [("left", "JOURNAL, VOL. 14", False), ("right", "", True)]
    assert f.fmt == "lowerRoman" and not f.first


def test_nothing_without_furniture():
    assert furniture.make(lay(2), SimpleNamespace(pages=2, lines=[])) is None
    assert furniture.make(Layout(), SimpleNamespace(pages=1, lines=[ln(1, "foot", 760, ("1", "CMR10", 303, 309))])) is None


def test_docx_headers_footers_and_page_fields():
    m = SimpleNamespace(pages=4, lines=[
        ln(2, "head", 60, ("Even head", "CMR10", 90, 170), ("2", "CMR10", 530, 540)),
        ln(3, "head", 60, ("Odd head", "CMR10", 72, 120), ("3", "CMR10", 532, 540)),
        ln(4, "head", 60, ("Even head", "CMR10", 90, 170), ("4", "CMR10", 530, 540)),
    ] + [ln(i, "foot", 760, (str(i), "CMR10", 303, 309)) for i in (1,)])
    f = furniture.make(lay(4, twoside=True), m)
    geo = Geometry(612, 792, 72, 72, 72, 72, f.header, f.footer, furniture=f)
    data = backend.render(make([Paragraph("BodyText", [TextRun("x")])]), geo)
    assert check(data) == []
    z = zipfile.ZipFile(io.BytesIO(data))
    sect = part(data).find(f"{W}body/{W}sectPr")
    kinds = sorted((e.tag.split("}")[1], e.get(W + "type")) for e in sect if e.tag in (W + "headerReference", W + "footerReference"))
    assert kinds == [("footerReference", "default"), ("footerReference", "even"), ("footerReference", "first"),
                     ("headerReference", "default"), ("headerReference", "even"), ("headerReference", "first")]
    assert sect.find(W + "titlePg") is not None
    assert part(data, "word/settings.xml").find(W + "evenAndOddHeaders") is not None
    heads = [etree.fromstring(z.read(n)) for n in z.namelist() if n.startswith("word/header")]
    texts = sorted("".join(t.text or "" for t in h.iter(W + "t")) for h in heads)
    assert texts == ["", "Even head1", "Odd head1"]
    odd = next(h for h in heads if "Odd" in "".join(t.text or "" for t in h.iter(W + "t")))
    assert odd.find(f".//{W}fldSimple").get(W + "instr").strip() == "PAGE"
    vals = [t.get(W + "val") for t in odd.iter(W + "tab") if t.get(W + "val")]
    assert [v for v in vals if v != "clear"] == ["right"] and "clear" in vals
    assert len([t for t in odd.iter(W + "tab") if t.get(W + "val") is None]) == 1


def test_native_footnotes_numbered_in_tables_title_and_links():
    note = lambda n, t: Footnote(n, [Paragraph("FootnoteText", [TextRun(t)])])
    link = Footnote("3", [Paragraph("FootnoteText", [TextRun("See "), Hyperlink([TextRun("site")], "https://example.org", "rId90")])])
    cell = Cell([Paragraph("Compact", [TextRun("v"), note("4", "In a cell.")])])
    blocks = [Paragraph("BodyText", [TextRun("One"), note("1", "First."), TextRun(" two"), note("2", "Second."), TextRun("."), link]),
              Table([Row([cell])], ["left"])]
    d = make(blocks, Meta(title=[TextRun("T"), note("*", "Title note.")]))
    d.ctx.rels.rels.append(SimpleNamespace(kind="hyperlink", target="https://example.org", id="rId90"))
    data = backend.render(d)
    assert check(data) == []
    assert notes(data) == [("1", "*", "Title note."), ("2", "auto", "First."), ("3", "auto", "Second."), ("4", "auto", "See site"),
                           ("5", "auto", "In a cell.")]
    assert [(i, m) for i, m, t in refs(data)] == [("1", "*"), ("2", "auto"), ("3", "auto"), ("4", "auto"), ("5", "auto")]
    rels = zipfile.ZipFile(io.BytesIO(data)).read("word/_rels/footnotes.xml.rels").decode()
    assert "https://example.org" in rels


def test_unmarked_title_note():
    note = Footnote("", [Paragraph("FootnoteText", [TextRun("Author is with X.")])])
    data = backend.render(make([Paragraph("BodyText", [TextRun("x")])], Meta(title=[TextRun("T"), note])))
    assert check(data) == []
    ref = part(data).find(f".//{W}footnoteReference")
    assert ref.get(W + "customMarkFollows") == "1" and ref.getparent().find(W + "t").text == "\u200b"
    fn = [f for f in part(data, "word/footnotes.xml") if f.get(W + "id") == "1"][0]
    assert fn.find(f".//{W}footnoteRef") is None
    assert "".join(t.text for t in fn.iter(W + "t")) == "Author is with X."
