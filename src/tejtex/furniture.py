import re
from collections import Counter
from dataclasses import dataclass, field

from .typeset import METRICS, family, half

ROMAN = re.compile(r"^[ivxlcdm]+$")


@dataclass
class Part:
    align: str
    before: str
    page: bool
    after: str
    font: str
    size: float


@dataclass
class Furniture:
    head: dict = field(default_factory=dict)
    foot: dict = field(default_factory=dict)
    first: bool = False
    even: bool = False
    fmt: str = "decimal"
    header: float = None
    footer: float = None


def pieces(ln):
    out = []
    for s in ln.glyphs or ln.spans:
        if out and s.x0 - out[-1][-1].x1 <= 1.5 * max(s.size, 1):
            out[-1].append(s)
        else:
            out.append([s])
    return out


def part(ss, label, lo, hi):
    text = ""
    for i, s in enumerate(ss):
        if i and s.x0 - ss[i - 1].x1 > 0.2 * s.size and not text.endswith(" ") and not s.text.startswith(" "):
            text += " "
        text += s.text
    text = text.strip()
    x0, x1 = ss[0].x0, ss[-1].x1
    a, z = x0 - lo, hi - x1
    w = hi - lo
    align = "center" if a > 0.05 * w and z > 0.05 * w and abs(a - z) <= 0.1 * w else "left" if a < z else "right"
    font, size = Counter((s.font, round(s.size, 1)) for s in ss).most_common(1)[0][0]
    before, page, after = text, False, ""
    if label and text == label:
        before, page = "", True
    elif label and text.endswith(" " + label):
        before, page = text[:-len(label)].rstrip() + " ", True
    elif label and text.startswith(label + " "):
        before, page, after = "", True, " " + text[len(label):].lstrip()
    return Part(align, before, page, after, family(font) or "Times New Roman", half(size))


def make(lay, m):
    if m is None or not lay.measured or not lay.pages or not getattr(m, "lines", None):
        return None
    pages = {}
    for ln in m.lines:
        if ln.region in ("head", "foot"):
            pages.setdefault(ln.page, []).append(ln)
    out = Furniture()
    sigs = {}
    base = {"head": [], "foot": []}
    for n in range(1, m.pages + 1):
        p = lay.pages[n - 1] if n <= len(lay.pages) else None
        label = p.label if p else ""
        lo = lay.left_even if lay.twoside and n % 2 == 0 and lay.left_even > 0 else lay.left
        hi = lo + lay.text_width
        got = {"head": [], "foot": []}
        for ln in sorted(pages.get(n, []), key=lambda x: x.y):
            parts = [part(ss, label, lo, hi) for ss in pieces(ln)]
            if any(x.before.strip() or x.after.strip() or x.page for x in parts):
                got[ln.region].append(parts)
                base[ln.region].append((ln.y, parts[0]))
        sigs[n] = got
    if not any(g["head"] or g["foot"] for g in sigs.values()):
        return None

    def sig(lines):
        return tuple(tuple((x.align, x.before if not x.page else x.before + "#" + x.after) for x in ln) for ln in lines)

    def common(ns, region):
        if not ns:
            return None
        c = Counter(sig(sigs[n][region]) for n in ns)
        best = c.most_common(1)[0][0]
        return next(sigs[n][region] for n in ns if sig(sigs[n][region]) == best)

    odd = [n for n in sigs if n > 1 and n % 2 == 1]
    even = [n for n in sigs if n % 2 == 0]
    for region in ("head", "foot"):
        first = common([1], region)
        o = common(odd if lay.twoside else odd + even, region)
        e = common(even, region) if lay.twoside else None
        if o is None:
            o = first
        group = getattr(out, region)
        group["first"], group["odd"], group["even"] = first, o, e if e is not None else o
    out.first = sig(out.head["first"]) != sig(out.head["odd"]) or sig(out.foot["first"]) != sig(out.foot["odd"])
    out.even = lay.twoside and (sig(out.head["even"]) != sig(out.head["odd"]) or sig(out.foot["even"]) != sig(out.foot["odd"]))
    labels = [p.label for p in lay.pages if p.label]
    if labels and all(ROMAN.match(x) for x in labels):
        out.fmt = "lowerRoman"
    if base["head"]:
        y, x = min(base["head"], key=lambda t: t[0])
        out.header = round(y - METRICS.get(x.font, METRICS["Cambria"])[0] * x.size, 1)
    if base["foot"]:
        y, x = max(base["foot"], key=lambda t: t[0])
        out.footer = round(lay.height - y - METRICS.get(x.font, METRICS["Cambria"])[1] * x.size, 1)
    return out
