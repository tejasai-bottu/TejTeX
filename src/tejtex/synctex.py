import gzip
import logging
import os
import re
import zlib
from dataclasses import dataclass, field
from pathlib import Path

log = logging.getLogger("tejtex")
SP = 65781.76
REC = re.compile(r"([\[(hvxkg$r])(\d+),(\d+)(?:,-?\d+)?:(-?\d+),(-?\d+)(?::(-?\d+)(?:,(-?\d+),(-?\d+))?)?$")
HEAD = {"Unit": "unit", "Magnification": "mag", "X Offset": "xoff", "Y Offset": "yoff"}
BOXES = "([hv"


@dataclass
class Rec:
    kind: str
    page: int
    tag: int
    line: int
    x: float
    y: float
    w: float = 0.0
    h: float = 0.0
    d: float = 0.0
    up: int = -1
    end: int = -1


@dataclass
class Spot:
    page: int
    x0: float
    y0: float
    x1: float
    y1: float
    base: float = 0.0
    line: int = 0
    kind: str = ""


@dataclass
class Sync:
    ok: bool = False
    complete: bool = False
    why: str = ""
    pages: int = 0
    inputs: dict = field(default_factory=dict)
    recs: list = field(default_factory=list)
    index: dict = field(default_factory=dict)
    root: str = ""

    def tags(self, path):
        want = os.path.normcase(os.path.realpath(path))
        out = set()
        for t, p in self.inputs.items():
            if not os.path.isabs(p):
                p = os.path.join(self.root, p)
            if os.path.normcase(os.path.realpath(p)) == want:
                out.add(t)
        return out

    def at(self, path, line):
        out = []
        for t in self.tags(path):
            out += self.index.get((t, line), [])
        return sorted(out)

    def lines(self, path):
        ts = self.tags(path)
        return sorted({n for t, n in self.index if t in ts})

    def hbox(self, i):
        r = self.recs[i]
        while r.up >= 0:
            i = r.up
            r = self.recs[i]
            if r.kind == "(":
                return i
        return -1

    def area(self, i):
        r = self.recs[i]
        own = Spot(r.page, r.x, round(r.y - r.h, 3), round(r.x + r.w, 3), round(r.y + r.d, 3), r.y, r.line, r.kind)
        if r.kind != "[":
            return own
        inner = [k for k in self.recs[i + 1:r.end] if k.kind in "(hvr" and (k.w or k.h or k.d)]
        if not inner:
            return own
        own.x0 = min(k.x for k in inner)
        own.x1 = round(max(k.x + k.w for k in inner), 3)
        own.y0 = round(min(k.y - k.h for k in inner), 3)
        own.y1 = round(max(k.y + k.d for k in inner), 3)
        own.base = own.y1
        return own

    def boxes(self, path, line):
        out = [self.area(i) for i in self.at(path, line) if self.recs[i].kind in BOXES]
        return sorted(out, key=lambda a: -((a.x1 - a.x0) * (a.y1 - a.y0)))

    def spots(self, path, line):
        strong = {}
        weak = {}
        for i in self.at(path, line):
            r = self.recs[i]
            if r.kind in "([":
                continue
            b = self.hbox(i)
            if b < 0:
                continue
            found = weak if r.kind in "kg" else strong
            x0, x1 = (r.x, r.x + r.w) if r.kind in "hvr" else (r.x, r.x)
            if b in found:
                found[b] = (min(found[b][0], x0), max(found[b][1], x1))
            else:
                found[b] = (x0, x1)
        out = []
        for b in sorted(set(strong) | set(weak)):
            x0, x1 = strong.get(b) or weak[b]
            r = self.recs[b]
            out.append(Spot(r.page, round(x0, 3), round(r.y - r.h, 3), round(x1, 3), round(r.y + r.d, 3), r.y, line, "x" if b in strong else "k"))
        return sorted(out, key=lambda s: (s.page, s.base, s.x0))

    def maths(self):
        out = []
        start = {}
        for r in self.recs:
            if r.kind != "$":
                continue
            if r.up in start:
                a = start.pop(r.up)
                box = self.recs[r.up] if r.up >= 0 else a
                out.append(Spot(r.page, a.x, round(a.y - box.h, 3), r.x, round(a.y + box.d, 3), a.y, a.line, "$"))
            else:
                start[r.up] = r
        return out


