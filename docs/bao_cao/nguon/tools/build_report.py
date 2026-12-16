# -*- coding: utf-8 -*-
"""Build the thesis .docx from the content_*.py block lists.

Usage: python -I build_report.py OUT.docx
Fields (TOC, lists, page numbers) are filled afterwards by Word (update_fields.ps1)."""
import io
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import content_c1  # noqa: E402
import content_c2  # noqa: E402
import content_c2b  # noqa: E402
import content_c3  # noqa: E402
import content_c3b  # noqa: E402
import content_end  # noqa: E402
import content_front  # noqa: E402
import refs  # noqa: E402
from docx import Document  # noqa: E402
from docx.enum.section import WD_SECTION  # noqa: E402
from docx.enum.style import WD_STYLE_TYPE  # noqa: E402
from docx.enum.table import WD_TABLE_ALIGNMENT  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX, WD_TAB_ALIGNMENT, WD_TAB_LEADER  # noqa: E402
from docx.image.image import Image as DocxImage  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph as DocxParagraph  # noqa: E402
from docx.shared import Cm, Pt, RGBColor  # noqa: E402
from lxml import etree  # noqa: E402

REPO = Path("d:/lms-ai-tutor-rag/lms-ai-tutor-rag")
IMG_DIRS = [REPO / "docs/bao_cao/so_do/png", REPO / "docs/bao_cao/hinh", REPO / "docs/chuong3/img/p3-06"]
MATH_JS = HERE.parent / "mathconv" / "tex2mml.js"
XSL = Path("C:/Program Files/Microsoft Office/root/Office16/MML2OMML.XSL")
TEXT_W = 16.0
MAX_FIG_H = 20.5
FONT = "Times New Roman"
FOOTER_LEFT = "[Cần điền: họ và tên sinh viên], [Cần điền: lớp]"
HEADER_LEFT = "Đồ án tốt nghiệp Đại học"
CENTER, LEFT, RIGHT, JUSTIFY = (WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT,
                                WD_ALIGN_PARAGRAPH.JUSTIFY)

ALL = (content_front.BLOCKS + content_c1.BLOCKS + content_c2.BLOCKS + content_c2b.BLOCKS + content_c3.BLOCKS
       + content_c3b.BLOCKS + content_end.CONCLUSION + [("refs",)] + content_end.APPENDIX)

REF_RE = re.compile(r"\{([cfte]):([^}]+)\}")
TAG_RE = re.compile(r"(</?(?:i|b|sub|sup)>)")
PH_RE = re.compile(r"(\[Cần điền[^\]]*\])")


def colon_title(s, chap):
    return s.replace(f"CHƯƠNG {chap}. ", f"CHƯƠNG {chap}: ").replace(f"Chương {chap}. ", f"Chương {chap}: ")


# ------------------------------------------------------------------ pass 1: numbering and citations
def block_texts(b):
    k = b[0]
    if k in ("p", "hp", "fh", "h1", "h2", "h3"):
        return [b[1]]
    if k == "bul":
        return list(b[1])
    if k == "fig":
        return [b[2]]
    if k == "tab":
        out = [b[1] or ""] + list(b[3])
        for row in b[4]:
            out += list(row)
        return out
    if k == "sign":
        return list(b[1])
    return []


labels, cited, counters, problems = {}, [], {}, []
chap = None
for b in ALL:
    kind = b[0]
    if kind == "h1":
        chap = b[2]["chap"]
    elif kind == "section" and b[1].get("chap"):
        chap = b[1]["chap"]
    if kind == "fig":
        n = counters[(chap, "f")] = counters.get((chap, "f"), 0) + 1
        labels[("f", b[3])] = f"Hình {chap}.{n}"
    elif kind == "tab" and b[1] and not b[6].get("nocap"):
        n = counters[(chap, "t")] = counters.get((chap, "t"), 0) + 1
        labels[("t", b[2])] = f"Bảng {chap}.{n}"
    elif kind == "eq":
        n = counters[(chap, "e")] = counters.get((chap, "e"), 0) + 1
        labels[("e", b[2])] = f"({chap}.{n})"
    for s in block_texts(b):
        for m in REF_RE.finditer(s or ""):
            if m.group(1) == "c":
                for key in m.group(2).split(","):
                    key = key.strip()
                    if key not in refs.REFS:
                        problems.append(f"unknown reference {key}")
                    elif key not in cited:
                        cited.append(key)

