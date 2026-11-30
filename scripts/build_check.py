import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from tejtex.cli import main


def sha(folder):
    return {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(folder.iterdir()) if f.suffix in (".tex", ".bib", ".cls", ".sty")}


def text(pdf):
    return subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True).stdout


def info(pdf):
    out = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout
    return {k: v.strip() for k, v in (l.split(":", 1) for l in out.splitlines() if ":" in l) if k in ("Pages", "Page size")}


def fonts(pdf):
    out = subprocess.run(["pdffonts", str(pdf)], capture_output=True, text=True).stdout.splitlines()[2:]
    return sorted(l.split()[0].split("+")[-1] for l in out)


def pixels(pdf, folder):
    folder.mkdir()
    subprocess.run(["pdftoppm", "-r", "100", "-png", str(pdf), str(folder / "p")], capture_output=True)
    return [f.read_bytes() for f in sorted(folder.iterdir())]


def check(src, extra, eng):
    src = Path(src).resolve()
    ok = True
    with tempfile.TemporaryDirectory() as t:
        a = Path(t) / "plain"
        b = Path(t) / "tejtex"
        shutil.copytree(src.parent, a)
        shutil.copytree(src.parent, b)
        for d in (a, b):
            for f in d.iterdir():
                if f.suffix in (".pdf", ".docx", ".aux", ".log", ".bbl", ".blg", ".fls", ".fdb_latexmk", ".out", ".xdv"):
                    f.unlink()
        cmd = ["latexmk", "-interaction=nonstopmode"] + extra + [src.name]
        r = subprocess.run(cmd, cwd=a, capture_output=True)
        before = sha(b)
        code = main(["build", str(b / src.name), "-q"] + (["--engine", eng] if eng else []))
        after = sha(b)
        pa = a / (src.stem + ".pdf")
        pb = b / (src.stem + ".pdf")
        rows = [
            ("plain latexmk exit", r.returncode, 0),
            ("tejtex build exit", code, 0),
            ("sources unchanged", before == after, True),
            ("docx written", (b / (src.stem + ".docx")).is_file(), True),
            ("same pages and size", info(pb) == info(pa), True),
            ("same text", text(pb) == text(pa), True),
            ("same fonts", fonts(pb) == fonts(pa), True),
            ("same pixels at 100 dpi", pixels(pb, Path(t) / "pb") == pixels(pa, Path(t) / "pa") != [], True),
        ]
        print(src.name, info(pb), fonts(pb))
        for name, got, want in rows:
            print(f"  {'OK  ' if got == want else 'FAIL'} {name}: {got}")
            ok = ok and got == want
    return ok


if __name__ == "__main__":
    args = sys.argv[1:]
    extra = []
    eng = None
    while args and args[0].startswith("-"):
        a = args.pop(0)
        if a == "--engine":
            eng = args.pop(0)
            extra.append({"pdflatex": "-pdf", "xelatex": "-pdfxe", "lualatex": "-pdflua"}[eng])
        else:
            extra.append(a)
    sys.exit(0 if all(check(s, extra, eng) for s in args) else 1)
