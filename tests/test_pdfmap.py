import gzip
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tejtex import build, compiler, layout, pdfmap, pdftext, synctex, typeset
from tejtex.cli import main
from tejtex.config import Config
from tejtex.errors import Exit

DATA = Path(__file__).parent / "data" / "map"
ENGINES = ["pdflatex", "xelatex", "lualatex"]
ALL = {"title", "author", "footnote-mark", "footnote", "paragraph", "abstract", "heading", "math", "citation", "reference",
       "equation", "equation-number", "table", "caption", "cell", "figure", "image", "tikz", "list", "list-item",
       "theorem", "code", "bibliography", "bib-entry"}
WHERE = {
    "MKTITLE": "title", "MKAUTHOR": "author", "MKTHANKS": "paragraph", "MKABSTRACT": "paragraph", "MKHEAD": "heading",
    "MKPARA": "paragraph", "MKAFTERMATH": "paragraph", "MKMARKTEXT": "paragraph", "MKFOOT": "paragraph",
    "MKBEFOREEQ": "paragraph", "MKBETWEEN": "paragraph", "MKAFTEREQ": "paragraph", "MKTABCAP": "caption",
    "MKCELLA": "cell", "MKCELLB": "cell", "MKCELLC": "cell", "MKFIGCAP": "caption", "MKTIKZCAP": "caption",
    "MKITEMONE": "paragraph", "MKITEMTWO": "paragraph", "MKTHM": "paragraph", "MKCODE": "code",
    "MKSPLITSTART": "paragraph", "MKSPLITEND": "paragraph", "MKBIB": "bib-entry", "MKNODE": "tikz",
}


def copy(tmp_path, name="doc"):
    d = tmp_path / name
    shutil.copytree(DATA, d)
    return d / "main.tex"


def made(src, eng=None, out="map.json"):
    args = ["build", str(src), "-q", "--map", str(src.parent / out)] + (["--engine", eng] if eng else [])
    assert main(args) == Exit.OK
    return src.parent / out


@pytest.fixture(scope="module", params=ENGINES)
def mapped(request, tmp_path_factory, real_latexmk, real_pandoc, skipper_session):
    eng = request.param
    if not shutil.which(eng):
        skipper_session(f"{eng} is not on PATH")
    src = copy(tmp_path_factory.mktemp(eng))
    m = json.loads(made(src, eng).read_text(encoding="utf-8"))
    pdf = src.with_suffix(".pdf")
    lay = layout.read(build.read_log(src, pdf), pdf)
    lines, shapes = pdftext.read_all(pdf, lay)
    return eng, src, m, lines, shapes, lay


def by_id(m):
    return {e["id"]: e for e in m["elements"]}


def place(lines, word, end=False):
    for page in lines:
        for ln in page:
            text = "".join(g.text for g in ln.glyphs)
            k = text.rfind(word) if end else text.find(word)
            if end and k + len(word) != len(text):
                continue
            if k >= 0:
                gs = []
                pos = 0
                for g in ln.glyphs:
                    if k <= pos < k + len(word):
                        gs.append(g)
                    pos += len(g.text)
                return ln.page, min(g.x0 for g in gs), min(g.y0 for g in gs), max(g.x1 for g in gs), max(g.y1 for g in gs)
    raise AssertionError(word)


def inside(box, p):
    page, x0, y0, x1, y1 = p
    return box["page"] == page and box["x0"] - 0.6 <= x0 and x1 <= box["x1"] + 0.6 and box["y0"] - 0.6 <= y0 and y1 <= box["y1"] + 0.6


def holder(m, p, kind):
    out = [e for e in m["elements"] if e["kind"] == kind and any(inside(b, p) for b in e["boxes"])]
    return out


def test_real_every_kind_is_found(mapped):
    eng, src, m, lines, shapes, lay = mapped
    assert {e["kind"] for e in m["elements"]} == ALL
    assert m["synctex"] == "complete"
    assert m["claimed"] == m["glyphs"]


