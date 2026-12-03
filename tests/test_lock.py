import zipfile

from lxml import etree

from tejtex import build, layout, pdftext
from tejtex.cli import main
from tejtex.errors import Exit

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
WORDS = ("Every strategy reads the posting lists of the query terms and keeps a heap of the best documents, "
         "while the electroencephalographic baseline traverses everything without skipping a single block. ")


def make(tmp_path, opts, body, *args):
    src = tmp_path / "main.tex"
    src.write_text("\\documentclass[%s]{article}\n\\usepackage[textwidth=230pt,textheight=200pt]{geometry}\n\\begin{document}\n%s\n\\end{document}\n" % (opts, body),
                   encoding="utf-8")
    assert main(["build", str(src), "-q", *args]) == Exit.OK
    return src


def pieces(src, start):
    x = etree.fromstring(zipfile.ZipFile(src.with_suffix(".docx")).read("word/document.xml"))
    for p in x.iter(W + "p"):
        out, cur, kinds = [], "", []
        for e in p.iter(W + "t", M + "t", W + "br"):
            if e.tag != W + "br":
                cur += e.text or ""
            else:
                out.append(cur)
                kinds.append(e.get(W + "type") or "line")
                cur = ""
        out.append(cur)
        if out[0].startswith(start):
            return out, kinds
    return None, None


def pdf_lines(src):
    pdf = src.with_suffix(".pdf")
    lay = layout.read(build.read_log(src, pdf), pdf)
    return ["".join(ln.text.split()) for page in pdftext.read_all(pdf, lay)[0] for ln in page if ln.region == "body"]


def test_lines_and_hyphens_follow_the_pdf(tmp_path, real_latexmk, real_pandoc):
    src = make(tmp_path, "", "Every " + WORDS * 3)
    got, kinds = pieces(src, "Every")
    pdf = pdf_lines(src)
    assert len(got) > 3 and set(kinds) == {"line"}
    assert ["".join(x.split()) for x in got] == pdf[:len(got)]
    assert any(x.endswith("-") for x in got) == any(x.endswith("-") for x in pdf)
    again = make(tmp_path, "", "Every " + WORDS * 3, "--reflow")
    assert pieces(again, "Every")[1] == []


def test_page_breaks_in_one_column_only(tmp_path, real_latexmk, real_pandoc):
    src = make(tmp_path, "", "\n\n".join(["First " + WORDS * 2, "Second " + WORDS * 4, "Third " + WORDS]))
    got, kinds = pieces(src, "Second")
    assert "page" in kinds and kinds.count("page") == 1
    src = make(tmp_path, "twocolumn", "\n\n".join(["First " + WORDS * 2, "Second " + WORDS * 4, "Third " + WORDS]))
    got, kinds = pieces(src, "Second")
    assert len(got) > 3 and set(kinds) == {"line"}


def test_paragraphs_with_native_maths_are_locked_and_with_placeholders_not(tmp_path, real_latexmk, real_pandoc):
    more = ("Compression shrinks each posting list so that decoding stays cheap, and the cache keeps $c_k$ hot blocks "
            "of frequently requested terms in memory for the later queries of every user.")
    src = make(tmp_path, "", "Every " + WORDS.replace("heap", "heap $h_k$") + more)
    got, kinds = pieces(src, "Every")
    assert len(got) > 3 and set(kinds) == {"line"}
    assert ["".join(x.split()) for x in got] == pdf_lines(src)[:len(got)]
    assert b"m:oMath" in zipfile.ZipFile(src.with_suffix(".docx")).read("word/document.xml")
    src = make(tmp_path, "", "Every " + WORDS.replace("heap", "heap \\footnotetext{x}") * 3)
    assert pieces(src, "Every")[1] == []


