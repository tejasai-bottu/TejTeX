import json
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

from tejtex.cli import main

DPI = 100
COLORS = {
    "heading": (200, 0, 0), "paragraph": (0, 90, 220), "caption": (0, 150, 60), "cell": (230, 120, 0),
    "table": (150, 80, 0), "figure": (0, 110, 40), "image": (0, 200, 0), "equation": (170, 0, 170),
    "equation-number": (255, 0, 200), "math": (130, 60, 200), "citation": (0, 170, 170), "reference": (0, 120, 120),
    "footnote": (120, 120, 0), "footnote-mark": (200, 200, 0), "tikz": (255, 0, 0), "placeholder": (255, 0, 0),
    "title": (200, 0, 0), "author": (200, 60, 60), "abstract": (90, 90, 90), "list": (90, 90, 90), "list-item": (60, 60, 160),
    "theorem": (160, 0, 60), "bib-entry": (0, 90, 140), "code": (100, 100, 100),
}
SKIP = {"list", "bibliography", "abstract"}


def overlay(pdf, elements, out):
    from PIL import Image, ImageDraw

    with tempfile.TemporaryDirectory() as t:
        subprocess.run(["pdftoppm", "-r", str(DPI), "-png", str(pdf), str(Path(t) / "p")], capture_output=True)
        k = DPI / 72
        for i, f in enumerate(sorted(Path(t).iterdir())):
            im = Image.open(f).convert("RGB")
            d = ImageDraw.Draw(im)
            for e in elements:
                if e["kind"] in SKIP:
                    continue
                c = COLORS.get(e["kind"], (128, 128, 128))
                w = 2 if e["status"] != "mapped" else 1
                for b in e["boxes"]:
                    if b["page"] != i + 1:
                        continue
                    d.rectangle([b["x0"] * k - 1, b["y0"] * k - 1, b["x1"] * k + 1, b["y1"] * k + 1], outline=c, width=w)
                    d.text((b["x0"] * k - 1, b["y0"] * k - 10), str(e["id"]), fill=c)
            im.save(f"{out}-{i + 1}.png")


def check(src, eng, out):
    src = Path(src).resolve()
    with tempfile.TemporaryDirectory() as t:
        shutil.copytree(src.parent, Path(t) / "copy")
        tex = Path(t) / "copy" / src.name
        js = Path(t) / "map.json"
        md = Path(t) / "map.md"
        args = ["build", str(tex), "-q", "--map", str(js)] + (["--engine", eng] if eng else [])
        if main(args) != 0 or not js.is_file():
            print(f"{src.name}: build or map failed")
            return False
        m = json.loads(js.read_text(encoding="utf-8"))
        main(["build", str(tex), "-q", "--map", str(md)] + (["--engine", eng] if eng else []))
        es = m["elements"]
        c = Counter(e["status"] for e in es)
        print(f"{src.name}: {len(es)} elements, {dict(c)}, body text attributed {m['claimed']}/{m['glyphs']}, synctex {m['synctex']}")
        if out:
            overlay(tex.with_suffix(".pdf"), es, out)
            shutil.copy(md, f"{out}.md")
        return True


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
