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
