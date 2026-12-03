import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

Image = pytest.importorskip("PIL.Image")

spec = importlib.util.spec_from_file_location("fidelity_check", Path(__file__).parent.parent / "scripts" / "fidelity_check.py")
fc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fc)


def page(*boxes, size=(200, 300)):
    im = Image.new("L", size, 255)
    for x0, y0, x1, y1 in boxes:
        im.paste(0, (x0, y0, x1, y1))
    return im


def test_same_page_has_no_difference():
    a = page((20, 20, 120, 30), (20, 40, 150, 50))
    diff, pic = fc.compare(a, a.copy())
    assert diff == 0.0
    assert pic.size == a.size and pic.mode == "RGB"


def test_small_shift_is_within_tolerance():
    diff, _ = fc.compare(page((20, 20, 120, 30)), page((21, 21, 121, 31)))
    assert diff < 0.05


def test_moved_text_is_a_difference():
    diff, _ = fc.compare(page((20, 20, 120, 30)), page((20, 200, 120, 210)))
    assert diff == 1.0


def test_missing_page_counts_in_full():
    diff, _ = fc.compare(page((20, 20, 120, 30)), None)
    assert diff == 1.0


def test_extra_ink_lowers_precision_only():
    diff, _ = fc.compare(page((20, 20, 120, 30)), page((20, 20, 120, 30), (20, 100, 120, 110)))
    assert 0.2 < diff < 0.5


def test_word_page_larger_than_the_pdf_page_is_cut():
    diff, _ = fc.compare(page((20, 20, 120, 30)), page((20, 20, 120, 30), (20, 320, 120, 330), size=(250, 400)))
    assert diff == 0.0


def box(page, x0, y0):
    return SimpleNamespace(page=page, x0=x0, y0=y0, x1=x0 + 50, y1=y0 + 10)


def els(*xs):
    return SimpleNamespace(els=[SimpleNamespace(id=i, kind=k, status=s, boxes=list(b)) for i, (k, s, *b) in enumerate(xs)])


def test_places_compare_first_boxes_of_text_elements():
    a = els(("paragraph", "mapped", box(1, 72, 100)), ("heading", "mapped", box(1, 72, 200)), ("paragraph", "mapped", box(2, 72, 100)),
            ("math", "mapped", box(1, 90, 100)), ("paragraph", "partial", box(1, 72, 300)))
    b = els(("paragraph", "mapped", box(1, 73, 102)), ("heading", "mapped", box(1, 72, 230)), ("paragraph", "missing"),
            ("math", "mapped", box(1, 0, 0)), ("paragraph", "mapped", box(1, 72, 300)))
    r = fc.places(a, b)
    assert r["elements"] == 3
    assert r["left aligned"] == pytest.approx(200 / 3)
    assert r["same page"] == pytest.approx(200 / 3)
    assert r["in place"] == pytest.approx(100 / 3)
    assert r["median dy"] == 16


def test_looks_compare_sizes_and_line_counts():
    def e(i, kind, size, *bs, status="mapped"):
        return SimpleNamespace(id=i, kind=kind, status=status, size=size, boxes=list(bs))

    def b(y0, y1):
        return SimpleNamespace(page=1, x0=72, y0=y0, x1=300, y1=y1)

    lay = SimpleNamespace(size=10.0, leading=12.0)
    a = SimpleNamespace(lay=lay, els=[e(0, "paragraph", 10.0, b(100, 146)), e(1, "heading", 14.4, b(200, 214.4)),
                                      e(2, "paragraph", 10.0, b(300, 334), b(50, 60)), e(3, "math", 10.0, b(1, 2))])
    w = SimpleNamespace(lay=lay, els=[e(0, "paragraph", 10.0, b(90, 136.5)), e(1, "heading", 12.0, b(200, 212)),
                                      e(2, "paragraph", 10.0, b(300, 358)), e(3, "math", 11.0, b(1, 2))])
    r = fc.looks(a, w)
    assert r["same size"] == pytest.approx(200 / 3)
    assert r["same lines"] == pytest.approx(200 / 3)


