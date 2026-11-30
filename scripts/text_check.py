import difflib
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from collections import Counter
from pathlib import Path

from tejtex import pdftext
from tejtex.build import read_log
from tejtex.cli import main
from tejtex.layout import read

COLORS = {0: (220, 0, 0), 1: (0, 90, 220), 2: (0, 150, 60)}
OTHER = {"head": (150, 0, 150), "foot": (150, 0, 150), "margin": (120, 120, 120)}
DPI = 100


def squeeze(s):
    s = unicodedata.normalize("NFKC", s)
    return "".join(c for c in s if not c.isspace())


def overlay(pdf, pages, out):
    from PIL import Image, ImageDraw

    with tempfile.TemporaryDirectory() as t:
        subprocess.run(["pdftoppm", "-r", str(DPI), "-png", str(pdf), str(Path(t) / "p")], capture_output=True)
        k = DPI / 72
        for i, f in enumerate(sorted(Path(t).iterdir())):
            im = Image.open(f).convert("RGB")
            d = ImageDraw.Draw(im)
            for n, x in enumerate(pages[i]):
                c = COLORS[x.column] if x.region == "body" else OTHER[x.region]
                d.rectangle([x.x0 * k, (x.y - x.size * 0.75) * k, x.x1 * k, (x.y + x.size * 0.25) * k], outline=c)
                d.text((x.x0 * k - 14, (x.y - x.size * 0.75) * k), str(n + 1), fill=c)
            im.save(f"{out}-{i + 1}.png")


def check(src, eng, out):
    src = Path(src).resolve()
    with tempfile.TemporaryDirectory() as t:
        shutil.copytree(src.parent, Path(t) / "copy")
        tex = Path(t) / "copy" / src.name
        if main(["build", str(tex), "-q"] + (["--engine", eng] if eng else [])) != 0:
            print(f"{src.name}: build failed")
            return False
        pdf = tex.with_suffix(".pdf")
        lay = read(read_log(tex, pdf), pdf)
        pages = pdftext.read(pdf, lay)
        mine = squeeze("".join(x.text for p in pages for x in p))
        ref = squeeze(subprocess.run(["pdftotext", "-raw", "-enc", "UTF-8", str(pdf), "-"], capture_output=True).stdout.decode("utf-8", "replace"))
        unknown = mine.count("\ufffd")
        mine = mine.replace("\ufffd", "")
        a, b = Counter(mine), Counter(ref)
        same = sum((a & b).values())
        ratio = difflib.SequenceMatcher(None, mine, ref, autojunk=False).ratio()
        lines = [x for p in pages for x in p]
        kinds = Counter((x.region, x.column) for x in lines)
        fonts = Counter((x.font, x.size) for x in lines if x.region == "body").most_common(4)
        print(f"{src.name}: pages={len(pages)} lines={len(lines)} chars={len(mine)}")
        print(f"  characters also in pdftotext: {same}/{len(mine)} ({100 * same / max(len(mine), 1):.1f}%), pdftotext has {len(ref)}")
        print(f"  same order as pdftotext -raw (the order TeX wrote the page): {100 * ratio:.1f}%")
        print(f"  glyphs without a Unicode value: {unknown}")
        print(f"  lines by region and column: {dict(sorted(kinds.items()))}")
        print(f"  main body fonts: {fonts}")
        if out:
            overlay(pdf, pages, out)
        return same >= 0.98 * len(mine) and ratio >= 0.9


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
