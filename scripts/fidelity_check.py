import argparse
import dataclasses
import json
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from collections import Counter
from pathlib import Path
from statistics import median

from PIL import Image, ImageChops, ImageFilter

from tejtex import build, furniture, pdfmap, pdftext, synctex
from tejtex.config import Config

ROOT = Path(__file__).resolve().parent.parent / "corpus"
HERE = Path(__file__).resolve().parent
DPI = 72
NEAR = 4.0
TEXT = {"title", "author", "heading", "paragraph", "list-item", "theorem", "caption", "cell", "footnote", "code", "bib-entry", "equation"}
LOST = {"placeholder", "tikz"}
MATH = {"math", "equation"}
BLOCKS = {"paragraph", "heading", "caption", "bib-entry", "code"}
TITLE = {"title", "author", "date"}
FLOATS = {"figure", "table"}
OWN_PAGE = True
MAIN = ["visual difference", "same size", "same lines", "same line text", "left aligned", "same page", "in place"]
REFLOW = False


def source(p):
    if "file" in p:
        return ROOT / p["file"]
    r = subprocess.run(["kpsewhich", "-var-value=TEXMFDIST"], capture_output=True, text=True)
    f = Path(r.stdout.strip()) / "doc" / p["dist"]
    return f if f.is_file() else None


def render(docx, out, how):
    out.mkdir(parents=True, exist_ok=True)
    pdf = out / (docx.stem + ".pdf")
    pdf.unlink(missing_ok=True)
    if how == "word":
        r = subprocess.run(["cscript", "//nologo", str(HERE / "word_pdf.vbs"), str(out), str(docx)], capture_output=True, text=True, timeout=600)
        if r.returncode == 2:
            raise SystemExit("Word attached to an instance that was already running; close nothing, try again later")
    else:
        subprocess.run([shutil.which("soffice") or "soffice", "--headless", "--convert-to", "pdf", "--outdir", str(out), str(docx)], capture_output=True, timeout=600)
    if not pdf.is_file():
        raise RuntimeError(f"{how} did not render {docx.name}")
    return pdf


def images(pdf, folder, tag):
    subprocess.run(["pdftoppm", "-gray", "-r", str(DPI), "-png", str(pdf), str(folder / tag)], capture_output=True, check=True)
    return [Image.open(f).convert("L") for f in sorted(folder.glob(tag + "-*.png"))]


def ink(img):
    return img.point(lambda v: 255 if v < 160 else 0)


def count(img):
    return img.histogram()[255]


def compare(a, b):
    w = Image.new("L", a.size, 255)
    if b is not None:
        w.paste(b, (0, 0))
    x, y = ink(a), ink(w)
    gx, gy = x.filter(ImageFilter.MaxFilter(5)), y.filter(ImageFilter.MaxFilter(5))
    nx, ny = count(x), count(y)
    hx, hy = count(ImageChops.multiply(x, gy)), count(ImageChops.multiply(y, gx))
    p = hy / ny if ny else 1.0
    r = hx / nx if nx else 1.0
    diff = 1.0 - (2 * p * r / (p + r) if p + r else 0.0)
    pic = Image.merge("RGB", (ImageChops.invert(y), ImageChops.invert(ImageChops.lighter(x, y)), ImageChops.invert(x)))
    return diff, pic


def editable(m):
    kinds = {e.id: e.kind for e in m.els}
    body = [g for g in range(len(m.gl)) if m.line_of(g).region == "body"]
    n = max(len(body), 1)
    out = {"native": 0, "tex source": 0, "not converted": 0, "missing": 0}
    for g in body:
        k = kinds.get(m.owner[g])
        if k is None:
            out["missing"] += 1
        elif k in LOST:
            out["not converted"] += 1
        elif k in MATH and not m.formulas[m.owner[g]].omml:
            out["tex source"] += 1
        else:
            out["native"] += 1
    return {k: 100 * v / n for k, v in out.items()}


