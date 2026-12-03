from types import SimpleNamespace

from helpers import W, make, part
from tejtex import backend, typeset
from tejtex.backend.check import check
from tejtex.ir.nodes import Cell, Figure, Math, Paragraph, Row, Table, TextRun
from tejtex.typeset import Look, Typeset

M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"


def p(s, st="BodyText"):
    return Paragraph(st, [TextRun(s)])


def floats():
    t = Table([Row([Cell([p("a", "Compact")]), Cell([p("b", "Compact")])])], [None, None], caption=[p("Two cells.", "Caption")], number="1")
    f = Figure([p("[picture]", "Figure")], caption=[p("A drawing.", "Caption")], number="1")
    return t, f


def kids(data):
    out = []
    for k in part(data).find(W + "body"):
        fp = k.find(f"{W}pPr/{W}framePr")
        tp = k.find(f"{W}tblPr/{W}tblpPr")
        pb = k.find(f"{W}pPr/{W}pageBreakBefore") is not None
        t = "".join(x.text or "" for x in k.iter(W + "t", M + "t"))
        pos = fp if fp is not None else tp
        out.append((k.tag.split("}")[1], t, dict((a.split("}")[1], v) for a, v in pos.attrib.items()) if pos is not None else None, pb))
    return out


def test_moved_floats_are_framed_and_floating_before_their_anchor():
    t, f = floats()
    a, b = p("First."), p("Second.")
    ts = Typeset({"Normal": Look(size=10.0, leading=12.0)}, cuts={id(b): [(-1, "page", None)]}, floats={id(b): [
        {"node": f, "page": 2, "col": 0, "x": 72, "w": 400, "y": 120, "h": 60, "gap": 12, "top": 72},
        {"node": t, "page": 2, "col": 0, "x": 72, "w": 400, "y": 80, "h": 30, "gap": 12, "top": 72, "body": 95}]})
    data = backend.render(make([a, t, f, b]), None, ts)
    assert check(data) == []
    got = kids(data)
    assert [g[1] for g in got[:-1]] == ["First.", "Table 1: Two cells.", "ab", "[picture]", "Figure 1: A drawing.", "Second."]
    cap, tbl, pic, fcap, sec = got[1:6]
    assert cap[2]["y"] == "1440" and cap[2]["x"] == "1440" and cap[2]["w"] == "8000" and cap[2]["vSpace"] == "0" and cap[3]
    assert tbl[2]["tblpY"] == str(round(93 * 20)) and tbl[2]["bottomFromText"] == "240"
    assert pic[2] == fcap[2] and pic[2]["vSpace"] == "240" and int(pic[2]["y"]) >= 2400
    assert sec[2] is None and not sec[3] and got[0][2] is None
    space = part(data).find(f".//{W}framePr/../{W}spacing")
    assert space.get(W + "before") == "160"


def test_here_floats_and_floats_without_a_map_stay_in_the_text():
    t, f = floats()
    data = backend.render(make([p("First."), t, f, p("Second.")]), None, Typeset({"Normal": Look(size=10.0)}))
    assert all(g[2] is None for g in kids(data))
    box = lambda page, y0, y1, x0=72, x1=472: SimpleNamespace(page=page, x0=x0, y0=y0, x1=x1, y1=y1)
    el = lambda i, kind, *bs, parent=-1: SimpleNamespace(id=i, kind=kind, parent=parent, status="mapped", boxes=list(bs))
    a, b = p("First."), p("Second.")
    els = [el(0, "paragraph", box(1, 100, 300)), el(1, "table", box(1, 310, 400)), el(2, "caption", box(1, 310, 320), parent=1),
           el(3, "cell", box(1, 330, 340), parent=1), el(4, "figure", box(2, 80, 200)), el(5, "caption", box(2, 190, 200), parent=4),
           el(6, "paragraph", box(1, 410, 700), box(2, 210, 400)), el(7, "paragraph", box(2, 410, 500))]
    m = SimpleNamespace(elements=els, tops=[(a, 0, 1), (t, 1, 4), (f, 4, 6), (b, 6, 7), (p("Third."), 7, 8)], lines=[])
    lay = SimpleNamespace(left=72, left_even=0, twoside=False, text_width=400, top=72)
    out = typeset.floats(m, lay, None)
    assert list(out) == [id(m.tops[4][0])] and [x["node"] for x in out[id(m.tops[4][0])]] == [f]


def test_floats_on_a_page_that_starts_with_an_equation_come_before_it():
    t, f = floats()
    om = '<m:oMathPara xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"><m:oMath><m:r><m:t>x</m:t></m:r></m:oMath></m:oMathPara>'
    eq = Math("x", True, [], om)
    a = Paragraph("BodyText", [TextRun("Before"), eq, TextRun(" after.")])
    ts = Typeset({"Normal": Look(size=10.0, leading=12.0)}, cuts={id(eq): [(0, "page", None)]}, floats={id(eq): [
        {"node": f, "page": 2, "col": 0, "x": 72, "w": 400, "y": 80, "h": 60, "gap": 12, "top": 72}]})
    data = backend.render(make([a, f]), None, ts)
    assert check(data) == []
    got = kids(data)
    assert [g[1] for g in got[:-1]] == ["Before", "[picture]", "Figure 1: A drawing.", "x", "after."]
    assert got[1][3] and got[1][2] is not None and not any(g[3] for g in got[2:])