def test_regions_separate_title_body_floats_and_footnotes():
    def e(i, kind, *bs, parent=-1, status="mapped"):
        return SimpleNamespace(id=i, kind=kind, parent=parent, status=status, boxes=list(bs))

    def b(page, x0, y0, y1):
        return SimpleNamespace(page=page, x0=x0, y0=y0, x1=x0 + 100, y1=y1)

    lay = SimpleNamespace(height=800)
    a = SimpleNamespace(lay=lay, els=[e(0, "title", b(1, 200, 100, 117)), e(1, "author", b(1, 220, 130, 160)),
                                      e(2, "heading", b(1, 72, 200, 212)), e(3, "paragraph", b(1, 72, 220, 260)),
                                      e(4, "figure", b(1, 72, 300, 400)), e(5, "table", b(2, 72, 72, 150)),
                                      e(6, "footnote", b(1, 72, 740, 750), parent=3), e(7, "footnote", b(1, 72, 755, 765))])
    w = SimpleNamespace(lay=lay, els=[e(0, "title", b(1, 200, 80, 97)), e(1, "author", b(1, 220, 105, 150)),
                                      e(2, "heading", b(1, 72, 170, 182)), e(3, "paragraph", b(1, 72, 192, 232)),
                                      e(4, "figure", b(1, 72, 310, 410)), e(5, "table", b(1, 300, 400, 480)),
                                      e(6, "footnote", b(1, 72, 700, 710)), e(7, "footnote", b(2, 72, 100, 110))])
    r = fc.regions(a, w)
    assert r["title top"] == -20 and (r["title height"], r["title height docx"]) == (60, 70)
    assert r["body dy"] == -29
    assert (r["floats"], r["floats in place"]) == (2, 50)
    assert (r["footnotes"], r["footnotes at foot"]) == (2, 50)
    assert "| x | -20.0 pt | 60.0/70.0 pt | -29.0 pt | 50.0% of 2 | 50.0% of 2 |" in fc.parts([{"name": "x", **r}])


def test_floats_on_the_pdf_page_and_column():
    def e(i, kind, *bs, status="mapped"):
        return SimpleNamespace(id=i, kind=kind, name=f"{kind} {i}", parent=-1, status=status, boxes=list(bs))

    def b(page, x0, y0, w=200):
        return SimpleNamespace(page=page, x0=x0, y0=y0, x1=x0 + w, y1=y0 + 50)

    lay = SimpleNamespace(columns=2, left=50, text_width=500, column_width=240)
    a = SimpleNamespace(lay=lay, els=[e(0, "figure", b(1, 60, 100)), e(1, "table", b(1, 320, 100)), e(2, "table", b(2, 60, 80, 480)),
                                      e(3, "paragraph", b(1, 60, 300))])
    w = SimpleNamespace(lay=lay, els=[e(0, "figure", b(1, 60, 400)), e(1, "table", b(1, 60, 100)), e(2, "table", status="missing"),
                                      e(3, "paragraph", b(1, 60, 300))])
    r = fc.placed(a, w)
    assert r["floats on page"] == pytest.approx(200 / 3) and r["floats in column"] == pytest.approx(100 / 3)
    assert r["float places"] == [["figure 0", 1, 1, 100, 1, 1, 400], ["table 1", 1, 2, 100, 1, 1, 100], ["table 2", 2, 3, 80, None, None, None]]
    t = fc.floating([{"name": "x", "floats": 3, "floats in place": 0.0, "float overlaps": 1, **r}])
    assert "| x | 3 | 66.7% | 33.3% | 0.0% | 1 |" in t and "| x | table 2 | 2, both, 80 pt | not found |" in t
    assert fc.placed(SimpleNamespace(lay=SimpleNamespace(columns=1), els=[]), w)["floats on page"] is None


def test_float_overlaps_count_glyphs_of_other_elements_inside_a_float():
    g = lambda x, y: SimpleNamespace(x0=x, y0=y, x1=x + 5, y1=y + 8)
    box = SimpleNamespace(page=1, x0=100, y0=100, x1=300, y1=200)
    els = [SimpleNamespace(id=0, kind="table", parent=-1, status="mapped", boxes=[box]),
           SimpleNamespace(id=1, kind="cell", parent=0, status="mapped", boxes=[]),
           SimpleNamespace(id=2, kind="paragraph", parent=-1, status="mapped", boxes=[]),
           SimpleNamespace(id=3, kind="figure", parent=-1, status="mapped", boxes=[SimpleNamespace(page=1, x0=100, y0=300, x1=300, y1=400)])]
    line = SimpleNamespace(page=1)
    b = SimpleNamespace(els=els, gl=[g(120, 120), g(150, 150), g(150, 250)], owner=[1, 2, 2], line_of=lambda i: line)
    assert fc.overlaps(b) == {"float overlaps": 1}
    b.owner = [1, 1, 2]
    assert fc.overlaps(b) == {"float overlaps": 0}