ref_order = (sorted([k for k in cited if refs.REFS[k][0] == "en"], key=lambda k: refs.REFS[k][1])
             + sorted([k for k in cited if refs.REFS[k][0] == "web"], key=lambda k: refs.REFS[k][1]))
refnum = {k: i + 1 for i, k in enumerate(ref_order)}


def compress(nums):
    nums = sorted(set(nums))
    out, i = [], 0
    while i < len(nums):
        j = i
        while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
            j += 1
        out.append(f"{nums[i]}–{nums[j]}" if j - i >= 2 else ", ".join(str(x) for x in nums[i:j + 1]))
        i = j + 1
    return ", ".join(out)


def resolve(s):
    def rep(m):
        t, keys = m.group(1), [k.strip() for k in m.group(2).split(",")]
        if t == "c":
            return "[" + compress([refnum[k] for k in keys if k in refnum]) + "]"
        lab = labels.get((t, keys[0]))
        if lab is None:
            problems.append(f"unresolved {t}:{keys[0]}")
            return f"??{t}:{keys[0]}??"
        return lab
    return REF_RE.sub(rep, s)


# ------------------------------------------------------------------ equations: TeX -> MathML -> OMML
def convert_equations():
    texs = [b[1] for b in ALL if b[0] == "eq"]
    r = subprocess.run(["node", str(MATH_JS)], input=json.dumps(texs).encode("utf-8"), capture_output=True)
    if r.returncode:
        raise RuntimeError(r.stderr.decode("utf-8", "replace"))
    mmls = json.loads(r.stdout.decode("utf-8"))
    xslt = etree.XSLT(etree.parse(str(XSL)))
    out = {}
    for tex, mml in zip(texs, mmls):
        res = xslt(etree.fromstring(mml.encode("utf-8")))
        out[tex] = res.getroot()
    return out


# ------------------------------------------------------------------ low-level helpers
def set_fonts(el_rpr, size=None):
    rfonts = el_rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        el_rpr.insert(0, rfonts)
    for a in list(rfonts.attrib):
        if a.endswith("Theme"):
            del rfonts.attrib[a]
    for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(a), FONT)


def style_font(st, size=None, bold=None, italic=None, color=True):
    st.font.name = FONT
    set_fonts(st.element.get_or_add_rPr())
    if size:
        st.font.size = Pt(size)
    if bold is not None:
        st.font.bold = bold
    if italic is not None:
        st.font.italic = italic
    if color:
        st.font.color.rgb = RGBColor(0, 0, 0)


def para_style(doc, name, base="Normal", size=None, bold=None, italic=None, align=None, before=None, after=None,
               indent=None, keep_next=None, spacing=None, left=None):
    styles = doc.styles
    try:
        st = styles[name]
    except KeyError:
        # Word's own styles (TOC levels, list, header/footer) must not carry customStyle="1",
        # or a TOC update may apply a second, built-in copy instead of ours.
        builtin = name in ("toc 1", "toc 2", "toc 3", "toc 9", "List Bullet", "Header", "Footer")
        st = styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH, builtin=builtin)
        st.base_style = styles[base]
        if name.startswith("toc "):
            st.element.set(qn("w:styleId"), "TOC" + name[4:])
    style_font(st, size, bold, italic)
    pf = st.paragraph_format
    if align is not None:
        pf.alignment = align
    if before is not None:
        pf.space_before = Pt(before)
    if after is not None:
        pf.space_after = Pt(after)
    if indent is not None:
        pf.first_line_indent = Cm(indent)
    if left is not None:
        pf.left_indent = Cm(left)
    if keep_next is not None:
        pf.keep_with_next = keep_next
    if spacing is not None:
        pf.line_spacing = spacing
    return st


def insert_sectpr_child(sectpr, el, before_tags):
    for tag in before_tags:
        found = sectpr.find(qn(tag))
        if found is not None:
            found.addprevious(el)
            return
    sectpr.append(el)


