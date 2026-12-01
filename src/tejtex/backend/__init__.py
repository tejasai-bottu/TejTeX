from .writer import render


def write(doc, out, geo=None):
    out.write_bytes(render(doc, geo))
