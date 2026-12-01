import json

import pytest

from tejtex import pdftext
from tejtex.cli import main
from tejtex.errors import Exit
from tejtex.layout import Layout, Page, read

FONTS = "/F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> /F2 << /Type /Font /Subtype /Type1 /BaseFont /ABCDEF+Helvetica-Bold /FirstChar 32 /LastChar 126 /Widths [" + "600 " * 95 + "] /FontDescriptor << /Type /FontDescriptor /FontName /ABCDEF+Helvetica-Bold /Flags 32 /FontBBox [0 -200 1000 800] /ItalicAngle 0 /Ascent 800 /Descent -200 /CapHeight 700 /StemV 80 >> >> /F3 << /Type /Font /Subtype /Type1 /BaseFont /Times-Roman /Encoding /MacRomanEncoding >>"


def pdf(path, streams, size=(612, 792)):
    n = len(streams)
    kids = " ".join(f"{3 + 2 * i} 0 R" for i in range(n))
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", f"<< /Type /Pages /Kids [{kids}] /Count {n} >>"]
    for i, s in enumerate(streams):
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {size[0]} {size[1]}] /Resources << /Font << {FONTS} >> >> /Contents {4 + 2 * i} 0 R >>")
        objs.append(f"<< /Length {len(s)} >>\nstream\n{s}\nendstream")
    data = b"%PDF-1.4\n"
    offs = []
    for i, o in enumerate(objs):
        offs.append(len(data))
        data += f"{i + 1} 0 obj\n{o}\nendobj\n".encode("latin-1")
    start = len(data)
    data += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    for o in offs:
        data += f"{o:010d} 00000 n \n".encode()
    data += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode()
    path.write_bytes(data)
    return path


def at(x, y, text, size=10, font="F1"):
    return f"BT /{font} {size} Tf {x} {y} Td ({text}) Tj ET\n"


def lines(tmp_path, stream, lay=None):
    return pdftext.read(pdf(tmp_path / "a.pdf", [stream]), lay or Layout())[0]


def two():
    lay = Layout(measured=True, width=612, height=792, left=72, right=72, top=72, bottom=72, left_even=72, right_even=72)
    lay.text_width = 468
    lay.text_height = 648
    lay.columns = 2
    lay.column_width = 229
    lay.column_sep = 10
    lay.pages = [Page(1, 612, 792, "1", 2)]
    return lay


def test_one_line(tmp_path):
    (x,) = lines(tmp_path, at(72, 700, "Hello") + at(102, 700, "world"))
    assert (x.text, x.font, x.size, x.page, x.region, x.column) == ("Hello world", "Helvetica", 10.0, 1, "body", 0)
    assert (x.x0, x.y) == (72.0, 92.0)
    assert x.x1 == pytest.approx(102 + 23.89, abs=0.01)
    assert len(x.spans) == 1


def test_no_space_for_a_kern(tmp_path):
    (x,) = lines(tmp_path, at(72, 700, "Hello") + at(72 + 22.78 + 0.6, 700, "world"))
    assert x.text == "Helloworld"


def test_space_just_over_the_limit(tmp_path):
    (x,) = lines(tmp_path, at(72, 700, "Hello") + at(72 + 22.78 + 1.3, 700, "world"))
    assert x.text == "Hello world"


def test_lines_top_to_bottom(tmp_path):
    got = lines(tmp_path, at(72, 676, "three") + at(72, 700, "one") + at(72, 688, "two"))
    assert [x.text for x in got] == ["one", "two", "three"]
    assert [x.y for x in got] == [92.0, 104.0, 116.0]


def test_superscript_and_subscript_join_the_line(tmp_path):
    s = at(72, 700, "x") + at(77, 703.6, "2", 7) + at(90, 700, "a") + at(95.56, 698.5, "i", 7) + at(72, 688, "next")
    got = lines(tmp_path, s)
    assert [x.text for x in got] == ["x2 ai", "next"]
    assert got[0].size == 10.0
    assert [(sp.text, sp.size) for sp in got[0].spans] == [("x", 10.0), ("2 ", 7.0), ("a", 10.0), ("i", 7.0)]


