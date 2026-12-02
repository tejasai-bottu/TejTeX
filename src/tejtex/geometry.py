from dataclasses import dataclass

META = ("title", "author", "date", "abstract")


@dataclass
class Geometry:
    width: float
    height: float
    top: float
    bottom: float
    left: float
    right: float
    header: float
    footer: float
    mirror: bool = False
    columns: int = 1
    column: float = 0.0
    gap: float = 0.0
    lead: int = 0
    furniture: object = None


def make(lay, m=None):
    if not lay.measured or lay.width <= 0 or lay.height <= 0 or lay.text_width <= 0:
        return None
    pages = lay.pages or []
    two = [p for p in pages if p.columns == 2]
    cols = 2 if (two and 2 * len(two) > len(pages)) or (not pages and lay.columns == 2) else 1
    column = two[0].column_width if two else lay.column_width
    gap = two[0].column_sep if two else lay.column_sep
    if cols == 2 and not (0 < column < lay.text_width and gap > 0):
        gap = max(gap, 0.0)
        column = (lay.text_width - gap) / 2
    bottom = lay.bottom if lay.bottom > 0 else max(lay.height - lay.top - lay.text_height, 0)
    foot = lay.height - lay.top - lay.text_height - lay.foot_skip
    return Geometry(
        lay.width, lay.height, lay.top, bottom, lay.left, lay.right,
        max(lay.head_top, 0), max(foot - 3, 0),
        lay.twoside and abs(lay.left - lay.left_even) > 1,
        cols, column if cols == 2 else lay.text_width, gap if cols == 2 else 0.0,
        lead(m, lay, column, gap) if cols == 2 else 0,
    )


def lead(m, lay, column, gap):
    if m is None:
        return 0
    g0 = lay.left + column
    g1 = g0 + gap
    edge = gap / 4
    meta = [e for e in m.elements if e.parent == -1 and e.kind in META]
    first = min((b.page for e in meta for b in e.boxes), default=1)
    k = 0
    for i, e in enumerate(meta):
        if any(b.page == first and b.x0 < g1 - edge and b.x1 > g0 + edge for b in e.boxes):
            k = i + 1
    return k
