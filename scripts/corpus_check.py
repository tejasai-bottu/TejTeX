import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
import zipfile
from collections import Counter
from pathlib import Path

from tejtex import pdftext, synctex
from tejtex.build import read_log
from tejtex.cli import main
from tejtex.layout import read

ROOT = Path(__file__).resolve().parent.parent / "corpus"
WORD = re.compile(r"[A-Za-z]{6,}")
MODES = {"pdflatex": "-pdf", "xelatex": "-pdfxe", "lualatex": "-pdflua"}
TEX = shutil.which("pdflatex")
TOTEXT = (TEX and shutil.which("pdftotext", path=str(Path(TEX).parent))) or "pdftotext"


def kpse(name):
    r = subprocess.run(["kpsewhich", name], capture_output=True, text=True)
    return r.stdout.strip()


def source(p):
    if "file" in p:
        return ROOT / p["file"]
    r = subprocess.run(["kpsewhich", "-var-value=TEXMFDIST"], capture_output=True, text=True)
    f = Path(r.stdout.strip()) / "doc" / p["dist"]
    return f if f.is_file() else None


def missing(p):
    return [n for n in p["needs"] if not kpse(n)]


def squeeze(s):
    s = unicodedata.normalize("NFKC", s)
    return "".join(c for c in s if not c.isspace())


def pixels(pdf, folder):
    folder.mkdir()
    subprocess.run(["pdftoppm", "-r", "72", "-png", str(pdf), str(folder / "p")], capture_output=True)
    return [f.read_bytes() for f in sorted(folder.iterdir())]


def hashes(folder):
    return {f.name: f.read_bytes() for f in folder.iterdir() if f.suffix in (".tex", ".bib", ".cls", ".sty", ".bst")}


def measure(p):
    row = {"name": p["name"], "class": p["class"], "engine": p["engine"]}
    src = source(p)
    lack = missing(p)
    if src is None or lack:
        row["status"] = "not installed: " + ", ".join(lack or [p.get("dist", "")])
        return row
    with tempfile.TemporaryDirectory() as t:
        a = Path(t) / "plain"
        b = Path(t) / "tejtex"
        shutil.copytree(src.parent, a)
        shutil.copytree(src.parent, b)
        tex = b / src.name
        before = hashes(b)
        start = time.time()
        mp = Path(t) / "map.json"
        code = main(["build", str(tex), "--engine", p["engine"], "-q", "--map", str(mp)])
        row["seconds"] = round(time.time() - start, 1)
        if code != 0:
            row["status"] = f"build failed (exit {code})"
            return row
        row["status"] = "ok"
        after = hashes(b)
        pdf = tex.with_suffix(".pdf")
        subprocess.run(["latexmk", MODES[p["engine"]], "-interaction=nonstopmode", src.name], cwd=a, capture_output=True)
        row["sources unchanged"] = all(after[k] == v for k, v in before.items()) and set(after) == set(hashes(a))
        row["pdf same as plain latexmk"] = pixels(pdf, Path(t) / "pb") == pixels(a / pdf.name, Path(t) / "pa") != []
        lay = read(read_log(tex, pdf), pdf)
        pages = pdftext.read(pdf, lay)
        row["pages"] = len(pages)
        row["columns"] = ",".join(str(c) for c in sorted({pg.columns for pg in lay.pages}))
        row["layout"] = lay.measured
        body = [x for pg in pages for x in pg if x.region == "body"]
        mine = squeeze("".join(x.text for pg in pages for x in pg)).replace("�", "")
        ref = squeeze(subprocess.run([TOTEXT, "-raw", "-enc", "UTF-8", str(pdf), "-"], capture_output=True).stdout.decode("utf-8", "replace"))
        same = sum((Counter(mine) & Counter(ref)).values())
        row["text"] = f"{100 * same / max(len(mine), 1):.1f}%"
        row["lines"] = len(body)
        sync = synctex.read(pdf, tex.parent)
        row["synctex"] = "complete" if sync.complete else ("partial" if sync.ok else "none")
        known = {}
        for r in sync.recs:
            if r.kind == "(":
                known.setdefault(r.page, []).append(r.y)
        on = sum(any(abs(y - x.y) <= 0.6 for y in known.get(x.page, [])) for x in body)
        row["lines on a SyncTeX box"] = f"{100 * on / max(len(body), 1):.1f}%"
        text = tex.read_text("utf-8", "replace").splitlines()
        in_src = Counter(w for s in text for w in WORD.findall(s.split("%")[0]))
        in_pdf = Counter(w for x in body for w in WORD.findall(x.text))
        exact = near = total = 0
        for n, s in enumerate(text, 1):
            for w in WORD.findall(s.split("%")[0]):
                if in_src[w] != 1 or in_pdf[w] != 1:
                    continue
                x = next(x for x in body if w in WORD.findall(x.text))
                total += 1
                hits = [m for m in (n, n - 1, n + 1) if any(s.page == x.page and abs(s.base - x.y) <= 0.6 and s.x0 <= x.x1 + 1 and s.x1 >= x.x0 - 1 for s in sync.spots(tex, m))]
                exact += n in hits
                near += bool(hits) and n not in hits
        row["words on their source line"] = f"{exact}+{near}/{total}"
        if mp.is_file():
            m = json.loads(mp.read_text(encoding="utf-8"))
            es = [e for e in m["elements"] if e["status"] != "empty"]
            c = Counter(e["status"] for e in es)
            row["elements"] = len(es)
            row["mapped"] = f"{100 * c['mapped'] / max(len(es), 1):.1f}%"
            row["partial"] = c["partial"]
            row["missing"] = c["missing"]
            row["high confidence"] = f"{100 * sum(e['confidence'] == 'high' for e in es) / max(len(es), 1):.1f}%"
            row["text differs"] = sum(e["same"] == "no" for e in es)
            row["text attributed"] = f"{100 * m['claimed'] / max(m['glyphs'], 1):.1f}%"
        else:
            row["elements"] = "map failed"
        with zipfile.ZipFile(tex.with_suffix(".docx")) as z:
            xml = z.read("word/document.xml").decode("utf-8")
        row["docx placeholders"] = xml.count("[TejTeX:") + xml.count("[image:")
    return row


COLS = ["name", "class", "engine", "status", "pages", "columns", "sources unchanged", "pdf same as plain latexmk", "layout", "text", "synctex", "lines on a SyncTeX box", "words on their source line", "elements", "mapped", "partial", "missing", "high confidence", "text differs", "text attributed", "docx placeholders", "seconds"]


def table(rows):
    out = ["| " + " | ".join(COLS) + " |", "|" + "---|" * len(COLS)]
    for r in rows:
        out.append("| " + " | ".join(str(r.get(c, "")) for c in COLS) + " |")
    return "\n".join(out)


if __name__ == "__main__":
    args = sys.argv[1:]
    papers = json.loads((ROOT / "papers.json").read_text())
    names = [a for a in args if not a.startswith("--")]
    rows = [measure(p) for p in papers if not names or p["name"] in names]
    print(table(rows))
    if "--write" in args:
        ver = subprocess.run(["pdflatex", "--version"], capture_output=True, text=True).stdout.splitlines()[0]
        head = f"# Corpus status\n\nWritten by `scripts/corpus_check.py --write` on {time.strftime('%Y-%m-%d')} with {ver} on {sys.platform}.\n\n"
        (ROOT / "STATUS.md").write_text(head + table(rows) + "\n", encoding="utf-8")
    sys.exit(0 if all(r["status"] == "ok" or r["status"].startswith("not installed") for r in rows) else 1)