def test_script_before_its_line(tmp_path):
    got = lines(tmp_path, at(77, 703.6, "2", 7) + at(72, 700, "x"))
    assert [x.text for x in got] == ["x2"]
    assert got[0].y == 92.0


def test_script_goes_to_the_line_it_touches(tmp_path):
    s = at(120, 706, "a", 10) + at(72, 700, "E = mc", 10) + at(101.5, 703.6, "2", 7) + at(120, 694, "b", 10)
    got = lines(tmp_path, s)
    assert [x.text for x in got] == ["a", "E = mc2", "b"]


def test_accent_row_joins_the_line_under_it(tmp_path):
    s = at(72, 700, "In matrix form of S,") + at(150.5, 702.5, "^") + at(72, 688, "next")
    got = lines(tmp_path, s)
    assert [x.text for x in got] == ["In matrix form of S^,", "next"]


def test_same_size_row_that_does_not_touch_stays(tmp_path):
    s = at(72, 700, "x = y") + at(150, 703, "a") + at(72, 688, "next")
    got = lines(tmp_path, s)
    assert [x.text for x in got] == ["a", "x = y", "next"]


def test_small_line_far_away_stays(tmp_path):
    got = lines(tmp_path, at(72, 700, "big", 14) + at(72, 688, "small", 8))
    assert [x.text for x in got] == ["big", "small"]


def test_fonts_and_spans(tmp_path):
    (x,) = lines(tmp_path, at(72, 700, "plain") + at(100, 700, "bold", 10, "F2"))
    assert [(s.text, s.font) for s in x.spans] == [("plain ", "Helvetica"), ("bold", "Helvetica-Bold")]
    assert x.font == "Helvetica"
    assert x.text == "plain bold"


def test_size_from_the_text_matrix(tmp_path):
    (x,) = lines(tmp_path, "BT /F1 1 Tf 12 0 0 12 72 700 Tm (A) Tj ET\n")
    assert x.size == 12.0


def test_size_from_the_page_matrix(tmp_path):
    (x,) = lines(tmp_path, "q 2 0 0 2 0 0 cm BT /F1 5 Tf 36 350 Td (A) Tj ET Q\n")
    assert (x.size, x.x0, x.y) == (10.0, 72.0, 92.0)


def test_rotated_text_is_left_out(tmp_path):
    got = lines(tmp_path, at(72, 700, "up") + "BT /F1 10 Tf 0 1 -1 0 300 300 Tm (side) Tj ET\n")
    assert [x.text for x in got] == ["up"]


def test_ligature_is_split(tmp_path):
    (x,) = lines(tmp_path, at(72, 700, "\\336nd", 10, "F3"))
    assert x.text == "find"


def test_glyph_without_unicode(tmp_path, monkeypatch):
    monkeypatch.setattr("pdfminer.layout.LTChar.get_text", lambda c: "(cid:18)")
    (x,) = lines(tmp_path, at(72, 700, "A"))
    assert x.text == "\ufffd"


def test_font_names():
    assert pdftext.name("ABCDEF+CMR10") == "CMR10"
    assert pdftext.name("Times-Roman") == "Times-Roman"
    assert pdftext.name("Abc+Font") == "Abc+Font"


def test_empty_page(tmp_path):
    assert pdftext.read(pdf(tmp_path / "a.pdf", ["", at(72, 700, "x")]), Layout()) == [[], pdftext.read(pdf(tmp_path / "b.pdf", ["", at(72, 700, "x")]), Layout())[1]]
    assert pdftext.read(pdf(tmp_path / "a.pdf", [""]), Layout()) == [[]]


def test_regions(tmp_path):
    s = at(72, 760, "Header") + at(72, 700, "Body") + at(300, 40, "7") + at(10, 500, "note", 6) + at(72, 72, "last")
    got = lines(tmp_path, s, two())
    assert [(x.region, x.text) for x in got] == [("head", "Header"), ("body", "Body"), ("body", "last"), ("foot", "7"), ("margin", "note")]