AFTER_PGNUM = ("w:cols", "w:formProt", "w:vAlign", "w:noEndnote", "w:titlePg", "w:textDirection", "w:bidi",
               "w:rtlGutter", "w:docGrid", "w:printerSettings")


def set_page_numbering(sec, fmt=None, start=None):
    sectpr = sec._sectPr
    old = sectpr.find(qn("w:pgNumType"))
    if old is not None:
        sectpr.remove(old)
    if fmt is None and start is None:
        return
    pg = OxmlElement("w:pgNumType")
    if fmt:
        pg.set(qn("w:fmt"), fmt)
    if start is not None:
        pg.set(qn("w:start"), str(start))
    insert_sectpr_child(sectpr, pg, AFTER_PGNUM)


def set_page_border(sec):
    sectpr = sec._sectPr
    b = OxmlElement("w:pgBorders")
    b.set(qn("w:offsetFrom"), "text")
    for side in ("top", "left", "bottom", "right"):
        e = OxmlElement(f"w:{side}")
        e.set(qn("w:val"), "thickThinSmallGap")
        e.set(qn("w:sz"), "24")
        e.set(qn("w:space"), "8")
        e.set(qn("w:color"), "auto")
        b.append(e)
    insert_sectpr_child(sectpr, b, ("w:lnNumType", "w:pgNumType") + AFTER_PGNUM)


def page_setup(sec):
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.top_margin = sec.bottom_margin = Cm(2)
    sec.left_margin, sec.right_margin = Cm(3), Cm(2)
    sec.header_distance = sec.footer_distance = Cm(1)


def add_field(paragraph, instr, placeholder="", size=None):
    def fld(t):
        r = paragraph.add_run()
        fc = OxmlElement("w:fldChar")
        fc.set(qn("w:fldCharType"), t)
        r._r.append(fc)
        return r
    fld("begin")
    r = paragraph.add_run()
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = instr
    r._r.append(it)
    fld("separate")
    r = paragraph.add_run(placeholder)
    if size:
        r.font.size = Pt(size)
    fld("end")


def border(el_ppr_or_tcpr, sides, tag="w:pBdr", val="single", sz="6"):
    bd = OxmlElement(tag)
    for side in sides:
        e = OxmlElement(f"w:{side}")
        e.set(qn("w:val"), val)
        e.set(qn("w:sz"), sz)
        e.set(qn("w:space"), "1")
        e.set(qn("w:color"), "auto")
        bd.append(e)
    el_ppr_or_tcpr.append(bd)


TBLPR_ORDER = ("w:tblStyle", "w:tblpPr", "w:tblOverlap", "w:bidiVisual", "w:tblStyleRowBandSize",
               "w:tblStyleColBandSize", "w:tblW", "w:jc", "w:tblCellSpacing", "w:tblInd", "w:tblBorders",
               "w:shd", "w:tblLayout", "w:tblCellMar", "w:tblLook")


def tblpr_insert(tblpr, el):
    """Put el into tblPr at its schema position (Word is strict about the order)."""
    tag = el.tag
    names = [qn(t) for t in TBLPR_ORDER]
    later = names[names.index(tag) + 1:]
    for child in tblpr:
        if child.tag in later:
            child.addprevious(el)
            return
    tblpr.append(el)


def shade(cell, fill):
    tcpr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear")
    sh.set(qn("w:color"), "auto")
    sh.set(qn("w:fill"), fill)
    tcpr.append(sh)


