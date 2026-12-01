import io
import zipfile
from types import SimpleNamespace

from helpers import make
from tejtex import backend
from tejtex.backend.check import check
from tejtex.geometry import Geometry, make as geo
from tejtex.ir.nodes import Cell, Meta, Paragraph, Row, Table, TextRun
from tejtex.layout import Layout, Page

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def lay(cols=1, **kw):
    x = Layout(measured=True, width=612, height=792, left=54, right=54, top=72, bottom=90, left_even=54, right_even=54,
               text_width=504, text_height=630, head_top=40, foot_skip=30)
    x.pages = [Page(n, 612, 792, str(n), cols, 246 if cols == 2 else 504, 12 if cols == 2 else 10) for n in (1, 2, 3)]
    for k, v in kw.items():
        setattr(x, k, v)
    return x


def box(page, x0, x1):
    return SimpleNamespace(page=page, x0=x0, y0=80, x1=x1, y1=90)


def el(kind, *boxes, parent=-1):
    return SimpleNamespace(kind=kind, parent=parent, boxes=list(boxes))


def test_unmeasured_layout_gives_no_geometry():
    assert geo(Layout()) is None


def test_one_column_page_from_the_layout():
    g = geo(lay())
    assert (g.width, g.height, g.top, g.bottom, g.left, g.right) == (612, 792, 72, 90, 54, 54)
    assert g.header == 40 and g.footer == 792 - 72 - 630 - 30 - 3
    assert (g.columns, g.column, g.gap, g.lead, g.mirror) == (1, 504, 0.0, 0, False)


def test_two_columns_and_the_wide_title_block():
    m = SimpleNamespace(elements=[el("title", box(1, 200, 412)), el("author", box(1, 100, 250), box(1, 360, 500)),
                                  el("abstract", box(1, 54, 300)), el("paragraph", box(1, 54, 300)),
                                  el("paragraph", box(1, 60, 400), parent=2)])
    g = geo(lay(2), m)
    assert (g.columns, g.column, g.gap) == (2, 246, 12)
    assert g.lead == 1
    m.elements[1].boxes = [box(1, 180, 432)]
    assert geo(lay(2), m).lead == 2


def test_two_columns_without_a_map_keep_the_title_in_the_columns():
    assert geo(lay(2)).lead == 0


def test_mostly_one_column_pages_stay_one_column():
    x = lay(1)
    x.pages[0].columns = 2
    assert geo(x).columns == 1


def test_two_sided_layout_mirrors_the_margins():
    assert geo(lay(twoside=True, left_even=90, right_even=54)).mirror
    assert not geo(lay(twoside=True)).mirror


def part(data, name):
    from lxml import etree

    return etree.fromstring(zipfile.ZipFile(io.BytesIO(data)).read(name))


def p(s):
    return Paragraph("BodyText", [TextRun(s)])


def test_docx_gets_page_margins_and_columns():
    g = Geometry(612, 792, 72, 90, 54, 54, 40, 70, columns=2, column=246, gap=12, lead=2)
    meta = Meta(title=[TextRun("T")], authors=[[TextRun("A")]], abstract=[p("abs")])
    t = Table([Row([Cell([p("a")]), Cell([p("b")])])], ["l", "l"])
    data = backend.render(make([p("one"), t], meta=meta), g)
    assert check(data) == []
    body = part(data, "word/document.xml").find(W + "body")
    sects = body.findall(f".//{W}sectPr")
    assert len(sects) == 2
    first, final = sects
    assert first.getparent().tag == W + "pPr"
    assert first.find(W + "cols").get(W + "num") == "1"
    assert final.find(W + "cols").get(W + "num") == "2" and final.find(W + "cols").get(W + "space") == "240"
    assert final.find(W + "type").get(W + "val") == "continuous"
    for s in sects:
        sz, mar = s.find(W + "pgSz"), s.find(W + "pgMar")
        assert (sz.get(W + "w"), sz.get(W + "h")) == ("12240", "15840")
        assert [mar.get(W + k) for k in ("top", "bottom", "left", "right", "header", "footer")] == ["1440", "1800", "1080", "1080", "800", "1400"]
    texts = ["".join(x.itertext()) for x in body.findall(W + "p")]
    assert texts.index("A") == [i for i, x in enumerate(body.findall(W + "p")) if x.find(f"{W}pPr/{W}sectPr") is not None][0]
    grid = [int(c.get(W + "w")) for c in body.find(W + "tbl").findall(f"{W}tblGrid/{W}gridCol")]
    assert sum(grid) == 246 * 20


def test_mirrored_margins_are_a_document_setting():
    g = Geometry(612, 792, 72, 90, 54, 54, 40, 70, mirror=True)
    data = backend.render(make([p("one")]), g)
    assert check(data) == []
    assert part(data, "word/settings.xml").find(W + "mirrorMargins") is not None


def test_without_geometry_the_template_page_stays():
    data = backend.render(make([p("one")]))
    s = part(data, "word/document.xml").find(f"{W}body/{W}sectPr")
    assert s.find(W + "pgSz").get(W + "w") == "12240" and s.find(W + "pgMar").get(W + "left") == "1800"
    assert s.find(W + "cols").get(W + "num") is None


def test_build_uses_the_pdf_page_for_the_docx(tmp_path, real_latexmk, real_pandoc):
    from tejtex.cli import main
    from tejtex.errors import Exit

    src = tmp_path / "main.tex"
    src.write_text(
        "\\documentclass[a4paper,twocolumn]{article}\n\\usepackage[margin=2cm,columnsep=8mm]{geometry}\n"
        "\\title{Two Columns}\n\\author{Ann Author}\n\\date{}\n\\begin{document}\n\\maketitle\n"
        "\\begin{abstract}\nA short abstract.\n\\end{abstract}\n\\section{Intro}\n" + "Body text in two columns. " * 80
        + "\n\\end{document}\n",
        encoding="utf-8",
    )
    assert main(["build", str(src), "-q"]) == Exit.OK
    body = part(src.with_suffix(".docx").read_bytes(), "word/document.xml").find(W + "body")
    sects = body.findall(f".//{W}sectPr")
    assert len(sects) == 2
    sz, mar = sects[-1].find(W + "pgSz"), sects[-1].find(W + "pgMar")
    assert abs(int(sz.get(W + "w")) - 11906) <= 2 and abs(int(sz.get(W + "h")) - 16838) <= 2
    assert abs(int(mar.get(W + "left")) - 1134) <= 2 and abs(int(mar.get(W + "right")) - 1134) <= 2
    assert sects[0].find(W + "cols").get(W + "num") == "1"
    cols = sects[-1].find(W + "cols")
    assert cols.get(W + "num") == "2" and abs(int(cols.get(W + "space")) - 454) <= 2
    first = [i for i, x in enumerate(body.findall(W + "p")) if x.find(f"{W}pPr/{W}sectPr") is not None][0]
    assert ["".join(x.itertext()) for x in body.findall(W + "p")][first] == "Ann Author"
