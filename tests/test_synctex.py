import gzip
import os
import shutil
import time
from pathlib import Path

import pytest

from tejtex import build, pdftext, synctex
from tejtex.cli import main
from tejtex.config import Config
from tejtex.errors import Exit
from tejtex.layout import read as read_layout

SP = 65781.76
DATA = Path(__file__).parent / "data" / "sync"
HEAD = "SyncTeX Version:1\nInput:1:{main}\nInput:2:/usr/share/texmf/article.cls\nOutput:pdf\nMagnification:1000\nUnit:1\nX Offset:0\nY Offset:0\nContent:\n"
PAGE = """!10
{1
[1,9:6578176,65781760:32890880,59203584,0
(1,9:6578176,13156352:32890880,657818,131564
x1,9:7893811,13156352
k1,6:8551629,13156352:657818
x1,6:13156352,13156352
g1,7:13814170,13156352
x1,7:19734528,13156352
$1,7:19734528,13156352
(1,7:19734528,12498534:657818,328909,0
x1,7:20392346,12498534
)
$1,7:21050163,13156352
k1,9:39469056,13156352:6578176
)
(1,12:6578176,19734528:32890880,1315635,657818
h1,12:6578176,19734528:1315635,657818,0
r1,12:9209446,19734528:657818,657818,131564
)
]
!20
}1
"""
TAIL = "Postamble:\nCount:20\n!30\nPost scriptum:\n"


def make(tmp_path, text, name="main.synctex.gz", head=HEAD):
    src = tmp_path / "main.tex"
    src.write_text("x\n")
    pdf = tmp_path / "main.pdf"
    pdf.write_bytes(b"%PDF")
    data = (head.replace("{main}", str(tmp_path / "." / "main.tex")) + text).encode()
    f = tmp_path / name
    f.write_bytes(gzip.compress(data) if name.endswith(".gz") else data)
    return src, pdf, f


def test_read(tmp_path):
    src, pdf, f = make(tmp_path, PAGE + TAIL)
    s = synctex.read(pdf, tmp_path)
    assert (s.ok, s.complete, s.why, s.pages) == (True, True, "", 1)
    assert s.tags(src) == {1}
    assert s.lines(src) == [6, 7, 9, 12]
    assert len(s.recs) == 15
    r = s.recs[1]
    assert (r.kind, r.page, r.line, r.x, r.y, r.w, r.h, r.d) == ("(", 1, 9, 100.0, 200.0, 500.0, 10.0, 2.0)
    assert (s.recs[0].up, s.recs[1].up, s.recs[2].up, s.recs[9].up) == (-1, 0, 1, 8)
    assert (s.recs[0].end, s.recs[1].end, s.recs[8].end) == (15, 12, 10)


def test_first_word_takes_the_line_of_the_text_after_it(tmp_path):
    src, pdf, f = make(tmp_path, PAGE + TAIL)
    s = synctex.read(pdf, tmp_path)
    assert s.recs[2].line == 6
    (a,) = s.spots(src, 6)
    assert (a.page, a.x0, a.x1, a.y0, a.y1, a.base, a.kind) == (1, 120.0, 200.0, 190.0, 202.0, 200.0, "x")


def test_spots_per_line_box(tmp_path):
    src, pdf, f = make(tmp_path, PAGE + TAIL)
    s = synctex.read(pdf, tmp_path)
    got = [(a.x0, a.x1, a.base, a.kind) for a in s.spots(src, 7)]
    assert got == [(310.0, 310.0, 190.0, "x"), (300.0, 320.0, 200.0, "x")]
    assert [(a.x0, a.x1, a.kind) for a in s.spots(src, 9)] == [(600.0, 600.0, "k")]
    assert [(a.x0, a.x1, a.base) for a in s.spots(src, 12)] == [(100.0, 150.0, 300.0)]
    assert s.spots(src, 99) == []
    assert s.spots(tmp_path / "other.tex", 7) == []