# ------------------------------------------------------------------ document
class Builder:
    def __init__(self):
        self.doc = Document()
        self.eqs = convert_equations()
        self.setup_styles()
        sec = self.doc.sections[0]
        page_setup(sec)
        set_page_border(sec)
        self.blank_hf(sec)
        self.chap = None
        self.first_block = True

    # ---------------- styles
    def setup_styles(self):
        d = self.doc
        normal = d.styles["Normal"]
        style_font(normal, 13)
        pf = normal.paragraph_format
        pf.alignment = JUSTIFY
        pf.line_spacing = 1.2
        pf.space_before = Pt(3)
        pf.space_after = Pt(3)
        pf.first_line_indent = Cm(1)
        for name, size, bold, italic, align, before, after in (
                ("Heading 1", 14, True, False, CENTER, 0, 12),
                ("Heading 2", 13, True, False, LEFT, 9, 3),
                ("Heading 3", 13, True, True, LEFT, 6, 3)):
            st = para_style(d, name, size=size, bold=bold, italic=italic, align=align, before=before, after=after,
                            indent=0, keep_next=True, spacing=1.2)
            st.paragraph_format.left_indent = Cm(0)
        para_style(d, "Front Title", size=14, bold=True, align=CENTER, before=0, after=12, indent=0, keep_next=True)
        para_style(d, "Run Heading", bold=True, align=LEFT, before=6, after=3, indent=0, keep_next=True)
        para_style(d, "Chu thich hinh", size=12, align=CENTER, before=3, after=9, indent=0)
        para_style(d, "Chu thich bang", size=12, align=CENTER, before=9, after=3, indent=0, keep_next=True)
        para_style(d, "Figure", align=CENTER, before=6, after=0, indent=0, keep_next=True, spacing=1.0)
        eq = para_style(d, "Equation", align=LEFT, before=4, after=4, indent=0)
        eq.paragraph_format.tab_stops.add_tab_stop(Cm(TEXT_W / 2), WD_TAB_ALIGNMENT.CENTER)
        eq.paragraph_format.tab_stops.add_tab_stop(Cm(TEXT_W), WD_TAB_ALIGNMENT.RIGHT)
        para_style(d, "Table Text", size=11, align=LEFT, before=1, after=1, indent=0, spacing=1.0)
        para_style(d, "Cover", align=CENTER, before=0, after=0, indent=0, spacing=1.15)
        para_style(d, "Ref Entry", align=JUSTIFY, before=2, after=2, indent=-1.0, left=1.0)
        para_style(d, "Sign", align=CENTER, before=0, after=0, indent=0, left=8.0)
        lb = para_style(d, "List Bullet", indent=-0.5, left=1.0, before=1, after=1)
        lb.paragraph_format.alignment = JUSTIFY
        for name, bold, left in (("toc 1", True, 0), ("toc 2", True, 0.4), ("toc 3", False, 0.9), ("toc 9", False, 0)):
            st = para_style(d, name, size=12, bold=bold, align=LEFT, before=3 if name == "toc 1" else 0, after=0,
                            indent=0, left=left, spacing=1.15)
            st.paragraph_format.tab_stops.add_tab_stop(Cm(TEXT_W), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
            st.paragraph_format.right_indent = Cm(1.0)
        for name in ("Header", "Footer"):
            para_style(d, name, size=10, indent=0, before=0, after=0, spacing=1.0)

    # ---------------- inline text
    def rich(self, p, s, size=None, bold=False, italic=False):
        s = resolve(s or "")
        st = {"i": italic, "b": bold, "sub": False, "sup": False}
        for tok in TAG_RE.split(s):
            if not tok:
                continue
            m = re.fullmatch(r"<(/?)(i|b|sub|sup)>", tok)
            if m:
                st[m.group(2)] = m.group(1) == ""
                continue
            text = tok.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
            for part in PH_RE.split(text):
                if not part:
                    continue
                r = p.add_run(part)
                if st["b"]:
                    r.bold = True
                if st["i"]:
                    r.italic = True
                if st["sub"]:
                    r.font.subscript = True
                if st["sup"]:
                    r.font.superscript = True
                if size:
                    r.font.size = Pt(size)
                if PH_RE.fullmatch(part):
                    r.font.highlight_color = WD_COLOR_INDEX.YELLOW
        return p

    def para(self, text, style="Normal", **kw):
        p = self.doc.add_paragraph(style=style)
        self.rich(p, text, **kw)
        return p

    # ---------------- sections, headers, footers
    def blank_hf(self, sec):
        sec.header.is_linked_to_previous = False
        sec.footer.is_linked_to_previous = False
        for part in (sec.header, sec.footer):
            for p in part.paragraphs:
                for r in list(p.runs):
                    r._r.getparent().remove(r._r)

    def set_hf(self, sec, right_text):
        hdr = sec.header
        hdr.is_linked_to_previous = False
        for p in list(hdr.paragraphs):
            p._p.getparent().remove(p._p)
        for t in list(hdr.tables):
            t._tbl.getparent().remove(t._tbl)
        tbl = hdr.add_table(1, 2, Cm(TEXT_W))
        tbl.autofit = False
        widths = (Cm(4.2), Cm(TEXT_W - 4.2))
        for j, w in enumerate(widths):
            tbl.columns[j].width = w
        for j, (txt, al) in enumerate(((HEADER_LEFT, LEFT), (right_text, RIGHT))):
            c = tbl.cell(0, j)
            c.width = widths[j]
            p = c.paragraphs[0]
            p.style = self.doc.styles["Header"]
            p.alignment = al
            r = p.add_run(txt)
            r.italic = True
            r.font.size = Pt(10)
        bd = OxmlElement("w:tblBorders")
        b = OxmlElement("w:bottom")
        for a, v in (("w:val", "single"), ("w:sz", "6"), ("w:space", "0"), ("w:color", "auto")):
            b.set(qn(a), v)
        bd.append(b)
        tblpr_insert(tbl._tbl.tblPr, bd)
        tail = hdr.add_paragraph(style="Header")
        tail.paragraph_format.space_after = Pt(0)
        r = tail.add_run("")
        r.font.size = Pt(2)
        tail.paragraph_format.line_spacing = Pt(2)
        ftr = sec.footer
        ftr.is_linked_to_previous = False
        p = ftr.paragraphs[0]
        for r in list(p.runs):
            r._r.getparent().remove(r._r)
        p.style = self.doc.styles["Footer"]
        p.paragraph_format.tab_stops.add_tab_stop(Cm(TEXT_W), WD_TAB_ALIGNMENT.RIGHT)
        border(p._p.get_or_add_pPr(), ("top",))
        self.rich(p, FOOTER_LEFT, size=10, italic=True)
        r = p.add_run("\t")
        add_field(p, " PAGE ", "1", size=10)

    def new_section(self, num=None, start=None, header=None, nohf=False):
        sec = self.doc.add_section(WD_SECTION.NEW_PAGE)
        page_setup(sec)
        old = sec._sectPr.find(qn("w:pgBorders"))
        if old is not None:
            sec._sectPr.remove(old)
        set_page_numbering(sec, num, start)
        if nohf:
            self.blank_hf(sec)
        else:
            self.set_hf(sec, header or "")
        return sec

    # ---------------- blocks
    def cover(self, variant):
        c = content_front.COVER

        def line(text, size, bold=False, italic=False, align=CENTER, before=0, after=0, left=0.0):
            p = self.doc.add_paragraph(style="Cover")
            p.alignment = align
            p.paragraph_format.space_before = Pt(before)
            p.paragraph_format.space_after = Pt(after)
            if left:
                p.paragraph_format.left_indent = Cm(left)
            self.rich(p, text, size=size, bold=bold, italic=italic)
            return p

        line(c["ministry"], 13, bold=True)
        line(c["school"], 14, bold=True)
        line("――――――――――", 13, after=6)
        line(c["logo"], 13, before=40, after=40)
        line(c["kind"], 18, bold=True, after=36)
        line("Đề tài:", 14, bold=True, italic=True, align=LEFT, left=0.5)
        line(c["title"], 16, bold=True, before=8)
        line("<b>Giảng viên hướng dẫn:</b> " + c["advisor"], 13, align=LEFT, before=70, left=1.0)
        line("<b>Nhóm sinh viên thực hiện:</b>", 13, align=LEFT, before=8, left=1.0)
        for msv, name in c["students"]:
            line(f"Mã SV: {msv}      Họ và tên: {name}", 13, align=LEFT, before=3, left=1.5)
        line(c["place"], 13, bold=True, before=90)

    def heading(self, text, level):
        p = self.doc.add_paragraph(style=f"Heading {level}")
        self.rich(p, text)
        return p

    def table(self, b):
        _, caption, key, headers, rows, widths, opts = b
        fs = opts.get("fs", 11)
        if caption and not opts.get("nocap"):
            cp = self.doc.add_paragraph(style="Chu thich bang")
            r = cp.add_run(labels[("t", key)] + ". ")
            r.bold = True
            self.rich(cp, caption)
        t = self.doc.add_table(rows=1 + len(rows), cols=len(headers))
        t.style = self.doc.styles["Table Grid"]
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        tblpr = t._tbl.tblPr
        lay = OxmlElement("w:tblLayout")
        lay.set(qn("w:type"), "fixed")
        tblpr_insert(tblpr, lay)
        for j, w in enumerate(widths):
            t.columns[j].width = Cm(w)
        for i, row in enumerate(t.rows):
            trpr = row._tr.get_or_add_trPr()
            cs = OxmlElement("w:cantSplit")
            trpr.append(cs)
            if i == 0:
                th = OxmlElement("w:tblHeader")
                trpr.append(th)
        center_all = opts.get("center")
        for j, h in enumerate(headers):
            c = t.cell(0, j)
            c.width = Cm(widths[j])
            p = c.paragraphs[0]
            p.style = self.doc.styles["Table Text"]
            p.alignment = CENTER
            self.rich(p, h, size=fs, bold=True)
            p.paragraph_format.keep_with_next = True
            shade(c, "E7E6E6")
        for i, row in enumerate(rows):
            last = opts.get("bold_last") and i == len(rows) - 1
            for j, v in enumerate(row):
                c = t.cell(i + 1, j)
                c.width = Cm(widths[j])
                lines = v.split("\n")
                cell_bold = bool(last) or (opts.get("bold_col0") and j == 0)
                cell_align = CENTER if (center_all or (len(lines) == 1 and len(v) <= 6 and j > 0)) else LEFT
                for li, line in enumerate(lines):
                    p = c.paragraphs[0] if li == 0 else c.add_paragraph(style="Table Text")
                    p.style = self.doc.styles["Table Text"]
                    p.alignment = cell_align
                    self.rich(p, line, size=fs, bold=cell_bold)
                    if len(rows) <= 6 and not opts.get("allow_split") and i < len(rows) - 1:
                        p.paragraph_format.keep_with_next = True
        # a little air after the table
        sp = self.doc.add_paragraph(style="Normal")
        sp.paragraph_format.space_before = Pt(0)
        sp.paragraph_format.space_after = Pt(0)
        sp.paragraph_format.line_spacing = Pt(6)

    def figure(self, b):
        _, fname, caption, key, width = b
        path = next((d / fname for d in IMG_DIRS if (d / fname).exists()), None)
        if path is None:
            problems.append(f"missing image {fname}")
            self.para(f"[Thiếu hình {fname}]")
            return
        img = DocxImage.from_file(str(path))
        ratio = img.px_height / img.px_width
        w = min(width, TEXT_W)
        if w * ratio > MAX_FIG_H:
            w = MAX_FIG_H / ratio
        p = self.doc.add_paragraph(style="Figure")
        p.add_run().add_picture(str(path), width=Cm(w))
        cp = self.doc.add_paragraph(style="Chu thich hinh")
        r = cp.add_run(labels[("f", key)] + ". ")
        r.bold = True
        self.rich(cp, caption)

    def equation(self, b):
        _, tex, key = b
        p = self.doc.add_paragraph(style="Equation")
        p.add_run("\t")
        import copy
        p._p.append(copy.deepcopy(self.eqs[tex]))
        p.add_run("\t" + labels[("e", key)])

    def references(self):
        self.new_section("decimal", None, "Tài liệu tham khảo")
        self.front_title("TÀI LIỆU THAM KHẢO", True)
        groups = (("en", "Tiếng Anh"), ("web", "Danh mục các Website tham khảo"))
        for g, title in groups:
            keys = [k for k in ref_order if refs.REFS[k][0] == g]
            if not keys:
                continue
            self.para(title, style="Run Heading")
            for k in keys:
                p = self.doc.add_paragraph(style="Ref Entry")
                p.paragraph_format.tab_stops.add_tab_stop(Cm(1.0))
                p.add_run(f"[{refnum[k]}]\t")
                self.rich(p, refs.REFS[k][2])

    def front_title(self, text, toc):
        style = "Heading 1" if toc else "Front Title"
        p = self.doc.add_paragraph(style=style)
        self.rich(p, text)
        return p

    def field_host(self):
        """Paragraph that holds a TOC field. After Word fills the field, this paragraph's mark is
        the empty line that closes the list; keep it 1 pt tall so it never spills onto a page alone."""
        p = self.doc.add_paragraph(style="Normal")
        pf = p.paragraph_format
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)
        pf.line_spacing = Pt(1)
        pf.first_line_indent = Cm(0)
        ppr = p._p.get_or_add_pPr()
        rpr = OxmlElement("w:rPr")
        sz = OxmlElement("w:sz")
        sz.set(qn("w:val"), "2")
        rpr.append(sz)
        ppr.append(rpr)
        return p

    def run(self):
        pending = None
        for b in ALL:
            k = b[0]
            if k == "pagebreak":
                pending = len(self.doc.element.body) - 1   # new elements go before the body sectPr
                continue
            self.dispatch(b, k)
            if pending is not None:
                for el in list(self.doc.element.body)[pending:]:
                    if el.tag == qn("w:p"):
                        DocxParagraph(el, None).paragraph_format.page_break_before = True
                        break
                pending = None
        return self.doc

    def dispatch(self, b, k):
        if True:
            if k == "cover":
                self.cover(b[1])
            elif k == "section":
                o = b[1]
                if o.get("chap"):
                    self.chap = o["chap"]
                self.new_section(o.get("num"), o.get("start"), o.get("header"), nohf=o.get("nohf", False))
            elif k == "fh":
                self.front_title(b[1], b[2].get("toc", True))
            elif k == "hp":
                self.para(b[1], style="Run Heading")
            elif k == "h1":
                o = b[2]
                self.chap = o["chap"]
                self.new_section("decimal", None, colon_title(o["header"], o["chap"]))
                self.heading(colon_title(b[1], o["chap"]), 1)
            elif k == "h2":
                self.heading(b[1], 2)
            elif k == "h3":
                self.heading(b[1], 3)
            elif k == "p":
                opts = b[2] if len(b) > 2 else {}
                p = self.para(b[1])
                if opts.get("center"):
                    p.alignment = CENTER
                    p.paragraph_format.first_line_indent = Cm(0)
                if opts.get("keep_with_next"):
                    p.paragraph_format.keep_with_next = True
            elif k == "bul":
                for item in b[1]:
                    self.para(item, style="List Bullet")
            elif k == "tab":
                self.table(b)
            elif k == "fig":
                self.figure(b)
            elif k == "eq":
                self.equation(b)
            elif k == "sign":
                for i, line in enumerate(b[1]):
                    p = self.para(line, style="Sign", bold=(i == 1), italic=(i != 1))
                    if i == 0:
                        p.paragraph_format.space_before = Pt(18)
            elif k == "toc":
                p = self.field_host()
                add_field(p, 'TOC \\o "1-3" \\h \\z \\u', "Mục lục sẽ được cập nhật.")
            elif k == "tof":
                p = self.field_host()
                style = "Chu thich hinh" if b[1] == "figure" else "Chu thich bang"
                add_field(p, f'TOC \\h \\z \\t "{style},9"', "Danh mục sẽ được cập nhật.")
            elif k == "refs":
                self.references()
            else:
                problems.append(f"unknown block {k}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    out = Path(sys.argv[1])
    doc = Builder().run()
    doc.core_properties.title = content_front.TITLE.capitalize()
    doc.core_properties.author = ""
    doc.save(str(out))
    figs = {c: n for (c, t), n in counters.items() if t == "f"}
    tabs = {c: n for (c, t), n in counters.items() if t == "t"}
    eqs = {c: n for (c, t), n in counters.items() if t == "e"}
    print("figures", figs)
    print("tables", tabs)
    print("equations", eqs)
    print("references", len(ref_order))
    print("problems", problems if problems else "none")


if __name__ == "__main__":
    main()
