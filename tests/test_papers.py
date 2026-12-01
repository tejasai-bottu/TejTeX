import json
import shutil
from collections import Counter
import subprocess
from pathlib import Path

import pytest

from tejtex import build, pdftext, synctex
from tejtex.cli import main
from tejtex.errors import Exit
from tejtex.layout import read

ROOT = Path(__file__).parent.parent / "corpus"
PAPERS = json.loads((ROOT / "papers.json").read_text())
ENGINES = {"pdflatex": "pdftex", "xelatex": "xetex", "lualatex": "luatex"}
KEEP = (".tex", ".bib", ".cls", ".sty", ".bst")


def kpse(*args):
    try:
        return subprocess.run(["kpsewhich", *args], capture_output=True, text=True).stdout.strip()
    except OSError:
        return ""


def source(p):
    if "file" in p:
        return ROOT / p["file"]
    f = Path(kpse("-var-value=TEXMFDIST")) / "doc" / p["dist"]
    return f if f.is_file() else None


def test_manifest():
    names = [p["name"] for p in PAPERS]
    assert len(names) == len(set(names))
    for p in PAPERS:
        assert ("file" in p) != ("dist" in p)
        assert p["engine"] in ENGINES and p["licence"] and p["origin"] and p["features"] and p["class"]
        if "file" in p:
            assert (ROOT / p["file"]).is_file()
    own = {f.parent.name for f in ROOT.glob("*/main.tex")}
    assert own == {p["name"] for p in PAPERS if "file" in p}


@pytest.mark.parametrize("p", PAPERS, ids=[p["name"] for p in PAPERS])
def test_paper(p, tmp_path, real_latexmk, real_pandoc, skipper):
    src = source(p)
    lack = [n for n in p["needs"] if not kpse(n)]
    if "dist" in p and (src is None or lack):
        pytest.skip(f"{p['name']}: sample from the TeX distribution is not installed")
    if lack or not shutil.which(p["engine"]):
        skipper(f"{p['name']} needs {', '.join(lack) or p['engine']}")
    d = tmp_path / "paper"
    shutil.copytree(src.parent, d)
    tex = d / src.name
    before = {f.name: f.read_bytes() for f in d.iterdir() if f.suffix in KEEP}
    assert main(["build", str(tex), "--engine", p["engine"], "-q", "--map", str(tmp_path / "map.json")]) == Exit.OK
    assert all((d / k).read_bytes() == v for k, v in before.items())
    pdf = tex.with_suffix(".pdf")
    assert pdf.read_bytes().startswith(b"%PDF")
    assert tex.with_suffix(".docx").is_file()
    lay = read(build.read_log(tex, pdf), pdf)
    assert lay.measured and lay.engine == ENGINES[p["engine"]] and lay.cls == p["class"]
    assert len(lay.pages) >= 1 and lay.text_width > 100
    assert abs(lay.left + lay.text_width + lay.right - lay.width) < 0.01
    pages = pdftext.read(pdf, lay)
    body = [x for pg in pages for x in pg if x.region == "body"]
    assert len(pages) == len(lay.pages) and len(body) > 10
    sync = synctex.read(pdf, d)
    assert sync.ok and sync.complete and sync.pages == len(pages)
    assert sync.lines(tex)
    known = {}
    for r in sync.recs:
        if r.kind == "(":
            known.setdefault(r.page, []).append(r.y)
    on = sum(any(abs(y - x.y) <= 0.6 for y in known.get(x.page, [])) for x in body)
    assert on >= 0.9 * len(body), (on, len(body))

    m = json.loads((tmp_path / "map.json").read_text(encoding="utf-8"))
    es = [e for e in m["elements"] if e["status"] != "empty"]
    assert es and m["synctex"] == "complete"
    for e in m["elements"]:
        assert e["status"] in ("mapped", "partial", "missing", "empty")
        assert bool(e["boxes"]) == (e["status"] in ("mapped", "partial")), e
        if e["status"] == "mapped":
            assert e["confidence"] in ("high", "medium") and e["same"] in ("yes", "no", "")
        if e["kind"] == "tikz":
            assert e["status"] != "mapped"
    assert m["claimed"] >= 0.75 * m["glyphs"]
    if "file" in p:
        drawn = {e["parent"] for e in es if e["kind"] in ("tikz", "placeholder")}
        rest = [e for e in es if e["kind"] not in ("tikz", "placeholder") and e["id"] not in drawn]
        c = Counter(e["status"] for e in rest)
        assert c["mapped"] >= 0.9 * len(rest), (p["name"], c)
    text = {"heading", "paragraph", "cell", "caption", "bib-entry", "code"}
    up = {e["id"]: e["parent"] for e in m["elements"]}

    def family(a, b):
        x = a
        while x >= 0:
            if x == b:
                return True
            x = up[x]
        return False

    leaf = [e for e in m["elements"] if e["kind"] in text and e["status"] == "mapped"]
    for i, a in enumerate(leaf):
        for b in leaf[i + 1:]:
            if family(a["id"], b["id"]) or family(b["id"], a["id"]):
                continue
            for x in a["boxes"]:
                for y in b["boxes"]:
                    if x["page"] != y["page"]:
                        continue
                    w = min(x["x1"], y["x1"]) - max(x["x0"], y["x0"])
                    h = min(x["y1"], y["y1"]) - max(x["y0"], y["y0"])
                    small = min((x["x1"] - x["x0"]) * (x["y1"] - x["y0"]), (y["x1"] - y["x0"]) * (y["y1"] - y["y0"]))
                    assert w <= 0 or h <= 0 or w * h <= 0.2 * small, (p["name"], a["name"], b["name"], x, y)