def test_boxes_largest_first_and_vbox_from_its_content(tmp_path):
    src, pdf, f = make(tmp_path, PAGE + TAIL)
    s = synctex.read(pdf, tmp_path)
    a, b = s.boxes(src, 9)
    assert (a.kind, a.x0, a.y0, a.x1, a.y1) == ("[", 100.0, 185.0, 600.0, 310.0)
    assert (b.kind, b.x0, b.y0, b.x1, b.y1, b.base) == ("(", 100.0, 190.0, 600.0, 202.0, 200.0)
    assert [(x.kind, x.x0, x.x1) for x in s.boxes(src, 12)] == [("(", 100.0, 600.0), ("h", 100.0, 120.0)]


def test_maths(tmp_path):
    src, pdf, f = make(tmp_path, PAGE + TAIL)
    (m,) = synctex.read(pdf, tmp_path).maths()
    assert (m.page, m.x0, m.x1, m.base, m.y0, m.y1, m.line) == (1, 300.0, 320.0, 200.0, 190.0, 202.0, 7)


def test_xdv_offsets_and_magnification(tmp_path):
    head = HEAD.replace("X Offset:0", "X Offset:4736287").replace("Y Offset:0", "Y Offset:4736287").replace("Magnification:1000", "Magnification:2000")
    src, pdf, f = make(tmp_path, PAGE + TAIL, head=head)
    r = synctex.read(pdf, tmp_path).recs[1]
    assert (r.x, r.y, r.w) == (272.0, 472.0, 1000.0)


def test_plain_file_and_column_field(tmp_path):
    text = PAGE.replace("x1,6:13156352", "x1,6,14:13156352")
    src, pdf, f = make(tmp_path, text + TAIL, "main.synctex")
    s = synctex.read(pdf, tmp_path)
    assert s.ok and len(s.recs) == 15 and s.recs[4].line == 6


def test_relative_input_path(tmp_path):
    src, pdf, f = make(tmp_path, PAGE + TAIL, head=HEAD.replace("{main}", "./main.tex"))
    assert synctex.read(pdf, tmp_path).tags(src) == {1}
    assert synctex.read(pdf, tmp_path / "elsewhere").tags(src) == set()


def test_forms_and_unknown_records_are_skipped(tmp_path):
    text = PAGE.replace("!20\n", "<3\n(1,5:0,0:1,1,1\n)\n>\nf3:1,2\nnonsense\n!20\n")
    src, pdf, f = make(tmp_path, text + TAIL)
    s = synctex.read(pdf, tmp_path)
    assert s.ok and len(s.recs) == 15 and s.lines(src) == [6, 7, 9, 12]


def test_missing_file(tmp_path, caplog):
    pdf = tmp_path / "main.pdf"
    pdf.write_bytes(b"%PDF")
    s = synctex.read(pdf, tmp_path)
    assert (s.ok, s.recs, s.why) == (False, [], "no SyncTeX file from this build")
    assert s.spots(tmp_path / "main.tex", 1) == [] and s.boxes(tmp_path / "main.tex", 1) == [] and s.maths() == []
    assert caplog.text == ""


def test_stale_file_is_not_used(tmp_path):
    src, pdf, f = make(tmp_path, PAGE + TAIL)
    old = time.time() - 600
    os.utime(f, (old, old))
    assert synctex.find(pdf) is None
    assert not synctex.read(pdf, tmp_path).ok


def test_truncated_gzip_keeps_finished_pages(tmp_path, caplog):
    caplog.set_level("WARNING", logger="tejtex")
    two = PAGE + PAGE.replace("{1\n", "{2\n").replace("}1\n", "}2\n") * 40
    src, pdf, f = make(tmp_path, two + TAIL)
    f.write_bytes(f.read_bytes()[:-40])
    s = synctex.read(pdf, tmp_path)
    assert s.ok and not s.complete
    assert s.pages >= 1 and len(s.recs) % 15 == 0
    assert "damaged" in caplog.text


def test_cut_off_in_a_page(tmp_path, caplog):
    caplog.set_level("WARNING", logger="tejtex")
    text = PAGE + "{2\n[1,9:6578176,65781760:32890880,59203584,0\n(1,9:6578176,13156352:32890880,657818,131564\nx1,9:78938"
    src, pdf, f = make(tmp_path, text)
    s = synctex.read(pdf, tmp_path)
    assert (s.ok, s.complete, s.pages, len(s.recs)) == (True, False, 1, 15)
    assert "incomplete; 1 pages were read" in caplog.text