def test_two_columns_in_reading_order(tmp_path):
    s = at(311, 600, "right one") + at(72, 600, "left one") + at(72, 588, "left two") + at(311, 590, "right two") + at(250, 650, "A Wide Title Here", 14)
    got = lines(tmp_path, s, two())
    assert [(x.column, x.text) for x in got] == [(0, "A Wide Title Here"), (1, "left one"), (1, "left two"), (2, "right one"), (2, "right two")]
    assert [x.x0 for x in got[1:]] == [72.0, 72.0, 311.0, 311.0]


def test_wide_line_splits_the_page_into_bands(tmp_path):
    s = at(72, 600, "a1") + at(311, 600, "b1") + at(200, 500, "wide caption across both columns") + at(72, 400, "a2") + at(311, 400, "b2")
    got = lines(tmp_path, s, two())
    assert [x.text for x in got] == ["a1", "b1", "wide caption across both columns", "a2", "b2"]
    assert [x.column for x in got] == [1, 2, 0, 1, 2]


def test_mark_past_the_gutter_joins_its_wide_line(tmp_path):
    s = at(250, 650, "A Centered Author Name", 12) + at(380, 654, "*", 7) + at(72, 600, "left") + at(311, 600, "right")
    got = lines(tmp_path, s, two())
    assert [(x.column, x.text) for x in got] == [(0, "A Centered Author Name*"), (1, "left"), (2, "right")]
    assert got[0].size == 12.0


def test_punctuation_hanging_into_the_gutter_keeps_the_columns(tmp_path):
    s = at(72, 600, "left text") + at(300, 600, ".") + at(311, 605, "right") + at(72, 590, "more") + at(311, 595, "second")
    got = lines(tmp_path, s, two())
    assert [(x.column, x.text) for x in got] == [(1, "left text ."), (1, "more"), (2, "right"), (2, "second")]


def test_heading_and_other_column_on_one_baseline_keep_their_sizes(tmp_path):
    s = at(72, 600, "1 One", 14) + at(311, 600, "text in the second column", 10)
    got = lines(tmp_path, s, two())
    assert [(x.column, x.text, x.size) for x in got] == [(1, "1 One", 14.0), (2, "text in the second column", 10.0)]


def test_one_column_page_in_a_two_column_document(tmp_path):
    lay = two()
    lay.pages = [Page(1, 612, 792, "1", 1)]
    got = lines(tmp_path, at(72, 600, "left") + at(311, 600, "right"), lay)
    assert [(x.column, x.text) for x in got] == [(0, "left right")]


def test_last_page_reported_with_one_column_is_read_in_two(tmp_path):
    lay = two()
    lay.pages = [Page(1, 612, 792, "1", 2, 229, 10), Page(2, 612, 792, "2", 1, 468, 10)]
    first = at(72, 600, "a") + at(311, 600, "b")
    left = "".join(at(72, 600 - 12 * k, f"left {k}") for k in range(6))
    right = "".join(at(311 + (12 if k == 2 else 0), 603 - 12 * k, f"right {k}") for k in range(6))
    got = pdftext.read(pdf(tmp_path / "a.pdf", [first, left + right]), lay)[1]
    assert [x.column for x in got] == [1] * 6 + [2] * 6
    assert got[6].text == "right 0"


def test_one_column_page_with_wide_lines_stays_one_column(tmp_path):
    lay = two()
    lay.pages = [Page(1, 612, 792, "1", 2, 229, 10), Page(2, 612, 792, "2", 1, 468, 10)]
    text = "".join(at(72, 600 - 12 * k, "a long line of text that runs across the whole page width here") for k in range(8))
    text += "".join(at(311, 400 - 12 * k, f"short {k}") for k in range(3))
    got = pdftext.read(pdf(tmp_path / "a.pdf", [at(72, 600, "a"), text]), lay)[1]
    assert {x.column for x in got} == {0}