def places(a, b):
    same = near = seen = left = 0
    dy = []
    for e in a.els:
        if e.kind not in TEXT or e.status != "mapped" or not e.boxes:
            continue
        seen += 1
        f = b.els[e.id]
        if f.status not in ("mapped", "partial") or not f.boxes:
            continue
        x, y = e.boxes[0], f.boxes[0]
        left += abs(x.x0 - y.x0) <= NEAR
        if x.page != y.page:
            continue
        same += 1
        dy.append(abs(x.y0 - y.y0))
        if abs(x.x0 - y.x0) <= NEAR and abs(x.y0 - y.y0) <= NEAR:
            near += 1
    n = max(seen, 1)
    return {"elements": seen, "left aligned": 100 * left / n, "same page": 100 * same / n, "in place": 100 * near / n, "median dy": median(dy) if dy else None}


def looks(a, b):
    r = a.lay.leading / a.lay.size if a.lay.size else 1.2
    sized = same = counted = alike = 0
    for e in a.els:
        if e.kind not in TEXT or e.kind in MATH or e.status != "mapped" or not e.boxes or e.size <= 0:
            continue
        f = b.els[e.id]
        if f.status != "mapped" or not f.boxes or f.size <= 0:
            continue
        sized += 1
        same += abs(e.size - f.size) <= 0.6
        if e.kind in BLOCKS:
            counted += 1
            alike += rows(e, r) == rows(f, r)
    return {"same size": 100 * same / max(sized, 1), "same lines": 100 * alike / max(counted, 1)}


def texts(m):
    out = []
    for ln in m.lines:
        t = unicodedata.normalize("NFKC", ln.text)
        if ln.region == "body" and len(t.split()) > 2:
            out.append("".join(t.split()))
    return out


def lined(a, b):
    xs = texts(a)
    left = Counter(texts(b))
    hit = 0
    for x in xs:
        if left[x] > 0:
            left[x] -= 1
            hit += 1
    return {"same line text": 100 * hit / max(len(xs), 1)}


def heights(a, b):
    out = {}
    mathy = {e.parent for e in a.els if e.kind == "math"}
    groups = (("maths paragraphs", [e for e in a.els if e.kind == "paragraph" and e.id in mathy]),
              ("equations", [e for e in a.els if e.kind == "equation"]))
    for name, es in groups:
        seen = fine = 0
        extra = 0.0
        for e in es:
            if e.status != "mapped" or not e.boxes:
                continue
            seen += 1
            f = b.els[e.id]
            if f.status not in ("mapped", "partial") or not f.boxes:
                continue
            d = sum(x.y1 - x.y0 for x in f.boxes) - sum(x.y1 - x.y0 for x in e.boxes)
            fine += abs(d) <= 0.5 * a.lay.leading
            extra += d
        out[name] = seen
        out[name + " same height"] = 100 * fine / seen if seen else None
        out[name + " extra height"] = extra if seen else None
    return out


def locked(a):
    a.breaks()
    es = [e for e in a.els if e.kind == "paragraph" and e.status == "mapped" and e.boxes and a.locked(e.id)
          and sum(x.y1 - x.y0 for x in e.boxes) > 1.5 * a.lay.leading]
    return {"paragraphs locked": 100 * sum(e.id not in a.free for e in es) / len(es) if es else None}


def side(b, lay):
    if getattr(lay, "columns", 1) != 2:
        return 0
    if b.x1 - b.x0 > lay.column_width + 5:
        return 3
    return 1 if b.x0 + b.x1 < 2 * lay.left + lay.text_width else 2


def placed(a, b):
    out = {"floats on page": None, "floats in column": None, "float places": []}
    n = page = col = 0
    for e in a.els:
        if e.kind not in FLOATS or e.status != "mapped" or not e.boxes or e.id >= len(b.els):
            continue
        f = b.els[e.id]
        u = e.boxes[0]
        v = f.boxes[0] if f.status in ("mapped", "partial") and f.boxes else None
        n += 1
        page += bool(v and u.page == v.page)
        col += bool(v and u.page == v.page and side(u, a.lay) == side(v, a.lay))
        w = [v.page, side(v, a.lay), round(v.y0)] if v else [None, None, None]
        out["float places"].append([e.name, u.page, side(u, a.lay), round(u.y0), *w])
    if n:
        out["floats on page"] = 100 * page / n
        out["floats in column"] = 100 * col / n
    return out


