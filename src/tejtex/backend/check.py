import posixpath
import re
import zipfile
from copy import deepcopy
from io import BytesIO

from lxml import etree

CT = "{http://schemas.openxmlformats.org/package/2006/content-types}"
PR = "{http://schemas.openxmlformats.org/package/2006/relationships}"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
DOC = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
WP = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"
MAIN = DOC + "officeDocument"
HYPER = DOC + "hyperlink"
IMAGE = DOC + "image"
BOOKMARK = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,39}$")
SAFE = re.compile(r"(?:https?|ftp)://[^\s\"<>\\^`{|}]+|mailto:[^\s\"<>\\^`{|}]+", re.I)
PARSER = etree.XMLParser(resolve_entities=False, no_network=True)


def rels_of(xml, part):
    d, f = posixpath.split(part)
    root = xml.get(posixpath.join(d, "_rels", f + ".rels"))
    out = {}
    if root is not None:
        for r in root.iter(PR + "Relationship"):
            target = r.get("Target") or ""
            ext = r.get("TargetMode") == "External"
            if not ext:
                target = posixpath.normpath(target[1:] if target.startswith("/") else posixpath.join(d, target))
            out[r.get("Id")] = (r.get("Type"), target, ext)
    return out


def ids(root, tag, attr):
    return {e.get(W + attr) for e in root.iter(W + tag)} if root is not None else set()


def fields(doc, main, marks):
    out = []
    codes = []
    depth = 0
    code = None
    for e in doc.iter(W + "fldChar", W + "instrText", W + "fldSimple"):
        if e.tag == W + "fldSimple":
            codes.append(e.get(W + "instr") or "")
        elif e.tag == W + "instrText":
            if code is not None:
                code += e.text or ""
        else:
            kind = e.get(W + "fldCharType")
            if kind == "begin":
                depth += 1
                code = ""
            elif kind == "separate" and code is not None:
                codes.append(code)
                code = None
            elif kind == "end":
                if depth == 0:
                    out.append(f"{main}: a field ends before it begins")
                if code is not None:
                    codes.append(code)
                    code = None
                depth = max(depth - 1, 0)
    if depth:
        out.append(f"{main}: a field is not closed")
    for c in codes:
        words = c.split()
        if not words:
            out.append(f"{main}: empty field code")
            continue
        kind = words[0].upper()
        if kind in ("REF", "PAGEREF", "NOTEREF"):
            if len(words) < 2 or words[1].casefold() not in marks:
                out.append(f"{main}: field {c.strip()!r} points to a missing bookmark")
        elif kind == "SEQ":
            if len(words) < 2 or not BOOKMARK.match(words[1]):
                out.append(f"{main}: field {c.strip()!r} has an invalid sequence name")
        elif kind == "STYLEREF":
            if len(words) < 2 or not (words[1] in [str(i) for i in range(1, 10)] or words[1].startswith('"')):
                out.append(f"{main}: field {c.strip()!r} has an invalid style")
    return out


def tables(doc, main):
    out = []
    for n, t in enumerate(doc.iter(W + "tbl"), 1):
        cols = len(t.findall(f"{W}tblGrid/{W}gridCol"))
        if not cols:
            out.append(f"{main}: table {n} has no grid")
            continue
        above = {}
        for r, tr in enumerate(t.findall(W + "tr")):
            c = 0
            for tc in tr.findall(W + "tc"):
                pr = tc.find(W + "tcPr")
                span = pr.find(W + "gridSpan") if pr is not None else None
                vm = pr.find(W + "vMerge") if pr is not None else None
                w = int(span.get(W + "val")) if span is not None else 1
                if vm is not None and vm.get(W + "val") != "restart" and not above.get(c):
                    out.append(f"{main}: table {n} row {r + 1} continues a merge that has no start")
                for k in range(c, c + w):
                    above[k] = vm is not None
                kids = [x for x in tc if x.tag != W + "tcPr"]
                if not kids or kids[-1].tag != W + "p":
                    out.append(f"{main}: table {n} has a cell that does not end with a paragraph")
                c += w
            if c != cols:
                out.append(f"{main}: table {n} row {r + 1} has {c} columns, the grid has {cols}")
    return out