def lines_of(e):
    f, rng = e["src"].split(":")[:2]
    lo, hi = (int(x) for x in (rng.split("-") + [rng])[:2])
    return f, lo, hi


@pytest.mark.parametrize("word", sorted(WHERE))
def test_real_marker_is_inside_the_right_element(mapped, word):
    eng, src, m, lines, shapes, lay = mapped
    p = place(lines, word)
    got = holder(m, p, WHERE[word])
    assert len(got) == 1, (eng, word, [(e["id"], e["name"]) for e in got])
    e = got[0]
    if word in ("MKNODE", "MKTITLE", "MKAUTHOR", "MKTHANKS"):
        return
    line = next(i for i, t in enumerate(src.read_text().splitlines(), 1) if word in t)
    if not e["src"]:
        assert e["confidence"] != "high" and "does not contain its text" in e["note"], e
        return
    f, lo, hi = lines_of(e)
    assert f == "main.tex" and lo - 1 <= line <= hi + 1, (eng, word, e["name"], e["src"], line)


def test_real_statuses(mapped):
    eng, src, m, lines, shapes, lay = mapped
    for e in m["elements"]:
        if e["kind"] == "tikz":
            assert e["status"] == "partial" and "outer box only" in e["note"]
        elif e["kind"] == "figure" and any(c["kind"] == "tikz" for c in m["elements"] if c["parent"] == e["id"]):
            assert e["status"] == "partial"
        else:
            assert e["status"] == "mapped", (eng, e)
            if "source not given" in e["note"]:
                assert e["confidence"] == "medium" and e["name"] == "Heading References", (eng, e)
            else:
                assert e["confidence"] == "high", (eng, e)
        assert e["boxes"], e
    srcs = {e["name"].split()[0]: e for e in m["elements"] if e["kind"] in ("title", "author")}
    assert srcs["Title"]["src"] == "main.tex:5" and "typeset at main.tex:9" in srcs["Title"]["note"]
    assert srcs["Author"]["src"] == "main.tex:6"


def test_real_equation_numbers(mapped):
    eng, src, m, lines, shapes, lay = mapped
    nums = {e["expected"]: e for e in m["elements"] if e["kind"] == "equation-number"}
    assert sorted(nums) == ["(1)", "(2)", "(3)"]
    for text, e in nums.items():
        p = place(lines, text, True)
        assert inside(e["boxes"][0], p)
        eq = by_id(m)[e["parent"]]
        assert eq["kind"] == "equation" and inside(eq["boxes"][0], p)
    one = by_id(m)[nums["(1)"]["parent"]]
    assert inside(one["boxes"][0], place(lines, "a=b+"))
    for part in ("c", "d"):
        (ln,) = [x for p in lines for x in p if "".join(g.text for g in x.glyphs) == part]
        assert inside(one["boxes"][0], (ln.page, ln.x0, ln.glyphs[0].y0, ln.x1, ln.glyphs[0].y1))
    two = by_id(m)[nums["(2)"]["parent"]]
    assert two is not one and two["id"] == nums["(3)"]["parent"]
    assert not inside(one["boxes"][0], place(lines, "x=y+z"))
    assert inside(two["boxes"][0], place(lines, "x=y+z")) and inside(two["boxes"][0], place(lines, "u=v"))


def test_real_image_is_the_pdf_image(mapped):
    eng, src, m, lines, shapes, lay = mapped
    (img,) = [e for e in m["elements"] if e["kind"] == "image"]
    (frame,) = [s for p in shapes for s in p if s.kind == "image"]
    b = img["boxes"][0]
    assert (b["page"], round(b["x0"]), round(b["y0"]), round(b["x1"]), round(b["y1"])) == (frame.page, round(frame.x0), round(frame.y0), round(frame.x1), round(frame.y1))
    assert abs((b["y1"] - b["y0"]) - 56.693) < 0.5


