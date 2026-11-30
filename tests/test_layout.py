import json
import subprocess

import pytest

from helpers import PROBE
from tejtex import layout
from tejtex.cli import main
from tejtex.errors import Exit

HEAD = "This is pdfTeX, Version 3.141592653-2.6-1.40.22 (TeX Live 2022)\nDocument Class: article 2021/10/04 v1.4n Standard LaTeX document class\n"
TEXT = "\n\\section{One}\n" + "The quick brown fox jumps over the lazy dog and runs on. " * 200 + "\n\\end{document}\n"


def pdf(path, boxes):
    objs = []
    kids = " ".join(f"{3 + i} 0 R" for i in range(len(boxes)))
    objs.append("<< /Type /Catalog /Pages 2 0 R >>")
    objs.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(boxes)} >>")
    for w, h, rot in boxes:
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {w} {h}] /Rotate {rot} >>")
    data = b"%PDF-1.4\n"
    offs = []
    for i, o in enumerate(objs):
        offs.append(len(data))
        data += f"{i + 1} 0 obj\n{o}\nendobj\n".encode()
    start = len(data)
    data += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    for o in offs:
        data += f"{o:010d} 00000 n \n".encode()
    data += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode()
    path.write_bytes(data)
    return path


def wrap(text, n=79):
    out = []
    for line in text.splitlines():
        while len(line) > n:
            out.append(line[:n])
            line = line[n:]
        out.append(line)
    return "\n".join(out) + "\n"


def test_records():
    assert layout.records("x\n<tejtex a=1.5pt/tejtex>\ny\n<tejtex b=/tejtex>\n") == [("a", "1.5pt"), ("b", "")]


def test_records_wrapped_by_tex():
    long = "<tejtex fontname=" + "x" * 100 + "/tejtex>\n<tejtex options=" + "a4paper," * 9 + "/tejtex>\n"
    assert layout.records(wrap(long)) == [("fontname", "x" * 100), ("options", "a4paper," * 9)]


@pytest.mark.parametrize("n", range(60, 80))
def test_records_wrapped_inside_the_end_marker(n):
    assert layout.records(wrap("<tejtex k=" + "v" * 62 + "/tejtex>\nnext\n", n)) == [("k", "v" * 62)]


def test_records_unfinished():
    assert layout.records("<tejtex a=1\n" + "junk\n" * 30 + "<tejtex b=2/tejtex>\n") == [("b", "2")]


def test_records_only_at_line_start():
    assert layout.records("see <tejtex a=1/tejtex>\n") == []


def test_units():
    assert layout.bp("72.27pt") == 72.0
    assert layout.bp("0.0pt plus 1.0pt") == 0.0
    assert layout.bp("-18.06749pt") == -18.0
    assert layout.bp("") == 0.0
    assert layout.number("", 1.0) == 1.0
    assert layout.number("1.5", 1.0) == 1.5


def test_sizes(tmp_path):
    f = pdf(tmp_path / "a.pdf", [(612, 792, 0), (595.276, 841.89, 0), (612, 792, 90)])
    assert layout.sizes(f) == [(612.0, 792.0), (595.276, 841.89), (792.0, 612.0)]


def test_sizes_bad_pdf(tmp_path, caplog):
    caplog.set_level("WARNING", logger="tejtex")
    f = tmp_path / "a.pdf"
    f.write_bytes(b"%PDF-1.5 fake")
    assert layout.sizes(f) == []
    assert "cannot read the page sizes" in caplog.text


def test_read(tmp_path):
    f = pdf(tmp_path / "a.pdf", [(612, 792, 0)])
    lay = layout.read(HEAD + PROBE, f)
    assert lay.measured
    assert (lay.engine, lay.cls, lay.options) == ("pdftex", "article", ["10pt", "twocolumn"])
    assert (lay.width, lay.height) == (612.0, 792.0)
    assert (lay.left, lay.right, lay.text_width) == (54.0, 54.0, 504.0)
    assert (lay.head_top, lay.head_height, lay.head_sep) == (17.138, 11.955, 24.907)
    assert (lay.top, lay.text_height, lay.bottom) == (54.0, 684.0, 54.0)
    assert (lay.columns, lay.column_width, lay.column_sep, lay.column_rule) == (2, 247.019, 9.963, 0.0)
    assert (lay.font, lay.family, lay.series, lay.shape, lay.encoding) == ("cmr10", "cmr", "m", "n", "OT1")
    assert (lay.size, lay.leading, lay.stretch) == (9.963, 11.955, 1.0)
    assert (lay.par_indent, lay.par_skip) == (9.963, 0.0)
    assert not lay.twoside
    assert [(p.n, p.label, p.columns, p.width) for p in lay.pages] == [(1, "1", 2, 612.0)]
    assert lay.raw["parskip"] == "0.0pt plus 1.0pt"


def test_read_without_probe(tmp_path):
    f = pdf(tmp_path / "a.pdf", [(595.276, 841.89, 0)])
    lay = layout.read(HEAD, f)
    assert not lay.measured
    assert (lay.width, lay.height, lay.left) == (595.276, 841.89, 0.0)
    assert len(lay.pages) == 1


def test_read_without_pdf_uses_the_engine_page(tmp_path):
    f = tmp_path / "a.pdf"
    f.write_bytes(b"junk")
    lay = layout.read(HEAD + PROBE, f)
    assert (lay.width, lay.height, lay.right) == (612.0, 792.0, 54.0)
    assert lay.pages == []


def test_read_page_count_differs(tmp_path, caplog):
    caplog.set_level("WARNING", logger="tejtex")
    f = pdf(tmp_path / "a.pdf", [(612, 792, 0), (612, 792, 0)])
    lay = layout.read(HEAD + PROBE, f)
    assert [p.label for p in lay.pages] == ["", ""]
    assert "lists 1 pages but the PDF has 2" in caplog.text