def test_against_a_baseline_paper_by_paper():
    old = {"name": "x", "pages": 2, "pages docx": 3, **{k: 50.0 for k in fc.MAIN}}
    new = {"name": "x", "pages": 2, "pages docx": 2, **{k: 40.0 for k in fc.MAIN}}
    t = fc.against([new, {"name": "y"}], [old])
    assert "| x | 2/3 → 2/2 | 50.0 → 40.0% |" in t and "| mean | | 50.0 → 40.0% |" in t and "| y |" not in t


def test_word_heads_and_feet_leave_the_body_and_are_compared():
    def g(t, x, w=5):
        return SimpleNamespace(text=t, x0=x, x1=x + w, size=10)

    def ln(page, y, *gs, region="body"):
        return SimpleNamespace(page=page, y=y, region=region, glyphs=list(gs), spans=[])

    lay = SimpleNamespace(top=72, text_height=600)
    word = [ln(1, 60, g("J", 72), g("1", 530)), ln(1, 300, g("x", 72)), ln(1, 700, g("1", 303)), ln(2, 60, g("2", 400))]
    fc.furnish([word[:3], word[3:]], lay)
    assert [x.region for x in word] == ["head", "body", "foot", "head"]
    tex = [ln(1, 61, g("J", 73), g("1", 540), region="head"), ln(1, 701, g("1", 303), region="foot"), ln(2, 60, g("2", 530), region="head")]
    r = fc.furnished(SimpleNamespace(lines=tex), SimpleNamespace(lines=word))
    assert r["furniture"] == 4 and r["furniture in place"] == 50.0
    right = [ln(3, 60, g("Head", 380, 160), region="head")]
    r = fc.furnished(SimpleNamespace(lines=right), SimpleNamespace(lines=[ln(3, 61, g("Head", 375, 165), region="head")]))
    assert r["furniture in place"] == 100.0


def test_same_line_text_counts_whole_lines():
    def ln(t, region="body"):
        return SimpleNamespace(text=t, region=region)

    tex = SimpleNamespace(lines=[ln("one two three four"), ln("five six seven eight"), ln("ﬁne words only here"), ln("1"), ln("x y z", "foot")])
    word = SimpleNamespace(lines=[ln("one two three four"), ln("five six seven"), ln("eight"), ln("fine words only here")])
    assert fc.lined(tex, word)["same line text"] == 200 / 3
    rows = [{"name": "p", "pages": 1, "pages docx": 1, **{k: 50.0 for k in fc.MAIN}}]
    old = [{k: v for k, v in rows[0].items() if k != "same line text"}]
    assert "– → 50.0%" in fc.against(rows, old)


def test_heights_of_maths_paragraphs_and_equations():
    def e(i, kind, h, parent=-1, status="mapped"):
        return SimpleNamespace(id=i, kind=kind, parent=parent, status=status, boxes=[SimpleNamespace(page=1, x0=72, y0=100, x1=300, y1=100 + h)] if h else [])

    lay = SimpleNamespace(leading=12.0)
    tex = SimpleNamespace(lay=lay, els=[e(0, "paragraph", 36), e(1, "math", 10, 0), e(2, "paragraph", 24), e(3, "equation", 20), e(4, "equation", 30)])
    word = SimpleNamespace(els=[e(0, "paragraph", 40), e(1, "math", 10, 0), e(2, "paragraph", 24), e(3, "equation", 60), e(4, "equation", 0, status="missing")])
    r = fc.heights(tex, word)
    assert (r["maths paragraphs"], r["maths paragraphs same height"], r["maths paragraphs extra height"]) == (1, 100.0, 4.0)
    assert (r["equations"], r["equations same height"], r["equations extra height"]) == (2, 0.0, 40.0)
    m = SimpleNamespace(lay=lay, els=tex.els, free={0}, breaks=lambda: None, locked=lambda i: True)
    assert fc.locked(m)["paragraphs locked"] == 50.0
    assert "100.0% of 1" in fc.maths([{"name": "p", **r, "paragraphs locked": 50.0}])
