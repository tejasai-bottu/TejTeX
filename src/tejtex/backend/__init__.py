from .writer import render


def write(doc, out, geo=None, ts=None):
    out.write_bytes(render(doc, geo, ts))