def overlaps(b):
    up = {e.id: e.parent for e in b.els}
    n = 0
    for f in b.els:
        if f.kind not in FLOATS or f.status not in ("mapped", "partial") or not f.boxes:
            continue
        hit = False
        for g, gl in enumerate(b.gl):
            o = b.owner[g]
            while o is not None and o >= 0 and o != f.id:
                o = up.get(o, -1)
            if b.owner[g] is None or o == f.id:
                continue
            page = b.line_of(g).page
            x, y = (gl.x0 + gl.x1) / 2, (gl.y0 + gl.y1) / 2
            if any(k.page == page and k.x0 + 1 < x < k.x1 - 1 and k.y0 + 1 < y < k.y1 - 1 for k in f.boxes):
                hit = True
                break
        n += hit
    return {"float overlaps": n}


def rows(e, r):
    return sum(max(round((x.y1 - x.y0 - e.size) / (r * e.size)) + 1, 1) for x in e.boxes)


def block(m):
    bs = [x for e in m.els if e.parent == -1 and e.kind in TITLE and e.status in ("mapped", "partial") for x in e.boxes if x.page == 1]
    return (min(x.y0 for x in bs), max(x.y1 for x in bs)) if bs else None


def regions(a, b):
    out = {"title top": None, "title height": None, "title height docx": None, "body dy": None,
           "floats": 0, "floats in place": None, "footnotes": 0, "footnotes at foot": None}
    x, y = block(a), block(b)
    if x and y:
        out["title top"] = y[0] - x[0]
        out["title height"], out["title height docx"] = x[1] - x[0], y[1] - y[0]
    dys = []
    floats = feet = fine = low = 0
    for e in a.els:
        if e.status != "mapped" or not e.boxes or e.id >= len(b.els):
            continue
        f = b.els[e.id]
        seen = f.status in ("mapped", "partial") and f.boxes
        u, v = e.boxes[0], f.boxes[0] if seen else None
        if e.parent == -1 and e.kind in ("heading", "paragraph") and seen and u.page == v.page == 1 and abs(u.x0 - v.x0) <= NEAR:
            dys.append(v.y0 - u.y0)
        if e.kind in FLOATS:
            floats += 1
            fine += bool(seen and u.page == v.page and abs(u.x0 - v.x0) <= 20 and abs(u.y0 - v.y0) <= 20)
        if e.kind == "footnote":
            feet += 1
            low += bool(seen and u.page == v.page and v.y0 > 0.6 * b.lay.height)
    if dys:
        out["body dy"] = median(dys)
    out["floats"], out["footnotes"] = floats, feet
    if floats:
        out["floats in place"] = 100 * fine / floats
    if feet:
        out["footnotes at foot"] = 100 * low / feet
    return out


def furnish(pages, lay):
    for ln in (x for p in pages for x in p):
        if ln.y < lay.top:
            ln.region = "head"
        elif ln.y > lay.top + lay.text_height + pdftext.EDGE:
            ln.region = "foot"


def heads(lines):
    out = []
    for ln in lines:
        if ln.region in ("head", "foot"):
            for ss in furniture.pieces(ln):
                out.append((ln.page, "".join(s.text for s in ss).replace(" ", ""), ss[0].x0, ss[-1].x1, ln.y))
    return out


def near(a, b):
    return abs(a[2] - b[2]) <= NEAR or abs(a[3] - b[3]) <= NEAR or abs(a[2] + a[3] - b[2] - b[3]) <= 2 * NEAR


def furnished(a, b):
    xs, ys = heads(a.lines), heads(b.lines)
    fine = sum(any(x[:2] == y[:2] and near(x, y) and abs(x[4] - y[4]) <= NEAR for y in ys) for x in xs)
    return {"furniture": len(xs), "furniture in place": 100 * fine / len(xs) if xs else None}