def test_real_tikz_box_is_the_picture(mapped):
    eng, src, m, lines, shapes, lay = mapped
    (t,) = [e for e in m["elements"] if e["kind"] == "tikz"]
    b = t["boxes"][0]
    assert abs((b["y1"] - b["y0"]) - 28.745) < 0.5
    rect = [s for p in shapes for s in p if s.kind == "rect" and s.page == b["page"]]
    assert any(b["x0"] - 0.5 <= s.x0 and s.x1 <= b["x1"] + 0.5 and b["y0"] - 0.5 <= s.y0 and s.y1 <= b["y1"] + 0.5 for s in rect)


def test_real_table_box_holds_cells_rules_and_caption(mapped):
    eng, src, m, lines, shapes, lay = mapped
    (t,) = [e for e in m["elements"] if e["kind"] == "table"]
    (b,) = t["boxes"]
    for w in ("MKTABCAP", "MKCELLA", "MKCELLB", "MKCELLC"):
        assert inside(b, place(lines, w))
    rules = [s for p in shapes for s in p if s.kind == "line" and s.page == b["page"] and b["y0"] - 1 <= s.y0 <= b["y1"] + 1 and b["x0"] - 1 <= s.x0]
    assert len(rules) >= 3
    cells = [e for e in m["elements"] if e["kind"] == "cell"]
    assert len(cells) == 4 and all(len(c["boxes"]) == 1 for c in cells)
    for i, a in enumerate(cells):
        for c in cells[i + 1:]:
            x, y = a["boxes"][0], c["boxes"][0]
            assert x["x1"] <= y["x0"] or y["x1"] <= x["x0"] or x["y1"] <= y["y0"] or y["y1"] <= x["y0"]


def test_real_paragraph_in_two_columns(mapped):
    eng, src, m, lines, shapes, lay = mapped
    (p,) = [e for e in m["elements"] if e["kind"] == "paragraph" and e["expected"].startswith("MKSPLITSTART")]
    assert len(p["boxes"]) == 2
    a, b = p["boxes"]
    gutter = lay.left + lay.column_width
    assert a["x1"] <= gutter + 0.5 and b["x0"] >= gutter + lay.column_sep - 0.5
    assert inside(a, place(lines, "MKSPLITSTART")) and inside(b, place(lines, "MKSPLITEND"))


def test_real_styles_fonts_and_sizes(mapped):
    eng, src, m, lines, shapes, lay = mapped

    def one(kind, word):
        (e,) = [x for x in m["elements"] if x["kind"] == kind and x["expected"].startswith(word)]
        return e

    t, h, p, c, f = one("title", "MKTITLE"), one("heading", "MKHEAD"), one("paragraph", "MKPARA"), one("code", "MKCODE"), one("caption", "MKFIGCAP")
    assert (t["style"], h["style"], p["style"], c["style"], f["style"]) == ("Title", "Heading1", "BodyText", "SourceCode", "Caption")
    assert abs(p["size"] - lay.size) < 0.6 and t["size"] > h["size"] > p["size"]
    assert typeset.family(p["font"]) == typeset.CM and typeset.family(c["font"]) == "Consolas"
    assert typeset.BOLD.search(h["font"]) and not typeset.BOLD.search(p["font"])


def test_real_footnote_mark_and_body(mapped):
    eng, src, m, lines, shapes, lay = mapped
    marks = [e for e in m["elements"] if e["kind"] == "footnote-mark"]
    notes = [e for e in m["elements"] if e["kind"] == "footnote"]
    assert sorted(e["expected"] for e in marks) == ["*", "1"]
    one = [e for e in marks if e["expected"] == "1"][0]
    text = place(lines, "MKMARKTEXT")
    assert one["boxes"][0]["x0"] >= text[3] - 0.5 and abs(one["boxes"][0]["y1"] - text[4]) < 5
    body = [e for e in notes if e["name"] == "Footnote 1"][0]
    assert body["boxes"][0]["y0"] > text[2] + 100