def test_even_page_margins(tmp_path):
    lay = two()
    lay.twoside = True
    lay.left_even = 100
    lay.pages = [Page(1, 612, 792, "1", 2), Page(2, 612, 792, "2", 2)]
    f = pdf(tmp_path / "a.pdf", [at(72, 600, "odd") + at(335, 600, "x"), at(100, 600, "even") + at(335, 600, "x")])
    one, other = pdftext.read(f, lay)
    assert [(x.column, x.text) for x in one] == [(1, "odd"), (2, "x")]
    assert [(x.column, x.text) for x in other] == [(0, "even x")]


def test_without_a_measured_layout(tmp_path):
    lay = Layout()
    got = lines(tmp_path, at(72, 760, "Header") + at(72, 600, "left") + at(311, 600, "right"), lay)
    assert [(x.region, x.column, x.text) for x in got] == [("body", 0, "Header"), ("body", 0, "left right")]


WORDS = "The quick brown fox jumps over the lazy dog and runs on. "
DOC = "\\documentclass[twocolumn]{article}\n\\usepackage[a4paper,margin=2cm]{geometry}\n\\title{A Long Title That Spans Both Columns}\n\\author{A. Writer}\n\\date{}\n\\begin{document}\n\\maketitle\n\\section{One}\n" + WORDS * 150 + "\n\nEnergy is $E = mc^2$ and $x_i$.\\footnote{A note.}\n\\end{document}\n"


def squeeze(s):
    return s.replace(" ", "").replace("-", "")


def test_real_two_column_paper(tmp_path, real_latexmk, real_pandoc):
    src = tmp_path / "main.tex"
    src.write_text(DOC, encoding="utf-8")
    out = tmp_path / "l.json"
    assert main(["build", str(src), "--layout", str(out), "-q"]) == Exit.OK
    lay = read((tmp_path / "main.log").read_text("utf-8", "replace"), tmp_path / "main.pdf")
    assert json.loads(out.read_text())["columns"] == 2
    pages = pdftext.read(tmp_path / "main.pdf", lay)
    assert len(pages) == len(lay.pages) > 1
    first = pages[0]
    assert (first[0].text, first[0].column, first[0].font) == ("A Long Title That Spans Both Columns", 0, "CMR17")
    assert (first[1].text, first[1].column) == ("A. Writer", 0)
    assert (first[2].text, first[2].column, first[2].font) == ("1 One", 1, "CMBX12")
    assert first[2].size == pytest.approx(14.35, abs=0.01)
    assert first[2].x0 == pytest.approx(lay.left, abs=0.01)
    assert [(x.region, x.text) for x in first if x.region != "body"] == [("foot", "1")]
    body = [x for p in pages for x in p if x.region == "body" and x.font == "CMR10"]
    assert {x.size for x in body} == {9.96}
    text = squeeze("".join(x.text for p in pages for x in p if x.region == "body"))
    assert squeeze(WORDS * 150) in text
    assert "EnergyisE=mc2andxi.1" in text
    assert text.endswith("1Anote.")
    second = pages[1]
    assert second[0].column == 1 and second[0].y == pytest.approx(lay.top + 9.963, abs=0.05)
    left = [x for x in second if x.column == 1]
    right = [x for x in second if x.column == 2]
    assert left and right
    assert min(x.x0 for x in left) == pytest.approx(lay.left, abs=0.01)
    assert max(x.x1 for x in left) == pytest.approx(lay.left + lay.column_width, abs=0.05)
    assert min(x.x0 for x in right) == pytest.approx(lay.left + lay.column_width + lay.column_sep, abs=0.01)
    gaps = [b.y - a.y for a, b in zip(left, left[1:])]
    assert sorted(gaps)[len(gaps) // 2] == pytest.approx(lay.leading, abs=0.05)
    order = [second.index(x) for x in left] + [second.index(x) for x in right]
    assert order == sorted(order)