def check(p, how, out, work):
    src = source(p)
    d = Path(work) / p["name"]
    shutil.copytree(src.parent, d)
    tex = (d / src.name).resolve()
    cfg = Config(engine=p["engine"], reflow=REFLOW)
    pdf, docx, lay = build.build(tex, tex.with_suffix(".docx"), cfg)
    doc = build.read_doc(tex, cfg)
    lines, shapes = pdftext.read_all(pdf, lay)
    a = pdfmap.Mapper(doc, lines, shapes, synctex.read(pdf, d), lay, d)
    a.run()
    wpdf = render(docx, Path(work) / (p["name"] + "-" + how), how)
    wl = dataclasses.replace(lay, measured=False)
    wlines, wshapes = pdftext.read_all(wpdf, wl)
    if OWN_PAGE:
        furnish(wlines, lay)
    b = pdfmap.Mapper(doc, wlines, wshapes, synctex.read(wpdf, Path(work) / "none"), wl, d)
    b.run()
    pics = Path(work) / (p["name"] + "-pages")
    pics.mkdir()
    la, wo = images(pdf, pics, "l"), images(wpdf, pics, "w")
    diffs = []
    for i in range(max(len(la), len(wo))):
        if i >= len(la):
            diffs.append(1.0)
            continue
        diff, pic = compare(la[i], wo[i] if i < len(wo) else None)
        diffs.append(diff)
        if out:
            pic.save(out / f"{p['name']}-{how}-{i + 1}.png")
    return {
        "name": p["name"], "class": p["class"], "renderer": how, "pages": len(la), "pages docx": len(wo),
        "page size": bool(wo) and abs(la[0].size[0] - wo[0].size[0]) <= 1 and abs(la[0].size[1] - wo[0].size[1]) <= 1,
        "visual difference": 100 * sum(diffs) / len(diffs), "per page": [round(100 * x, 1) for x in diffs],
        **places(a, b), **looks(a, b), **regions(a, b), **furnished(a, b), **lined(a, b), **heights(a, b), **locked(a), **placed(a, b), **overlaps(b), **editable(a),
    }


def table(rows):
    head = ["paper", "class", "pages PDF/DOCX", "page size", "visual difference", "left aligned", "same page", "in place", "same size", "same lines", "native", "TeX source", "not converted", "missing"]
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for r in rows:
        out.append(f"| {r['name']} | {r['class']} | {r['pages']}/{r['pages docx']} | {'same' if r['page size'] else 'differs'} | {r['visual difference']:.1f}% | {r['left aligned']:.1f}% | {r['same page']:.1f}% | {r['in place']:.1f}% | {r['same size']:.1f}% | {r['same lines']:.1f}% | {r['native']:.1f}% | {r['tex source']:.1f}% | {r['not converted']:.1f}% | {r['missing']:.1f}% |")
    return "\n".join(out)


def num(x, unit=""):
    return "–" if x is None else f"{x:.1f}{unit}"


def mean(xs):
    xs = list(xs)
    return None if None in xs else sum(xs) / len(xs)


def parts(rows):
    head = ["paper", "title top (Word − PDF)", "title height PDF/Word", "body dy", "floats in place", "footnotes at foot", "running heads and page numbers in place"]
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for r in rows:
        fl = f"{num(r['floats in place'], '%')} of {r['floats']}" if r["floats"] else "–"
        ft = f"{num(r['footnotes at foot'], '%')} of {r['footnotes']}" if r["footnotes"] else "–"
        fu = f"{num(r['furniture in place'], '%')} of {r['furniture']}" if r.get("furniture") else "–"
        out.append(f"| {r['name']} | {num(r['title top'], ' pt')} | {num(r['title height'])}/{num(r['title height docx'])} pt | {num(r['body dy'], ' pt')} | {fl} | {ft} | {fu} |")
    return "\n".join(out)


def maths(rows):
    head = ["paper", "paragraphs with inline maths: same height", "extra height", "display equations: same height", "extra height", "paragraphs locked"]
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for r in rows:
        cells = []
        for k in ("maths paragraphs", "equations"):
            cells.append(f"{num(r.get(k + ' same height'), '%')} of {r[k]}" if r.get(k) else "–")
            cells.append(num(r.get(k + " extra height"), " pt"))
        out.append(f"| {r['name']} | " + " | ".join(cells) + f" | {num(r.get('paragraphs locked'), '%')} |")
    return "\n".join(out)