@pytest.mark.parametrize("data", [b"", b"not gzip at all", gzip.compress(b"garbage\n\x00\xff" * 50), gzip.compress(HEAD.encode()), gzip.compress((HEAD + "{x\n(1,2:3\n)))\n]\n}\n").encode())])
def test_bad_files_never_raise(tmp_path, data, caplog):
    caplog.set_level("WARNING", logger="tejtex")
    pdf = tmp_path / "main.pdf"
    pdf.write_bytes(b"%PDF")
    (tmp_path / "main.synctex.gz").write_bytes(data)
    s = synctex.read(pdf, tmp_path)
    assert not s.ok and s.recs == [] and s.why
    assert "SyncTeX" in caplog.text


def test_build_asks_for_synctex_only_with_the_probe():
    src = Path("doc.tex")
    assert "-synctex=1" in build.command(src, Config(engine="pdflatex"))
    assert "-synctex=1" not in build.command(src, Config(engine="pdflatex"), probe=False, force=True)


ENGINES = ["pdflatex", "xelatex", "lualatex"]


@pytest.fixture(scope="module", params=ENGINES)
def built(request, tmp_path_factory, real_latexmk, real_pandoc, skipper_session):
    eng = request.param
    if not shutil.which(eng):
        skipper_session(f"{eng} is not on PATH")
    d = tmp_path_factory.mktemp(eng)
    shutil.copy(DATA / "main.tex", d)
    shutil.copy(DATA / "plot.png", d)
    src = d / "main.tex"
    before = src.read_bytes()
    assert main(["build", str(src), "--engine", eng, "-q"]) == Exit.OK
    assert src.read_bytes() == before
    pdf = d / "main.pdf"
    lay = read_layout(build.read_log(src, pdf), pdf)
    return eng, src, synctex.read(pdf, d), pdftext.read(pdf, lay), lay


def line_of(src, text, nth=1):
    n = 0
    for i, t in enumerate(src.read_text().splitlines(), 1):
        if text in t:
            n += 1
            if n == nth:
                return i
    raise AssertionError(text)


def where(pages, word):
    for p in pages:
        for x in p:
            if word in x.text.replace(" ", ""):
                return x
    raise AssertionError(word)


def hit(sync, src, n, x):
    return [a for a in sync.spots(src, n) if a.page == x.page and abs(a.base - x.y) <= 0.6 and a.x0 <= x.x1 + 1 and a.x1 >= x.x0 - 1]


def test_real_file_is_complete(built):
    eng, src, sync, pages, lay = built
    assert sync.ok and sync.complete and sync.why == ""
    assert sync.pages == len(pages) == 2
    assert sync.tags(src)


@pytest.mark.parametrize("word,text", [
    ("MARKSEC", "MARKSEC"), ("MARKPARA", "MARKPARA"), ("MARKEND", "MARKEND"), ("MARKINLINE", "MARKINLINE"),
    ("MARKFOOT", "MARKFOOT"), ("MARKFIG", "MARKFIG"), ("MARKCELLA", "MARKCELLA"), ("MARKCELLC", "MARKCELLC"),
    ("MARKTAB", "MARKTAB"), ("MARKLAST", "MARKLAST"), ("MARKCOLTWO", "MARKCOLTWO"), ("MARKPAGETWO", "MARKPAGETWO"),
])
def test_real_source_line_is_where_its_text_is(built, word, text):
    eng, src, sync, pages, lay = built
    x = where(pages, word)
    assert hit(sync, src, line_of(src, text), x), (eng, word, x.page, x.y, sync.spots(src, line_of(src, text)))


def test_real_text_is_not_mapped_to_other_lines(built):
    eng, src, sync, pages, lay = built
    x = where(pages, "MARKLAST")
    for other in ("MARKSEC", "MARKFIG", "MARKCELLA", "MARKPAGETWO"):
        assert not hit(sync, src, line_of(src, other), x)


def test_real_column_and_page(built):
    eng, src, sync, pages, lay = built
    (a,) = [s for s in sync.spots(src, line_of(src, "MARKCOLTWO")) if s.kind == "x" or eng == "xelatex"][:1]
    assert a.page == 1 and a.x0 >= lay.left + lay.column_width + lay.column_sep - 0.5
    b = sync.spots(src, line_of(src, "MARKPAGETWO"))
    assert b and all(s.page == 2 for s in b)
    assert all(s.x1 <= lay.left + lay.column_width + 0.5 for s in sync.spots(src, line_of(src, "MARKPARA")))