def check(data):
    try:
        z = zipfile.ZipFile(BytesIO(data))
    except zipfile.BadZipFile:
        return ["not a ZIP package"]
    out = []
    names = z.namelist()
    if len(names) != len(set(names)):
        out.append("duplicate ZIP entries")
    xml = {}
    for n in names:
        if n.endswith((".xml", ".rels")):
            try:
                xml[n] = etree.fromstring(z.read(n), PARSER)
            except etree.XMLSyntaxError as e:
                out.append(f"{n}: not well-formed XML: {e}")
    ct = xml.get("[Content_Types].xml")
    if ct is None:
        return out + ["[Content_Types].xml is missing"]
    defaults = {e.get("Extension").lower() for e in ct.iter(CT + "Default")}
    overrides = {e.get("PartName") for e in ct.iter(CT + "Override")}
    for n in names:
        if n != "[Content_Types].xml" and "/" + n not in overrides and n.rsplit(".", 1)[-1].lower() not in defaults:
            out.append(f"{n}: no content type")
    for p in sorted(overrides):
        if p[1:] not in names:
            out.append(f"content type declared for missing part {p}")
    if "_rels/.rels" not in xml:
        return out + ["_rels/.rels is missing"]
    for n in names:
        if not n.endswith(".rels") or n not in xml:
            continue
        seen = set()
        for r in xml[n].iter(PR + "Relationship"):
            rid = r.get("Id")
            if rid in seen:
                out.append(f"{n}: duplicate relationship id {rid}")
            seen.add(rid)
        part = posixpath.join(posixpath.dirname(posixpath.dirname(n)), posixpath.basename(n)[:-5])
        for rid, (kind, target, ext) in rels_of(xml, part).items():
            if ext and (kind != HYPER or not SAFE.fullmatch(target)):
                out.append(f"{n}: {rid} has an unsafe external target {target!r}")
            elif not ext and target not in names:
                out.append(f"{n}: {rid} points to missing part {target}")
    main = [t for k, t, _ in rels_of(xml, "").values() if k == MAIN]
    if not main or main[0] not in xml:
        return out + ["main document part is missing"]
    main = main[0]
    doc = xml[main]
    if doc.tag != W + "document" or doc.find(W + "body") is None:
        out.append(f"{main}: not a WordprocessingML document")
    rels = rels_of(xml, main)
    for e in doc.iter():
        for k in ("id", "embed", "link"):
            v = e.get(R + k)
            if v is not None and v not in rels:
                out.append(f"{main}: r:{k}={v} has no relationship")
    for e in doc.iter(W + "hyperlink"):
        rid, anchor = e.get(R + "id"), e.get(W + "anchor")
        if (rid is None) == (anchor is None):
            out.append(f"{main}: a hyperlink needs either r:id or w:anchor")
        elif rid in rels and not (rels[rid][0] == HYPER and rels[rid][2]):
            out.append(f"{main}: hyperlink r:id={rid} is not an external hyperlink relationship")
    for e in doc.iter("{http://schemas.openxmlformats.org/drawingml/2006/main}blip"):
        rid = e.get(R + "embed")
        if rid in rels and not (rels[rid][0] == IMAGE and not rels[rid][2]):
            out.append(f"{main}: picture r:embed={rid} is not an image part")
    shapes = [e.get("id") for e in doc.iter(WP + "docPr")]
    if len(shapes) != len(set(shapes)) or not all((x or "").isdigit() for x in shapes):
        out.append(f"{main}: drawing ids are not unique positive numbers")
    parts = {k.rsplit("/", 1)[-1]: xml.get(t) for k, t, _ in rels.values()}
    sheet = parts.get("styles")
    styles = ids(sheet, "style", "styleId")
    if sheet is not None:
        all_ids = [e.get(W + "styleId") for e in sheet.iter(W + "style")]
        if len(all_ids) != len(styles):
            out.append("styles: a style id is defined twice")
        for v in ids(sheet, "basedOn", "val") - styles:
            out.append(f"styles: base style {v} is not defined")
    for tag in ("pStyle", "rStyle", "tblStyle"):
        for v in ids(doc, tag, "val") - styles:
            out.append(f"{main}: style {v} is not defined")
    numbering = parts.get("numbering")
    nums = ids(numbering, "num", "numId")
    for v in ids(doc, "numId", "val") - nums - {"0"}:
        out.append(f"{main}: numbering {v} is not defined")
    if numbering is not None:
        abstracts = ids(numbering, "abstractNum", "abstractNumId")
        for tag, attr in (("abstractNum", "abstractNumId"), ("num", "numId")):
            if len(ids(numbering, tag, attr)) != len(list(numbering.iter(W + tag))):
                out.append(f"numbering: {attr} values are not unique")
        for lvl in numbering.iter(W + "lvl"):
            if lvl.get(W + "ilvl") not in [str(i) for i in range(9)]:
                out.append(f"numbering: level {lvl.get(W + 'ilvl')} is out of range")
        for num in numbering.iter(W + "num"):
            a = num.find(W + "abstractNumId")
            if a is None or a.get(W + "val") not in abstracts:
                out.append(f"numbering {num.get(W + 'numId')} has no abstract definition")
    notes = parts.get("footnotes")
    whole = doc
    if notes is not None:
        name = next(t for k, t, _ in rels.values() if k.endswith("/footnotes"))
        nrels = rels_of(xml, name)
        for e in notes.iter():
            for k in ("id", "embed"):
                v = e.get(R + k)
                if v is not None and v not in nrels:
                    out.append(f"{name}: r:{k}={v} has no relationship")
        for tag in ("pStyle", "rStyle"):
            for v in ids(notes, tag, "val") - styles:
                out.append(f"{name}: style {v} is not defined")
        have = [e.get(W + "id") for e in notes.iter(W + "footnote")]
        if len(have) != len(set(have)):
            out.append(f"{name}: footnote ids are not unique")
        refs = ids(doc, "footnoteReference", "id")
        for v in sorted(refs - set(have)):
            out.append(f"{main}: footnote {v} is not defined")
        for e in notes.iter(W + "footnote"):
            if e.get(W + "type") is None and e.get(W + "id") not in refs:
                out.append(f"{name}: footnote {e.get(W + 'id')} is never referenced")
        whole = etree.Element(W + "all")
        whole.append(deepcopy(doc))
        whole.append(deepcopy(notes))
    elif doc.find(f".//{W}footnoteReference") is not None:
        out.append(f"{main}: footnote references without a footnotes part")
    doc = whole
    open_ = set()
    for e in doc.iter(W + "bookmarkStart", W + "bookmarkEnd"):
        i = e.get(W + "id")
        if e.tag == W + "bookmarkStart":
            open_.add(i)
        elif i not in open_:
            out.append(f"{main}: bookmark {i} ends before it starts")
    out += tables(xml[main], main)
    starts = {}
    for e in doc.iter(W + "bookmarkStart"):
        i, name = e.get(W + "id"), e.get(W + "name") or ""
        if i in starts:
            out.append(f"{main}: bookmark id {i} is used twice")
        if not BOOKMARK.match(name):
            out.append(f"{main}: bookmark name {name!r} breaks Word's rules")
        starts[i] = name.casefold()
    if len(set(starts.values())) != len(starts):
        out.append(f"{main}: bookmark names are not unique")
    ends = ids(doc, "bookmarkEnd", "id")
    for i in sorted(set(starts) ^ ends):
        out.append(f"{main}: bookmark {i} is not paired")
    for v in ids(doc, "hyperlink", "anchor") - {None}:
        if v.casefold() not in set(starts.values()):
            out.append(f"{main}: link to missing bookmark {v}")
    out += fields(doc, main, set(starts.values()))
    return out