def floating(rows):
    head = ["paper", "floats", "on the PDF's page", "in the PDF's column", "in place", "overlapping other text"]
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    where = ["| paper | float | PDF page, column, top | Word page, column, top |", "|---|---|---|---|"]
    cols = {0: "–", 1: "left", 2: "right", 3: "both"}
    for r in rows:
        if not r.get("floats"):
            continue
        out.append(f"| {r['name']} | {r['floats']} | {num(r.get('floats on page'), '%')} | {num(r.get('floats in column'), '%')} | {num(r['floats in place'], '%')} | {r.get('float overlaps', '–')} |")
        for name, p, c, y, wp, wc, wy in r.get("float places", []):
            word = f"{wp}, {cols[wc]}, {wy} pt" if wp else "not found"
            where.append(f"| {r['name']} | {name} | {p}, {cols[c]}, {y} pt | {word} |")
    return "\n".join(out + [""] + where)


def against(rows, base):
    old = {r["name"]: r for r in base}
    head = ["paper", "pages PDF/DOCX"] + MAIN
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for r in rows:
        o = old.get(r["name"])
        if o is None:
            continue
        cells = [f"{num(o.get(k))} → {r[k]:.1f}%" for k in MAIN]
        out.append(f"| {r['name']} | {o['pages']}/{o['pages docx']} → {r['pages']}/{r['pages docx']} | " + " | ".join(cells) + " |")
    both = [r for r in rows if r["name"] in old]
    if both:
        cells = [f"{num(mean(old[r['name']].get(k) for r in both))} → {sum(r[k] for r in both) / len(both):.1f}%" for k in MAIN]
        out.append("| mean | | " + " | ".join(cells) + " |")
    return "\n".join(out)


def main():
    global OWN_PAGE, REFLOW
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--renderer", choices=["word", "libreoffice"], default="word" if sys.platform == "win32" else "libreoffice")
    ap.add_argument("--out")
    ap.add_argument("--json")
    ap.add_argument("--template", action="store_true", help="write the DOCX on the template page and in the template's styles, as before Phase 7.2")
    ap.add_argument("--plain", action="store_true", help="keep the template's styles, as before Phase 7.3")
    ap.add_argument("--cm", help="Word font for Computer Modern and Latin Modern")
    ap.add_argument("--libertine", help="Word font for Linux Libertine")
    ap.add_argument("--baseline", help="JSON of an earlier run to compare with, paper by paper")
    ap.add_argument("--reflow", action="store_true", help="build the DOCX with --reflow: Word breaks lines and pages")
    args = ap.parse_args()
    REFLOW = args.reflow
    if args.template:
        build.geometry.make = lambda *a: None
        OWN_PAGE = False
    if args.template or args.plain:
        build.typeset.make = lambda *a: None
    if args.cm:
        build.typeset.CM = args.cm
    if args.libertine:
        build.typeset.LIBERTINE = args.libertine
    out = Path(args.out) if args.out else None
    if out:
        out.mkdir(parents=True, exist_ok=True)
    rows = []
    with tempfile.TemporaryDirectory() as t:
        for p in json.loads((ROOT / "papers.json").read_text()):
            if args.names and p["name"] not in args.names:
                continue
            if source(p) is None:
                continue
            try:
                rows.append(check(p, args.renderer, out, t))
            except Exception as e:
                print(f"{p['name']}: failed: {type(e).__name__}: {e}", file=sys.stderr)
                continue
            print(f"{p['name']}: {rows[-1]['visual difference']:.1f}% different, {rows[-1]['in place']:.1f}% in place", file=sys.stderr)
    if args.json:
        Path(args.json).write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print(table(rows))
    print()
    print(parts(rows))
    print()
    print(maths(rows))
    print()
    print(floating(rows))
    if args.baseline:
        print()
        print(against(rows, json.loads(Path(args.baseline).read_text(encoding="utf-8-sig"))))


if __name__ == "__main__":
    main()