def test_real_footnote_has_two_places(built):
    eng, src, sync, pages, lay = built
    n = line_of(src, "MARKFOOT")
    body = where(pages, "MARKINLINE")
    foot = where(pages, "MARKFOOT")
    assert foot.y > body.y + 100
    assert hit(sync, src, n, body) and hit(sync, src, n, foot)


def test_real_equation_box(built):
    eng, src, sync, pages, lay = built
    box = sync.boxes(src, line_of(src, "\\end{equation}"))[0]
    inside = [x for x in pages[0] if box.y0 - 1 <= x.y <= box.y1 + 1 and x.x0 >= box.x0 - 1 and x.x1 <= box.x1 + 1]
    text = "".join(x.text for x in sorted(inside, key=lambda x: x.x0)).replace(" ", "")
    for part in ("E=mc2+", "(1)", "a1", "b"):
        assert part in text, (eng, text)
    assert 15 < box.y1 - box.y0 < 25
    main_line = where(pages, "E=mc")
    assert abs(box.base - main_line.y) <= 0.6


def test_real_align_rows(built):
    eng, src, sync, pages, lay = built
    rows = [b for b in sync.boxes(src, line_of(src, "\\end{align}")) if b.kind == "(" and b.x1 - b.x0 > lay.column_width - 1]
    bases = sorted({round(b.base) for b in rows})
    assert len(bases) == 2
    assert abs(bases[0] - where(pages, "x=y+z").y) <= 1
    assert abs(bases[1] - where(pages, "(3)").y) <= 1


def test_real_image_line_and_float(built):
    eng, src, sync, pages, lay = built
    tall = [b for b in sync.boxes(src, line_of(src, "\\includegraphics")) if abs((b.y1 - b.y0) - 56.693) <= 0.3]
    assert tall
    fl = sync.boxes(src, line_of(src, "\\end{figure}"))[0]
    cap = where(pages, "MARKFIG")
    assert fl.kind == "[" and fl.y0 <= tall[0].y0 + 0.1 and fl.y1 >= cap.y
    assert abs((fl.x1 - fl.x0) - lay.column_width) <= 0.5


def test_real_table_rows_and_cells_are_separate(built):
    eng, src, sync, pages, lay = built
    na, nc = line_of(src, "MARKCELLA"), line_of(src, "MARKCELLC")
    ra, rc = where(pages, "MARKCELLA"), where(pages, "MARKCELLC")
    a = sync.boxes(src, na)[0]
    c = sync.boxes(src, nc)[0]
    assert abs(a.base - ra.y) <= 0.6 and abs(c.base - rc.y) <= 0.6
    assert c.base > a.base + 5
    assert abs(a.x0 - c.x0) <= 0.1 and abs(a.x1 - c.x1) <= 0.1
    assert a.x0 <= ra.x0 and ra.x0 < a.x1 < ra.x1
    second = [s for s in sync.spots(src, na) if abs(s.base - ra.y) <= 0.6 and s.x0 >= a.x1]
    assert second and all(s.x1 <= ra.x1 + 0.5 for s in second)
    assert not [s for s in sync.spots(src, na) if abs(s.base - rc.y) <= 0.6]


def test_real_tikz_box(built):
    eng, src, sync, pages, lay = built
    box = sync.boxes(src, line_of(src, "\\end{tikzpicture}"))[0]
    assert abs((box.y1 - box.y0) - 28.745) <= 0.3
    node = where(pages, "MARKTIKZ")
    assert box.y0 <= node.y <= box.y1 and box.x0 <= node.x0 and node.x1 <= box.x1 + 0.5
    assert 56 <= box.x1 - box.x0 <= 64


def test_real_inline_math(built):
    eng, src, sync, pages, lay = built
    x = where(pages, "MARKINLINE")
    got = [m for m in sync.maths() if m.page == 1 and abs(m.base - x.y) <= 0.6 and m.x1 - m.x0 > 40]
    assert len(got) == 1
    assert x.x0 < got[0].x0 < got[0].x1 < x.x1
    if eng != "lualatex":
        assert got[0].line == line_of(src, "MARKINLINE")
