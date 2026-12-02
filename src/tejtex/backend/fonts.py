import os
import struct
from pathlib import Path

FILES = {
    "Cambria": ("cambria.ttc", "cambriab.ttf", "cambriai.ttf", "cambriaz.ttf"),
    "Times New Roman": ("times.ttf", "timesbd.ttf", "timesi.ttf", "timesbi.ttf"),
    "Palatino Linotype": ("pala.ttf", "palab.ttf", "palai.ttf", "palabi.ttf"),
    "Arial": ("arial.ttf", "arialbd.ttf", "ariali.ttf", "arialbi.ttf"),
    "Consolas": ("consola.ttf", "consolab.ttf", "consolai.ttf", "consolaz.ttf"),
}
found = {}
loaded = {}


def places():
    out = [Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts", Path.home() / "AppData/Local/Microsoft/Windows/Fonts",
           Path("/Library/Fonts"), Path.home() / "Library/Fonts", Path("/Applications/Microsoft Word.app/Contents/Resources/DFonts"),
           Path("/usr/share/fonts"), Path.home() / ".fonts", Path.home() / ".local/share/fonts"]
    return [d for d in out if d.is_dir()]


def find(name):
    if not found:
        found[""] = None
        for d in places():
            for f in d.rglob("*"):
                found.setdefault(f.name.lower(), f)
    return found.get(name)


def table(data, at):
    seg = struct.unpack(">H", data[at + 6:at + 8])[0] // 2
    ends = struct.unpack(f">{seg}H", data[at + 14:at + 14 + 2 * seg])
    s = at + 16 + 2 * seg
    starts = struct.unpack(f">{seg}H", data[s:s + 2 * seg])
    deltas = struct.unpack(f">{seg}h", data[s + 2 * seg:s + 4 * seg])
    ro = s + 4 * seg
    offs = struct.unpack(f">{seg}H", data[ro:ro + 2 * seg])
    out = {}
    for i in range(seg):
        for c in range(starts[i], min(ends[i], 0xFFFE) + 1):
            if offs[i]:
                k = ro + 2 * i + offs[i] + 2 * (c - starts[i])
                g = struct.unpack(">H", data[k:k + 2])[0]
                out[c] = (g + deltas[i]) & 0xFFFF if g else 0
            else:
                out[c] = (c + deltas[i]) & 0xFFFF
    return out


def load(path):
    data = path.read_bytes()
    base = struct.unpack(">I", data[12:16])[0] if data[:4] == b"ttcf" else 0
    n = struct.unpack(">H", data[base + 4:base + 6])[0]
    tabs = {}
    for i in range(n):
        tag, _, start, _ = struct.unpack(">4sIII", data[base + 12 + 16 * i:base + 28 + 16 * i])
        tabs[tag] = start
    em = struct.unpack(">H", data[tabs[b"head"] + 18:tabs[b"head"] + 20])[0]
    nh = struct.unpack(">H", data[tabs[b"hhea"] + 34:tabs[b"hhea"] + 36])[0]
    adv = [struct.unpack(">H", data[tabs[b"hmtx"] + 4 * i:tabs[b"hmtx"] + 4 * i + 2])[0] / em for i in range(nh)]
    c = tabs[b"cmap"]
    for i in range(struct.unpack(">H", data[c + 2:c + 4])[0]):
        plat, enc, off = struct.unpack(">HHI", data[c + 4 + 8 * i:c + 12 + 8 * i])
        if plat == 3 and enc in (0, 1) and struct.unpack(">H", data[c + off:c + off + 2])[0] == 4:
            cmap = table(data, c + off)
            return {k: adv[min(g, nh - 1)] for k, g in cmap.items()}
    return None


def widths(font, bold=False, italic=False):
    names = FILES.get(font)
    if not names:
        return None
    name = names[bold + 2 * italic]
    if name not in loaded:
        f = find(name)
        try:
            loaded[name] = load(f) if f else None
        except (OSError, struct.error, KeyError):
            loaded[name] = None
    return loaded[name]


def width(text, font, size, bold=False, italic=False):
    w = widths(font, bold, italic)
    if w is None:
        return None
    return size * sum(w.get(ord(c), 0.5) for c in text)