def test_stacked_floats_follow_the_text_before_them():
    t, f = floats()
    box = lambda page, y0, y1: SimpleNamespace(page=page, x0=72, y0=y0, x1=472, y1=y1)
    el = lambda i, kind, *bs, parent=-1: SimpleNamespace(id=i, kind=kind, parent=parent, status="mapped", boxes=list(bs))
    lay = SimpleNamespace(left=72, left_even=0, twoside=False, text_width=400, top=72)
    for end, moved in ((box(1, 100, 300), True), (box(2, 60, 70), False)):
        a, b = p("First."), p("Second.")
        els = [el(0, "paragraph", end), el(1, "table", box(2, 80, 140)), el(2, "caption", box(2, 80, 90), parent=1),
               el(3, "cell", box(2, 100, 140), parent=1), el(4, "figure", box(2, 150, 300)), el(5, "caption", box(2, 290, 300), parent=4),
               el(6, "paragraph", box(2, 320, 500))]
        m = SimpleNamespace(elements=els, tops=[(a, 0, 1), (t, 1, 4), (f, 4, 6), (b, 6, 7)], lines=[])
        out = typeset.floats(m, lay, None)
        if not moved:
            assert out == {}
            continue
        assert list(out) == [id(b)] and [x["node"] for x in out[id(b)]] == [t, f]
        assert [x["gap"] for x in out[id(b)]] == [10, 20]


def test_equations_on_float_pages_move_their_space_to_the_paragraph_above():
    t, f = floats()
    om = '<m:oMathPara xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"><m:oMath><m:r><m:t>x</m:t></m:r></m:oMath></m:oMathPara>'
    eq, top = Math("x", True, [], om), Math("y", True, [], om)
    a = Paragraph("BodyText", [TextRun("Before"), eq, TextRun(" after.")])
    c = Paragraph("BodyText", [top, TextRun("More.")])
    looks = {"Normal": Look(size=10.0, leading=12.0), "Equation": Look(before=9.0, after=6.0), "BodyText": Look(after=2.0)}
    ts = Typeset(looks, floats={id(top): [{"node": f, "page": 2, "col": 0, "x": 72, "w": 400, "y": 80, "h": 60, "gap": 12, "top": 72}]},
                 flat={id(eq), id(top)})
    data = backend.render(make([a, c, f]), None, ts)
    assert check(data) == []
    ps = [k for k in part(data).find(W + "body") if k.tag == W + "p"]
    space = lambda k, side: k.find(f"{W}pPr/{W}spacing").get(W + side) if k.find(f"{W}pPr/{W}spacing") is not None else None
    txt = lambda k: "".join(x.text or "" for x in k.iter(W + "t", M + "t"))
    assert [txt(k) for k in ps] == ["Before", "x", "after.", "[picture]", "Figure 1: A drawing.", "x", "More."]
    assert space(ps[0], "after") == "220" and space(ps[1], "before") == "0"
    assert space(ps[5], "before") == "0" and space(ps[2], "after") is None


def test_float_pages_and_heading_spaces_come_from_the_pdf():
    from tejtex.ir.nodes import Heading
    box = lambda page, y0, y1: SimpleNamespace(page=page, x0=72, y0=y0, x1=472, y1=y1)
    el = lambda i, kind, *bs: SimpleNamespace(id=i, kind=kind, parent=-1, status="mapped", boxes=list(bs))
    x, y = Math("x", True, [], "<m/>"), Math("y", True, [], "<m/>")
    m = SimpleNamespace(elements=[el(0, "equation", box(1, 100, 110)), el(1, "equation", box(2, 100, 110))], formulas={0: x, 1: y})
    assert typeset.flat(m, {1: [{"page": 2}]}) == {id(y)}
    lay = SimpleNamespace(leading=12.0, size=10.0)
    looks = {"Heading1": Look(before=20.0)}
    h1, h2, h3 = (Heading(1, [TextRun(s)], "Heading1") for s in "ABC")
    p1, p2, p3 = p("One."), Paragraph("BodyText", [x]), p("Three.")
    els = [el(0, "paragraph", box(1, 100, 200)), el(1, "heading", box(1, 212, 222)), el(2, "paragraph", box(1, 230, 300)),
           el(3, "heading", box(1, 350, 360)), el(4, "paragraph", box(1, 370, 400)), el(5, "heading", box(1, 423, 433))]
    m = SimpleNamespace(elements=els, tops=[(p1, 0, 1), (h1, 1, 2), (p2, 2, 3), (h2, 3, 4), (p3, 4, 5), (h3, 5, 6)])
    assert typeset.heads(m, looks, lay, {1: [{"page": 1}]}) == {id(h1): 10.0}
    assert typeset.heads(m, looks, lay, {1: [{"page": 2}]}) == {}
    data = backend.render(make([p1, h1]), None, Typeset({"Normal": Look(size=10.0)}, heads={id(h1): 10.0}))
    assert part(data).find(f".//{W}pStyle[@{W}val='Heading1']/../{W}spacing").get(W + "before") == "200"
