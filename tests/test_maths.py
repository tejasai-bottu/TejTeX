from lxml import etree

from helpers import W, make, marks, paras, part
from tejtex import backend, maths
from tejtex.backend.check import check
from tejtex.config import Config
from tejtex.ir.build import equation
from tejtex.ir.nodes import Heading, Math, Paragraph, Seq, TextRun
from tejtex.typeset import Look, Typeset

M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
API = [1, 23, 1, 1]
EQ = (f'<m:oMathPara xmlns:m="{M[1:-1]}"><m:oMath><m:r><m:t>a</m:t></m:r><m:r><m:t>=</m:t></m:r>'
      '<m:r><m:t>b</m:t></m:r></m:oMath></m:oMathPara>')


def test_inline_and_display_maths_become_omml(real_pandoc):
    a = Math("x^2", False)
    b = Math(r"\frac{a}{b}", True)
    d = make([Paragraph("BodyText", [TextRun("Let "), a, TextRun(" hold.")]), Paragraph("BodyText", [b])])
    maths.convert(d, API, Config())
    assert etree.fromstring(a.omml).tag == M + "oMath"
    assert etree.fromstring(a.omml).find(f".//{M}sSup") is not None
    assert etree.fromstring(b.omml).tag == M + "oMathPara"
    assert etree.fromstring(b.omml).find(f".//{M}f") is not None


def test_old_font_switches_and_revtex_symbols_convert(real_pandoc, caplog):
    caplog.set_level("WARNING", logger="tejtex")
    assert maths.fix(r"{\cal M}\alt{\bf [}p{\rm d}\openone\alto") == r"\mathcal{M}\lesssim\mathbf{[}p\mathrm{d}\mathbb{1}\alto"
    a = Math(r"{\cal M}\agt{\bf p}", True)
    b = Math(r"\nosuchmacro x", False)
    maths.convert(make([Paragraph("BodyText", [a, b])]), API, Config())
    assert a.omml and a.tex == r"{\cal M}\agt{\bf p}"
    assert b.omml == "" and "1 of 2 formulas stay TeX source" in caplog.text


def test_maths_stay_tex_when_pandoc_fails(fake, monkeypatch, caplog):
    caplog.set_level("WARNING", logger="tejtex")
    a = Math("x^2", False)
    maths.convert(make([Paragraph("BodyText", [a])]), API, Config(pandoc=fake))
    assert a.omml == "" and "equations stay TeX source" in caplog.text
    monkeypatch.setenv("FAKE_MODE", "fail")
    maths.convert(make([Paragraph("BodyText", [a])]), API, Config(pandoc=fake))
    assert a.omml == "" and "exit code 64" in caplog.text


def test_numbered_equations_are_native_with_seq_fields():
    x = Math("a = b", True, [("2", "eq_a", "eq:a", Seq("Equation"), 0)], EQ)
    data = backend.render(make([Paragraph("BodyText", [TextRun("Since"), x, TextRun(" we stop.")])]))
    assert check(data) == []
    got = paras(data)
    assert [g[0] for g in got] == ["BodyText", "Equation", "BodyText"]
    assert "".join(t for t, _ in got[2][1]) == "we stop."
    eq = part(data).findall(f".//{W}p")[1]
    arr = eq.find(f"{M}oMathPara/{M}oMath/{M}eqArr")
    assert arr.find(f"{M}eqArrPr/{M}maxDist").get(M + "val") == "1"
    assert "".join(t.text for t in arr.iter(M + "t")) == "a=b#"
    assert [f.get(W + "instr") for f in arr.iter(W + "fldSimple")] == [" SEQ Equation \\* ARABIC "]
    assert marks(data) == {"eq_a": "2"}


def test_every_row_of_an_array_gets_its_number():
    rows = (f'<m:oMathPara xmlns:m="{M[1:-1]}"><m:oMath><m:eqArr><m:e><m:r><m:t>a</m:t></m:r></m:e>'
            '<m:e><m:r><m:t>b</m:t></m:r></m:e></m:eqArr></m:oMath></m:oMathPara>')
    x = Math("a\\\\b", True, [("1.1", "eq_a", "eq:a", Seq("Equation", 1), 0), ("1.2", None, None, Seq("Equation", 1), 1)], rows)
    data = backend.render(make([Paragraph("BodyText", [x])]))
    assert check(data) == []
    es = part(data).findall(f".//{M}eqArr/{M}e")
    assert len(es) == 2
    assert [[f.get(W + "instr") for f in e.iter(W + "fldSimple")] for e in es] == [[" STYLEREF 1 \\w ", " SEQ Equation \\* ARABIC \\s 1 "]] * 2
    assert ["".join(t.text for t in e.iter(W + "t")) for e in es] == ["11", "12"]


def test_numbered_rows_of_eqnarray_are_rows_of_a_word_equation_array():
    cell = lambda t: f"<m:e><m:r><m:t>{t}</m:t></m:r></m:e>"
    rows = "".join(f"<m:mr>{cell(a)}{cell('=')}{cell(b)}</m:mr>" for a, b in (("E", "mc"), ("F", "ma")))
    om = f'<m:oMathPara xmlns:m="{M[1:-1]}"><m:oMath><m:m><m:mPr/>{rows}</m:m></m:oMath></m:oMathPara>'
    x = Math("E&=&mc\\\\F&=&ma", True, [("1", None, None, Seq("Equation"), 0), ("2", None, None, Seq("Equation"), 1)], om)
    data = backend.render(make([Paragraph("BodyText", [x])]))
    assert check(data) == []
    es = part(data).findall(f".//{M}eqArr/{M}e")
    assert ["".join(t.text for t in e.iter(M + "t", W + "t")) for e in es] == ["E&=mc#1", "F&=ma#2"]
    assert part(data).find(f".//{M}m") is None


def test_inline_omml_stays_in_the_paragraph():
    om = f'<m:oMath xmlns:m="{M[1:-1]}"><m:r><m:t>x</m:t></m:r></m:oMath>'
    data = backend.render(make([Paragraph("BodyText", [TextRun("Let "), Math("x", False, [], om), TextRun(" hold.")])]))
    ps = part(data).findall(f".//{W}p")
    assert len(ps) == 1 and ps[0].find(M + "oMath") is not None


def test_heading_after_an_equation_keeps_the_larger_space():
    t = Typeset({"Normal": Look(size=10.0), "Equation": Look(before=6, after=8), "Heading1": Look(before=14, after=4)})
    for nxt, want in ((Heading(1, [TextRun("Next")], "Heading1"), "0"), (Paragraph("BodyText", [TextRun("Next")]), None)):
        x = Math("a = b", True, [], EQ)
        data = backend.render(make([Paragraph("BodyText", [TextRun("Since"), x]), nxt]), None, t)
        assert check(data) == []
        eq = part(data).findall(f".//{W}p")[1]
        sp = eq.find(f"{W}pPr/{W}spacing")
        assert (sp.get(W + "after") if sp is not None else None) == want


def test_a_comment_does_not_hide_an_equation_number():
    numbered, rows = equation("\\begin{eqnarray}\na &=& b \\nonumber\\\\ % use \\nonumber.\n&=& c\n\\end{eqnarray}")
    assert numbered and len(rows) == 2 and "nonumber" in rows[0] and "nonumber" not in rows[1]
    assert "50\\%" in equation("\\begin{equation}x = 50\\% % note\n\\end{equation}")[1][0]
