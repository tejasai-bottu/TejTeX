from copy import deepcopy

from docx.enum.section import WD_SECTION_START
from docx.enum.text import WD_LINE_SPACING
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