def test_page_breaks_before_and_after_display_equations(tmp_path, real_latexmk, real_pandoc):
    eqs = "\n\\begin{equation}\nf(x)=(x+a)(x+b)\n\\end{equation}\n\\begin{equation}\ng(x)=x^2+(a+b)x+ab\n\\end{equation}\nAfter "
    got = []
    for n in (40, 49):
        d = tmp_path / str(n)
        d.mkdir()
        src = make(d, "", "Start " + " ".join(f"word{i}" for i in range(n)) + " " + WORDS * 2 + eqs + WORDS)
        x = etree.fromstring(zipfile.ZipFile(src.with_suffix(".docx")).read("word/document.xml"))
        got.append([p.find(f"{W}pPr/{W}pageBreakBefore") is not None for p in x.iter(W + "p")])
    assert got == [[False, False, False, True], [False, False, True, False]]


def test_lines_too_wide_for_word_are_condensed(monkeypatch):
    from helpers import make as doc
    from tejtex import backend
    from tejtex.backend import writer
    from tejtex.ir.nodes import Paragraph, TextRun
    from tejtex.typeset import Look, Typeset
    import io

    monkeypatch.setattr(writer, "width", lambda s, font, size, bold, italic: 0.5 * size * len(s))
    run = TextRun("aaaa bbbb cccc dddd eeee ffff")
    ts = Typeset({"Normal": Look(font="Cambria", size=10.0)}, cuts={id(run): [(10, "line", 45.0), (20, "line", 60.0), (25, "line", 10.0)]})
    data = backend.render(doc([Paragraph("BodyText", [run])]), None, ts)
    x = etree.fromstring(zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml"))
    runs = [(("".join(t.text for t in r.iter(W + "t"))), r.find(f"{W}rPr/{W}spacing")) for r in x.iter(W + "r")]
    got = [(t, sp.get(W + "val") if sp is not None else None) for t, sp in runs if t]
    assert got == [("aaaa bbbb", "-2"), ("cccc dddd", None), ("eeee", None), ("ffff", None)]


def test_paragraphs_the_map_matches_only_in_part_are_not_locked(tmp_path, real_latexmk, real_pandoc):
    src = make(tmp_path, "", "Every " + WORDS.replace("heap", "heap \\ifdefined\\nothing alpha beta gamma delta epsilon zeta eta theta iota kappa\\fi") * 3)
    assert pieces(src, "Every")[1] == []


def test_report_title_and_abstract_pages(tmp_path, real_latexmk, real_pandoc):
    src = tmp_path / "main.tex"
    src.write_text("\\documentclass{report}\n\\title{T}\n\\author{A}\n\\begin{document}\n\\maketitle\n\\begin{abstract}\nShort abstract.\n\\end{abstract}\n"
                   "\\chapter{One}\nFirst chapter text.\n\\chapter{Two}\nSecond chapter text.\n\\end{document}\n", encoding="utf-8")
    assert main(["build", str(src), "-q"]) == Exit.OK
    x = etree.fromstring(zipfile.ZipFile(src.with_suffix(".docx")).read("word/document.xml"))
    starts = ["".join(t.text for t in p.iter(W + "t")) for p in x.iter(W + "p") if p.find(f"{W}pPr/{W}pageBreakBefore") is not None]
    assert starts == ["Abstract", "One", "Two"]


def test_pages_before_the_title_come_first(tmp_path, real_latexmk, real_pandoc):
    src = tmp_path / "main.tex"
    src.write_text("\\documentclass{article}\n\\title{The Title}\n\\author{A}\n\\date{}\n\\begin{document}\nA front page of its own.\n\\newpage\n\\maketitle\n"
                   "Body text after the title.\n\\end{document}\n", encoding="utf-8")
    assert main(["build", str(src), "-q"]) == Exit.OK
    x = etree.fromstring(zipfile.ZipFile(src.with_suffix(".docx")).read("word/document.xml"))
    ps = [("".join(t.text for t in p.iter(W + "t")), p.find(f"{W}pPr/{W}pageBreakBefore") is not None) for p in x.iter(W + "p")]
    ps = [p for p in ps if p[0]]
    assert ps[:4] == [("A front page of its own.", False), ("The Title", True), ("A", False), ("Body text after the title.", False)]
    assert main(["build", str(src), "-q", "--reflow"]) == Exit.OK
