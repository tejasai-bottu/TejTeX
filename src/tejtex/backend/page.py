from copy import deepcopy

from docx.enum.section import WD_SECTION_START
from docx.enum.text import WD_LINE_SPACING, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt

BEFORE = ["writeProtection", "view", "zoom", "removePersonalInformation", "removeDateAndTime", "doNotDisplayPageBoundaries",
          "displayBackgroundShape", "printPostScriptOverText", "printFractionalCharacterWidth", "printFormsData",
          "embedTrueTypeFonts", "embedSystemFonts", "saveSubsetFonts", "saveFormsData"]


def setup(d, g):
    s = d.sections[0]
    s.page_width, s.page_height = Pt(g.width), Pt(g.height)
    s.top_margin, s.bottom_margin = Pt(g.top), Pt(g.bottom)
    s.left_margin, s.right_margin = Pt(g.left), Pt(g.right)
    s.header_distance, s.footer_distance = Pt(g.header), Pt(g.footer)
    s.gutter = 0
    if g.mirror:
        mirror(d.settings.element)
    if g.furniture:
        furnish(d, g)


def furnish(d, g):
    f = g.furniture
    s = d.sections[0]
    s.different_first_page_header_footer = f.first
    d.settings.odd_and_even_pages_header_footer = f.even
    width = g.width - g.left - g.right
    for region in ("head", "foot"):
        group = getattr(f, region)
        if not any(group.values()):
            continue
        kinds = [("odd", "header" if region == "head" else "footer")]
        if f.first:
            kinds.append(("first", "first_page_" + kinds[0][1]))
        if f.even:
            kinds.append(("even", "even_page_" + kinds[0][1]))
        for key, attr in kinds:
            box = getattr(s, attr)
            box.is_linked_to_previous = False
            lines = group.get(key) or []
            p = box.paragraphs[0]
            for i, ln in enumerate(lines):
                if i:
                    p = box.add_paragraph()
                line(p, ln, width)
    if f.fmt != "decimal":
        n = OxmlElement("w:pgNumType")
        n.set(qn("w:fmt"), f.fmt)
        s._sectPr.find(qn("w:cols")).addprevious(n)


def line(p, parts, width):
    pf = p.paragraph_format
    pf.space_before = pf.space_after = Pt(0)
    slots = [[x for x in parts if x.align == a] for a in ("left", "center", "right")]
    for t in p.style.paragraph_format.tab_stops:
        pf.tab_stops.add_tab_stop(t.position, WD_TAB_ALIGNMENT.CLEAR)
    if slots[1]:
        pf.tab_stops.add_tab_stop(Pt(width / 2), WD_TAB_ALIGNMENT.CENTER)
    if slots[2]:
        pf.tab_stops.add_tab_stop(Pt(width), WD_TAB_ALIGNMENT.RIGHT)
    for i, xs in enumerate(slots):
        if i and xs:
            p.add_run("\t")
        for x in xs:
            if x.before:
                look(p.add_run(x.before), x)
            if x.page:
                fld = OxmlElement("w:fldSimple")
                fld.set(qn("w:instr"), " PAGE ")
                r = OxmlElement("w:r")
                fld.append(r)
                p._p.append(fld)
                t = OxmlElement("w:t")
                t.text = "1"
                rpr = OxmlElement("w:rPr")
                r.append(rpr)
                r.append(t)
                size = OxmlElement("w:sz")
                size.set(qn("w:val"), str(int(x.size * 2)))
                fonts = OxmlElement("w:rFonts")
                for k in ("ascii", "hAnsi", "cs"):
                    fonts.set(qn("w:" + k), x.font)
                rpr.append(fonts)
                rpr.append(size)
            if x.after:
                look(p.add_run(x.after), x)


def look(r, x):
    r.font.name = x.font
    r.font.size = Pt(x.size)


def mirror(st):
    if st.find(qn("w:mirrorMargins")) is not None:
        return
    pos = 0
    for i, k in enumerate(st):
        if k.tag.split("}")[1] in BEFORE:
            pos = i + 1
    st.insert(pos, OxmlElement("w:mirrorMargins"))


def cols(sect, n, gap):
    c = sect.find(qn("w:cols"))
    if c is None:
        c = OxmlElement("w:cols")
        sect.insert_element_before(c, "w:formProt", "w:vAlign", "w:noEndnote", "w:titlePg", "w:textDirection", "w:bidi",
                                   "w:rtlGutter", "w:docGrid", "w:printerSettings", "w:sectPrChange")
    c.set(qn("w:num"), str(n))
    c.set(qn("w:space"), str(int(round(gap * 20))))


def split(d):
    body = d.element.body
    kids = [k for k in body if k.tag != qn("w:sectPr")]
    if kids and kids[-1].tag == qn("w:p"):
        p = kids[-1]
    else:
        q = d.add_paragraph()
        q.paragraph_format.line_spacing = Pt(1)
        q.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        p = q._p
    s = deepcopy(body.sectPr)
    cols(s, 1, 0)
    p.get_or_add_pPr().insert_element_before(s, "w:pPrChange")
    d.sections[-1].start_type = WD_SECTION_START.CONTINUOUS


def last(d, g):
    cols(d.element.body.sectPr, g.columns, g.gap)
