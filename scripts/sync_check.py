import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

from tejtex import pdftext, synctex
from tejtex.build import read_log
from tejtex.cli import main
from tejtex.layout import read

DPI = 100
WORD = re.compile(r"[A-Za-z]{6,}")
PALETTE = [(220, 0, 0), (0, 90, 220), (0, 150, 60), (200, 120, 0), (150, 0, 150), (0, 150, 150)]


def overlay(pdf, sync, src, out):
    from PIL import Image, ImageDraw

    with tempfile.TemporaryDirectory() as t:
        subprocess.run(["pdftoppm", "-r", str(DPI), "-png", str(pdf), str(Path(t) / "p")], capture_output=True)
        k = DPI / 72
        for i, f in enumerate(sorted(Path(t).iterdir())):
            im = Image.open(f).convert("RGB")
            d = ImageDraw.Draw(im)
            for n in sync.lines(src):
                c = PALETTE[n % len(PALETTE)]
                for a in sync.spots(src, n):
                    if a.page != i + 1 or a.y1 - a.y0 > 40:
                        continue
                    d.rectangle([a.x0 * k, a.y0 * k, max(a.x1, a.x0 + 1) * k, a.y1 * k], outline=c)
                    d.text((a.x0 * k + 1, a.y0 * k - 9), str(n), fill=c)
            im.save(f"{out}-{i + 1}.png")


def check(src, eng, out):
    src = Path(src).resolve()
    with tempfile.TemporaryDirectory() as t:
        shutil.copytree(src.parent, Path(t) / "copy")
        tex = Path(t) / "copy" / src.name
        before = tex.read_bytes()
        if main(["build", str(tex), "-q"] + (["--engine", eng] if eng else [])) != 0:
            print(f"{src.name}: build failed")
            return False
        pdf = tex.with_suffix(".pdf")
        lay = read(read_log(tex, pdf), pdf)
        pages = pdftext.read(pdf, lay)
        sync = synctex.read(pdf, tex.parent)
        print(f"{src.name}: engine={lay.engine} pages={len(pages)} synctex ok={sync.ok} complete={sync.complete} records={len(sync.recs)} inputs={len(sync.inputs)} {sync.why}")
        if not sync.ok:
            return False
        known = {}
        for r in sync.recs:
            if r.kind == "(":
                known.setdefault(r.page, []).append(r.y)
        lines = [x for p in pages for x in p if x.region == "body"]
        seen = sum(any(abs(y - x.y) <= 0.6 for y in known.get(x.page, [])) for x in lines)
        print(f"  PDF text lines that sit on a SyncTeX line box: {seen}/{len(lines)} ({100 * seen / max(len(lines), 1):.1f}%)")
        text = tex.read_text("utf-8", "replace").splitlines()
        in_src = Counter(w for t in text for w in WORD.findall(t.split("%")[0]))
        in_pdf = Counter(w for x in lines for w in WORD.findall(x.text))
        exact = near = total = 0
        misses = []
        for n, t in enumerate(text, 1):
            for w in WORD.findall(t.split("%")[0]):
                if in_src[w] != 1 or in_pdf[w] != 1:
                    continue
                x = next(x for x in lines if w in WORD.findall(x.text))
                total += 1
                hits = [m for m in (n, n - 1, n + 1) if any(a.page == x.page and abs(a.base - x.y) <= 0.6 and a.x0 <= x.x1 + 1 and a.x1 >= x.x0 - 1 for a in sync.spots(tex, m))]
                if n in hits:
                    exact += 1
                elif hits:
                    near += 1
                else:
                    misses.append(f"{w}@{n}")
        print(f"  unique source words found on their own source line's place: {exact}/{total}; on a neighbouring source line: {near}; not found: {len(misses)} {misses[:12]}")
        print(f"  inline and display math ranges: {len(sync.maths())}; source lines with records: {len(sync.lines(tex))}")
        print(f"  source unchanged: {tex.read_bytes() == before}")
        if out:
            overlay(pdf, sync, tex, out)
        return total == 0 or (exact + near) >= 0.95 * total


if __name__ == "__main__":
    args = sys.argv[1:]
    eng = None
    out = None
    while args and args[0].startswith("--"):
        if args[0] == "--engine":
            eng = args[1]
        else:
            out = args[1]
        args = args[2:]
    sys.exit(0 if all([check(a, eng, out) for a in args]) else 1)