def close(s, recs, kids, i):
    box = recs[i]
    box.end = len(recs)
    first = kids[0] if kids else None
    if box.kind != "(" or first is None or first.kind != "x" or first.line != box.line:
        return
    for r in kids[1:]:
        if r.kind in "kg$" and r.tag == first.tag:
            first.line = r.line
            return


def parse(s, f):
    unit = {"unit": 1.0, "mag": 1000.0, "xoff": 0.0, "yoff": 0.0}
    content = False
    page = 0
    cur = []
    stack = []
    kids = []
    form = False
    for raw in f:
        t = raw.rstrip("\r\n")
        if not content:
            k, _, v = t.partition(":")
            if k == "Input":
                n, _, p = v.partition(":")
                if n.isdigit():
                    s.inputs[int(n)] = p
            elif k in HEAD:
                try:
                    unit[HEAD[k]] = float(v)
                except ValueError:
                    pass
            elif k == "Content":
                content = True
            continue
        if not t:
            continue
        c = t[0]
        if c == "{":
            page = int(t[1:]) if t[1:].isdigit() else page + 1
            cur, stack, kids = [], [], [[]]
        elif c == "}":
            if page:
                base = len(s.recs)
                for r in cur:
                    if r.up >= 0:
                        r.up += base
                    r.end = r.end + base if r.end >= 0 else base + len(cur)
                s.recs += cur
                s.pages = max(s.pages, page)
            page = 0
        elif c == "<":
            form = True
        elif c == ">":
            form = False
        elif t.startswith("Postamble:"):
            s.complete = True
            break
        elif t.startswith("Input:"):
            n, _, p = t[6:].partition(":")
            if n.isdigit():
                s.inputs[int(n)] = p
        elif form or not page:
            continue
        elif c in ")]":
            if stack:
                i = stack.pop()
                close(s, cur, kids.pop(), i)
        else:
            m = REC.match(t)
            if not m:
                continue
            k = unit["unit"] * unit["mag"] / 1000
            x = (int(m[4]) * k + unit["xoff"]) / SP
            y = (int(m[5]) * k + unit["yoff"]) / SP
            w, h, d = [int(v) * k / SP if v else 0.0 for v in (m[6], m[7], m[8])]
            r = Rec(m[1], page, int(m[2]), int(m[3]), round(x, 3), round(y, 3), round(w, 3), round(h, 3), round(d, 3), stack[-1] if stack else -1)
            cur.append(r)
            kids[-1].append(r)
            if m[1] in "([":
                stack.append(len(cur) - 1)
                kids.append([])


def find(pdf):
    pdf = Path(pdf)
    for name in (pdf.with_suffix(".synctex.gz"), pdf.with_suffix(".synctex")):
        if name.is_file() and name.stat().st_mtime >= pdf.stat().st_mtime - 30:
            return name
    return None


def read(pdf, root):
    s = Sync(root=str(root))
    path = find(pdf)
    if path is None:
        s.why = "no SyncTeX file from this build"
        return s
    try:
        with (gzip.open(path, "rt", encoding="utf-8", errors="replace") if path.suffix == ".gz" else open(path, encoding="utf-8", errors="replace")) as f:
            parse(s, f)
    except (OSError, EOFError, zlib.error, ValueError) as e:
        s.why = f"{path.name} is damaged ({e})"
    for i, r in enumerate(s.recs):
        s.index.setdefault((r.tag, r.line), []).append(i)
    s.ok = bool(s.recs)
    if not s.ok and not s.why:
        s.why = f"{path.name} has no page records"
    elif s.ok and not s.complete and not s.why:
        s.why = f"{path.name} is incomplete; {s.pages} pages were read"
    if s.why:
        log.warning("SyncTeX: %s", s.why)
    return s