def test_real_reading_order(mapped):
    eng, src, m, lines, shapes, lay = mapped
    es = {e["expected"].split()[0]: e["order"] for e in m["elements"] if e["kind"] == "paragraph"}
    eq = {e["expected"]: e["order"] for e in m["elements"] if e["kind"] == "equation-number"}
    assert es["MKPARA"] < es["Value"] < eq["(1)"] < eq["(2)"] < eq["(3)"] < es["MKSPLITSTART"]
    head = [e["order"] for e in m["elements"] if e["kind"] == "heading" and "MKHEAD" in e["expected"]][0]
    assert head < es["MKPARA"]


def test_real_sources(mapped):
    eng, src, m, lines, shapes, lay = mapped
    text = src.read_text().splitlines()
    for e in m["elements"]:
        if e["kind"] in ("paragraph", "heading", "cell", "caption", "code", "bib-entry") and e["expected"].startswith("MK") and "MKTHANKS" not in e["expected"]:
            word = e["expected"].split()[0]
            line = next(i for i, t in enumerate(text, 1) if word in t)
            if not e["src"]:
                assert e["confidence"] != "high", e
                continue
            f, lo, hi = lines_of(e)
            assert f == "main.tex" and lo - 1 <= line <= hi + 1, (eng, e["name"], e["src"], line)


def test_map_report_file(tmp_path, real_latexmk, real_pandoc):
    src = copy(tmp_path)
    md = made(src, out="map.md").read_text(encoding="utf-8")
    assert md.startswith("# Element map: main.tex")
    assert "| Kind | Elements | Mapped (high) |" in md
    assert "| # | Element | Kind | Page | Reading order | Confidence | Status | Text matches | Note | Source |" in md
    assert "outer box only" in md


def test_without_synctex(tmp_path, real_latexmk, real_pandoc):
    src = copy(tmp_path)
    made(src)
    src.with_suffix(".synctex.gz").unlink()
    cfg = Config()
    out, doc = compiler.compile_doc(src, tmp_path / "x.docx", cfg)
    pdf = src.with_suffix(".pdf")
    m = pdfmap.make(doc, pdf, layout.read(build.read_log(src, pdf), pdf), src.parent, src.parent)
    assert m.synctex == "no SyncTeX file from this build"
    for e in m.elements:
        assert e.confidence != "high", e
        if e.kind in ("heading", "paragraph", "cell", "caption", "equation", "image"):
            assert e.status == "mapped", e
        assert e.kind != "tikz" or e.status in ("partial", "missing")
    assert m.claimed > 0.95 * m.glyphs


