import io
import json
import logging
import re
import zipfile

from lxml import etree

from .frontend import call
from .ir.nodes import Math, walk

log = logging.getLogger("tejtex")
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
OLD = {"bf": "mathbf", "cal": "mathcal", "rm": "mathrm", "it": "mathit", "sf": "mathsf", "tt": "mathtt"}
NAMES = {"alt": "lesssim", "agt": "gtrsim", "openone": "mathbb{1}"}


def fix(tex):
    tex = re.sub(r"\{\\(bf|cal|rm|it|sf|tt)(?![a-zA-Z])\s*([^{}]*)\}", lambda m: "\\" + OLD[m[1]] + "{" + m[2] + "}", tex)
    return re.sub(r"\\(alt|agt|openone)(?![a-zA-Z])", lambda m: "\\" + NAMES[m[1]], tex)


def convert(doc, api, cfg):
    xs = [x for x in walk(doc) if isinstance(x, Math)]
    if not xs:
        return
    blocks = [{"t": "Para", "c": [{"t": "Math", "c": [{"t": "DisplayMath" if x.display else "InlineMath"}, fix(x.tex)]}]} for x in xs]
    data = json.dumps({"pandoc-api-version": api, "meta": {}, "blocks": blocks}).encode("utf-8")
    r = call([cfg.pandoc, "+RTS", f"-M{cfg.memory}m", "-RTS", "-f", "json", "-t", "docx", "--sandbox", "-o", "-"], cfg.timeout, data)
    if r.returncode != 0:
        log.warning("equations stay TeX source: pandoc could not convert them (exit code %d)", r.returncode)
        return
    try:
        body = etree.fromstring(zipfile.ZipFile(io.BytesIO(r.stdout)).read("word/document.xml")).find(W + "body")
    except (zipfile.BadZipFile, KeyError, etree.XMLSyntaxError):
        log.warning("equations stay TeX source: pandoc returned no Word document")
        return
    ps = body.findall(W + "p")
    if len(ps) != len(xs):
        log.warning("equations stay TeX source: %d equations, %d converted paragraphs", len(xs), len(ps))
        return
    for x, p in zip(xs, ps):
        m = p.find(M + ("oMathPara" if x.display else "oMath"))
        if m is not None and m.find(f".//{M}r") is not None:
            x.omml = etree.tostring(m, encoding="unicode")
    left = sum(not x.omml for x in xs)
    if left:
        log.warning("%d of %d formulas stay TeX source: pandoc could not read them", left, len(xs))