@pytest.mark.parametrize("head,name", [("This is XeTeX, Version 3.14", "xetex"), ("This is LuaHBTeX, Version 1.15", "luatex"), ("This is LuaTeX, Version 1.10", "luatex"), ("?", "")])
def test_engine(head, name):
    assert layout.engine(head + "\n") == name


def measure(tmp_path, pre, body=TEXT, args=()):
    d = tmp_path / "doc"
    d.mkdir()
    src = d / "main.tex"
    src.write_text(pre + "\n\\begin{document}" + body, encoding="utf-8")
    before = src.read_bytes()
    out = tmp_path / "layout.json"
    assert main(["build", str(src), "--layout", str(out), "-q", *args]) == Exit.OK
    assert src.read_bytes() == before
    assert sorted(f.name for f in d.iterdir() if f.suffix in (".tex", ".json", ".sty")) == ["main.tex"]
    return json.loads(out.read_text())


def near(a, b):
    return abs(a - b) <= 0.01


def test_real_geometry(tmp_path, real_latexmk, real_pandoc):
    lay = measure(tmp_path, "\\documentclass[a4paper,11pt]{article}\n\\usepackage[margin=1in]{geometry}")
    assert lay["measured"] and lay["engine"] == "pdftex" and lay["cls"] == "article"
    assert lay["options"] == ["a4paper", "11pt"]
    assert near(lay["width"], 595.276) and near(lay["height"], 841.89)
    for k in ("left", "right", "top", "bottom", "left_even", "right_even"):
        assert near(lay[k], 72.0), k
    assert near(lay["text_width"], 451.276) and near(lay["text_height"], 697.89)
    assert lay["columns"] == 1 and near(lay["column_width"], lay["text_width"])
    assert near(lay["size"], 10.909) and near(lay["leading"], 13.549)
    assert lay["font"] == "cmr10 at 10.95pt"
    assert len(lay["pages"]) > 1
    assert [p["label"] for p in lay["pages"]] == [str(p["n"]) for p in lay["pages"]]
    assert all(near(p["width"], 595.276) and p["columns"] == 1 for p in lay["pages"])


def test_real_uneven_margins(tmp_path, real_latexmk, real_pandoc):
    lay = measure(tmp_path, "\\documentclass{article}\n\\usepackage[letterpaper,left=2cm,right=3cm,top=2.5cm,bottom=1.5cm]{geometry}")
    assert near(lay["width"], 612.0) and near(lay["height"], 792.0)
    assert near(lay["left"], 56.693) and near(lay["right"], 85.039)
    assert near(lay["top"], 70.866) and near(lay["bottom"], 42.52)


def test_real_twocolumn(tmp_path, real_latexmk, real_pandoc):
    lay = measure(tmp_path, "\\documentclass[twocolumn]{article}\n\\usepackage[a4paper,margin=2cm,columnsep=20pt]{geometry}")
    assert lay["columns"] == 2
    assert near(lay["column_sep"], 19.925)
    assert near(lay["column_width"], (595.276 - 2 * 56.693 - 19.925) / 2)
    assert all(p["columns"] == 2 for p in lay["pages"])


def test_real_twoside_and_page_labels(tmp_path, real_latexmk, real_pandoc):
    body = "\n\\frontmatter\nPreface.\\newpage More.\n\\mainmatter\n\\chapter{One}\nText.\n\\end{document}\n"
    lay = measure(tmp_path, "\\documentclass[twoside]{book}\n\\usepackage[a4paper,inner=3cm,outer=2cm]{geometry}", body)
    assert lay["twoside"] and lay["cls"] == "book"
    assert near(lay["left"], 85.039) and near(lay["right"], 56.693)
    assert near(lay["left_even"], 56.693) and near(lay["right_even"], 85.039)
    assert [p["label"] for p in lay["pages"]] == ["i", "ii", "1"]


def test_real_class_defaults(tmp_path, real_latexmk, real_pandoc):
    lay = measure(tmp_path, "\\documentclass[12pt]{article}\n\\linespread{1.5}")
    assert near(lay["text_width"], 390 * layout.BP)
    assert near(lay["size"], 12 * layout.BP)
    assert near(lay["leading"], 14.5 * 1.5 * layout.BP)
    assert lay["stretch"] == 1.5
    assert near(lay["par_indent"], 17.62482 * layout.BP)
    assert near(lay["left"] + lay["text_width"] + lay["right"], lay["width"])


def test_real_build_twice_keeps_the_layout(tmp_path, real_latexmk, real_pandoc):
    lay = measure(tmp_path, "\\documentclass{article}\n\\usepackage[a4paper,margin=3cm]{geometry}")
    out = tmp_path / "again.json"
    assert main(["build", str(tmp_path / "doc" / "main.tex"), "--layout", str(out), "-q"]) == Exit.OK
    assert json.loads(out.read_text()) == lay


def test_real_plain_build_first(tmp_path, real_latexmk, real_pandoc):
    d = tmp_path / "doc"
    d.mkdir()
    (d / "main.tex").write_text("\\documentclass{article}\n\\usepackage[a4paper,margin=3cm]{geometry}\n\\begin{document}" + TEXT, encoding="utf-8")
    assert subprocess.run(["latexmk", "-pdf", "-interaction=nonstopmode", "main.tex"], cwd=d, capture_output=True).returncode == 0
    out = tmp_path / "l.json"
    assert main(["build", str(d / "main.tex"), "--layout", str(out), "-q"]) == Exit.OK
    lay = json.loads(out.read_text())
    assert lay["measured"] and near(lay["left"], 85.039)