def test_damaged_synctex(tmp_path, real_latexmk, real_pandoc, caplog):
    src = copy(tmp_path)
    made(src)
    f = src.with_suffix(".synctex.gz")
    f.write_bytes(f.read_bytes()[: len(f.read_bytes()) // 2])
    cfg = Config()
    out, doc = compiler.compile_doc(src, tmp_path / "x.docx", cfg)
    pdf = src.with_suffix(".pdf")
    m = pdfmap.make(doc, pdf, layout.read(build.read_log(src, pdf), pdf), src.parent, src.parent)
    assert m.synctex != "complete"
    assert sum(e.status == "mapped" for e in m.elements) > 0.8 * len(m.elements)


def test_map_failure_never_fails_the_build(tmp_path, real_latexmk, real_pandoc, monkeypatch, caplog):
    caplog.set_level("WARNING", logger="tejtex")
    src = copy(tmp_path)

    def boom(*a):
        raise RuntimeError("bug")

    monkeypatch.setattr(pdfmap, "make", boom)
    assert main(["build", str(src), "--map", str(tmp_path / "m.json")]) == Exit.OK
    assert "element map could not be made: RuntimeError: bug" in caplog.text
    assert src.with_suffix(".docx").is_file() and not (tmp_path / "m.json").exists()


def test_map_bad_path(tmp_path, real_latexmk, real_pandoc):
    src = copy(tmp_path)
    assert main(["build", str(src), "-q", "--map", str(tmp_path / "no" / "m.json")]) == Exit.FILE


def test_synctex_off_is_not_rebuilt(tmp_path, real_latexmk, real_pandoc):
    d = tmp_path / "off"
    d.mkdir()
    src = d / "main.tex"
    src.write_text("\\documentclass{article}\n\\synctex=0\n\\begin{document}\n\\section{A}\nHello world text.\n\\end{document}\n", encoding="utf-8")
    m = json.loads(made(src).read_text(encoding="utf-8"))
    assert m["synctex"] == "no SyncTeX file from this build"
    assert [e["status"] for e in m["elements"]] == ["mapped", "mapped"]
    log = src.with_suffix(".log")
    stamp = log.stat().st_mtime_ns
    assert main(["build", str(src), "-q"]) == Exit.OK
    assert log.stat().st_mtime_ns == stamp
    pdf = src.with_suffix(".pdf")
    assert layout.read(build.read_log(src, pdf), pdf).synctex == 0


def test_deleted_synctex_is_rebuilt_once(tmp_path, real_latexmk, real_pandoc):
    src = copy(tmp_path)
    assert main(["build", str(src), "-q"]) == Exit.OK
    f = src.with_suffix(".synctex.gz")
    f.unlink()
    assert main(["build", str(src), "-q"]) == Exit.OK
    assert f.is_file()
    log = src.with_suffix(".log")
    stamp = log.stat().st_mtime_ns
    assert main(["build", str(src), "-q"]) == Exit.OK
    assert log.stat().st_mtime_ns == stamp


def test_tokens_and_squeeze():
    assert pdfmap.tokens("The ﬁrst Word, x2 and Ünïcode") == ["the", "first", "word", "x2", "and", "ünïcode"]
    assert pdfmap.squeeze("[1, 2]") == "12"
    assert pdfmap.short("a  b\nc", 10) == "a b c"
    assert pdfmap.short("x" * 20, 10) == "x" * 9 + "…"


def test_letterspaced_heading(tmp_path, real_latexmk, real_pandoc):
    d = tmp_path / "ls"
    d.mkdir()
    src = d / "main.tex"
    src.write_text(
        "\\documentclass{article}\n\\usepackage[tracking=true]{microtype}\n\\SetTracking{encoding=*}{400}\n\\usepackage{titlesec}\n"
        "\\titleformat*{\\section}{\\large\\lsstyle}\n"
        "\\begin{document}\n\\section{Template Parameters}\nSome text follows the heading here.\n"
        "\\section{Spaced Out Title}\nMore text after the second heading.\n\\end{document}\n",
        encoding="utf-8",
    )
    m = json.loads(made(src).read_text(encoding="utf-8"))
    heads = [e for e in m["elements"] if e["kind"] == "heading"]
    assert [e["status"] for e in heads] == ["mapped", "mapped"], heads
    assert all(e["boxes"] for e in heads)
    pdf = src.with_suffix(".pdf")
    lines = pdftext.read(pdf, layout.read(build.read_log(src, pdf), pdf))
    (ln,) = [x for p in lines for x in p if "".join(g.text for g in x.glyphs).startswith("1Template")]
    gs = ln.glyphs[1:9]
    assert all(b.x0 - a.x1 > 0.12 * b.size for a, b in zip(gs, gs[1:]))


def test_run_in_heading_and_its_paragraph_do_not_overlap(tmp_path, real_latexmk, real_pandoc):
    d = tmp_path / "runin"
    d.mkdir()
    src = d / "main.tex"
    src.write_text(
        "\\documentclass{article}\n\\begin{document}\n\\paragraph{Run In Head}\n"
        + "Words of the paragraph go on after the heading and wrap over several lines. " * 4
        + "\n\\end{document}\n",
        encoding="utf-8",
    )
    m = json.loads(made(src).read_text(encoding="utf-8"))
    (h,) = [e for e in m["elements"] if e["kind"] == "heading"]
    (p,) = [e for e in m["elements"] if e["kind"] == "paragraph"]
    assert h["status"] == p["status"] == "mapped"
    assert len(h["boxes"]) == 1 and len(p["boxes"]) == 2
    a = h["boxes"][0]
    first, rest = p["boxes"]
    assert first["y0"] == a["y0"] and first["x0"] > a["x1"]
    for b in p["boxes"]:
        assert min(a["x1"], b["x1"]) <= max(a["x0"], b["x0"]) or min(a["y1"], b["y1"]) <= max(a["y0"], b["y0"])


def test_author_typed_over_several_lines_gets_their_range(tmp_path, real_latexmk, real_pandoc):
    d = tmp_path / "au"
    d.mkdir()
    src = d / "main.tex"
    src.write_text(
        "\\documentclass{article}\n\\title{Some Title Words}\n\\author{Annabel Leeward\\\\\nFancyschool Institute\\\\\n"
        "Bigtown Cityplace}\n\\begin{document}\n\\maketitle\nBody text here.\n\\end{document}\n",
        encoding="utf-8",
    )
    m = json.loads(made(src).read_text(encoding="utf-8"))
    (a,) = [e for e in m["elements"] if e["kind"] == "author"]
    assert a["status"] == "mapped" and a["confidence"] == "high", a
    assert a["src"] == "main.tex:3-5" and "typeset at main.tex:7" in a["note"], a


def test_authors_side_by_side_are_mapped_whole(tmp_path, real_latexmk, real_pandoc):
    d = tmp_path / "side"
    d.mkdir()
    src = d / "main.tex"
    src.write_text(
        "\\documentclass{article}\n\\title{Some Title Words}\\date{}\n"
        "\\author{Annabel Leeward\\\\\nFancyschool Institute\\\\\nBigtown Cityplace\n\\and\n"
        "Bartholomew Quist\\\\\nGrandlab Center\\\\\nLittleton Villageway}\n"
        "\\begin{document}\n\\maketitle\nBody text here.\n\\end{document}\n",
        encoding="utf-8",
    )
    m = json.loads(made(src).read_text(encoding="utf-8"))
    a, b = [e for e in m["elements"] if e["kind"] == "author"]
    assert a["status"] == b["status"] == "mapped", (a, b)
    assert a["same"] == b["same"] == "yes", (a, b)
    assert a["src"] == "main.tex:3-5" and b["src"] == "main.tex:7-9", (a, b)
    assert m["claimed"] == m["glyphs"]


def test_ieee_authors_side_by_side_are_mapped_whole(tmp_path, real_latexmk, real_pandoc):
    if not subprocess.run(["kpsewhich", "IEEEtran.cls"], capture_output=True, text=True).stdout.strip():
        pytest.skip("IEEEtran.cls is not installed")
    d = tmp_path / "ieee"
    d.mkdir()
    src = d / "main.tex"
    src.write_text(
        "\\documentclass[conference]{IEEEtran}\n\\begin{document}\n\\title{Bare Demo of IEEEtran.cls\\\\ for IEEE Conferences}\n"
        "\\author{\\IEEEauthorblockN{Michael Shell}\n\\IEEEauthorblockA{School of Electrical and\\\\Computer Engineering\\\\\n"
        "Georgia Institute of Technology\\\\\nAtlanta, Georgia 30332--0250\\\\\nEmail: http://www.michaelshell.org/contact.html}\n\\and\n"
        "\\IEEEauthorblockN{Homer Simpson}\n\\IEEEauthorblockA{Twentieth Century Fox\\\\\nSpringfield, USA\\\\\nEmail: homer@thesimpsons.com}\n\\and\n"
        "\\IEEEauthorblockN{James Kirk\\\\ and Montgomery Scott}\n\\IEEEauthorblockA{Starfleet Academy\\\\\n"
        "San Francisco, California 96678--2391\\\\\nTelephone: (800) 555--1212\\\\\nFax: (888) 555--1212}}\n"
        "\\maketitle\nBody text here.\n\\end{document}\n",
        encoding="utf-8",
    )
    m = json.loads(made(src).read_text(encoding="utf-8"))
    au = [e for e in m["elements"] if e["kind"] == "author"]
    assert len(au) == 3 and all(e["status"] == "mapped" and e["same"] == "yes" for e in au), au
    assert m["claimed"] == m["glyphs"]


def test_tabularx_cells_report_the_line_they_are_typed_on(tmp_path, real_latexmk, real_pandoc):
    d = tmp_path / "tx"
    d.mkdir()
    src = d / "main.tex"
    src.write_text(
        "\\documentclass{article}\n\\usepackage{tabularx}\n\\begin{document}\nSome text before the table.\n"
        "\\begin{table}[h]\n\\caption{Speeds}\n\\begin{tabularx}{\\linewidth}{lXX}\n"
        "Short & 12.4 & 3.1 \\\\\nLong & 96.1 & 13.7 \\\\\n\\end{tabularx}\n\\end{table}\n\\end{document}\n",
        encoding="utf-8",
    )
    m = json.loads(made(src).read_text(encoding="utf-8"))
    cells = {e["found"]: e for e in m["elements"] if e["kind"] == "cell"}
    assert cells["12.4"]["src"] == "main.tex:8" and cells["13.7"]["src"] == "main.tex:9"
    for e in cells.values():
        assert e["status"] == "mapped" and e["confidence"] == "high", e
        assert "typeset at main.tex:10" in e["note"], e


def test_equations_one_after_another_across_a_page_break(tmp_path, real_latexmk, real_pandoc):
    d = tmp_path / "eqs"
    d.mkdir()
    src = d / "main.tex"
    body = (
        "\\begin{equation}\nf(x) = (x+a)(x+b)\n\\end{equation}\n"
        "\\begin{equation*}\ng(x) = x^2\n\\end{equation*}\n"
        "\\begin{align}\nu &= v \\\\\nw &= z\n\\end{align}\n"
        "\\begin{eqnarray}\np &=& q \\\\\nr &=& s\n\\end{eqnarray}\n"
        "\\[\nh = k\n\\]\n"
    )
    src.write_text(
        "\\documentclass{article}\n\\usepackage{amsmath}\n\\begin{document}\n"
        + "Filler text to push the equations down the page. " * 60 + "\n\nThe equations:\n" + body + "And text after them.\n\\end{document}\n",
        encoding="utf-8",
    )
    m = json.loads(made(src).read_text(encoding="utf-8"))
    eqs = [e for e in m["elements"] if e["kind"] == "equation"]
    assert len(eqs) == 5
    assert [e["status"] for e in eqs] == ["mapped"] * 5, [(e["name"], e["note"]) for e in eqs]
    assert len({b["page"] for e in eqs for b in e["boxes"]}) == 2
    nums = [e for e in m["elements"] if e["kind"] == "equation-number"]
    assert len(nums) == 5 and [e["status"] for e in nums] == ["mapped"] * 5


def test_two_words_far_from_the_rest_of_their_element_are_dropped():
    from difflib import Match
    from types import SimpleNamespace

    atoms = [pdfmap.Atom(1, "t", ["w"] * 30, hit=[None] * 30), pdfmap.Atom(2, "t", ["v"] * 4, hit=[None] * 4)]
    who = [(0, k) for k in range(30)] + [(1, k) for k in range(4)]
    far = Match(25, 10, 2)
    near = Match(22, 530, 2)
    main = Match(0, 500, 20)
    other = Match(30, 40, 2)
    m = SimpleNamespace(tokown=[None] * 600)
    free = list(range(600))
    assert pdfmap.Mapper.alone(m, [far, main, near, other], atoms, who, free) == [main, near, other]

    one = [pdfmap.Atom(3, "t", ["x"] * 5, hit=[None] * 5)]
    who = [(0, k) for k in range(5)]
    m.tokown[400:420] = [3] * 20
    assert pdfmap.Mapper.alone(m, [Match(0, 10, 2)], one, who, free) == []
    assert pdfmap.Mapper.alone(m, [Match(0, 380, 2)], one, who, free) == [Match(0, 380, 2)]
