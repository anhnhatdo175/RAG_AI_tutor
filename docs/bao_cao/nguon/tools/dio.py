"""Tiny helper to write draw.io (mxGraph) diagrams from Python with absolute coordinates."""
from __future__ import annotations

import html
import itertools
import re
from pathlib import Path

FONT = "Arial"

# The report is printed in black and white: save() turns every chromatic colour into white, grey or black.
MONO = True
_COLOR_RE = re.compile(r"(fillColor|strokeColor|fontColor|swimlaneFillColor|labelBackgroundColor|gradientColor)"
                       r"=#([0-9A-Fa-f]{6})")
_FILL_KEYS = {"fillColor", "swimlaneFillColor", "labelBackgroundColor", "gradientColor"}


def _mono(m: re.Match) -> str:
    key, hexv = m.group(1), m.group(2)
    r, g, b = (int(hexv[i:i + 2], 16) for i in (0, 2, 4))
    if max(r, g, b) - min(r, g, b) < 6:       # already grey
        return m.group(0)
    if key in _FILL_KEYS:
        lum = round(0.299 * r + 0.587 * g + 0.114 * b)
        return f"{key}=#FFFFFF" if lum >= 200 else f"{key}=#{lum:02X}{lum:02X}{lum:02X}"
    return f"{key}=#333333" if key == "strokeColor" else f"{key}=#000000"

# fill, stroke (draw.io standard palette)
PAL = {
    "l1": ("#DAE8FC", "#6C8EBF"),   # Tầng 1 hồ sơ người học
    "l2": ("#D5E8D4", "#82B366"),   # Tầng 2 kho tri thức
    "l3": ("#FFE6CC", "#D79B00"),   # Tầng 3 truy xuất
    "l4": ("#E1D5E7", "#9673A6"),   # Tầng 4 gợi ý / ZPD
    "l5": ("#FFF2CC", "#D6B656"),   # Tầng 5 sinh / Socratic
    "l6": ("#F8CECC", "#B85450"),   # Tầng 6 chấm / cập nhật
    "gray": ("#F5F5F5", "#666666"),
    "white": ("#FFFFFF", "#333333"),
    "teal": ("#D0F0EF", "#3A8F8B"),
    "dark": ("#E6E6E6", "#4D4D4D"),
}


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def style(**kw) -> str:
    return "".join(f"{k}={v};" for k, v in kw.items())


class Diagram:
    def __init__(self, name: str, font_size: int = 12):
        self.name = name
        self.cells: list[str] = []
        self._ids = itertools.count(2)
        self.fs = font_size
        self.maxx = 0
        self.maxy = 0
        self.geo = {}

    # ------------------------------------------------------------------ basics
    def _id(self, prefix="c"):
        return f"{prefix}{next(self._ids)}"

    def _track(self, x, y, w, h):
        self.maxx = max(self.maxx, x + w)
        self.maxy = max(self.maxy, y + h)

    def P(self, cid, fx, fy):
        """Absolute point at relative position (fx, fy) of a top-level cell."""
        x, y, w, h = self.geo[cid]
        return (round(x + fx * w, 2), round(y + fy * h, 2))

    def G(self, cid):
        return self.geo[cid]

    def raw_vertex(self, x, y, w, h, value, st, parent="1", cid=None):
        cid = cid or self._id("v")
        if parent == "1":
            self.geo[cid] = (x, y, w, h)
        self.cells.append(
            f'<mxCell id="{cid}" value="{esc(value)}" style="{st}" vertex="1" parent="{parent}">'
            f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')
        if parent == "1":
            self._track(x, y, w, h)
        return cid

    def base(self, fs=None, bold=False, italic=False, align="center", valign="middle", wrap=True):
        fstyle = (1 if bold else 0) + (2 if italic else 0)
        s = dict(html=1, fontFamily=FONT, fontSize=fs or self.fs, fontStyle=fstyle, align=align,
                 verticalAlign=valign)
        if wrap:
            s["whiteSpace"] = "wrap"
        return s

    # ------------------------------------------------------------------ shapes
    def box(self, x, y, w, h, text, pal="white", rounded=True, fs=None, bold=False, italic=False, align="center",
            valign="middle", dashed=False, sw=1.2, extra="", shadow=False, arc=8, spacing=4):
        fill, stroke = PAL[pal] if isinstance(pal, str) else pal
        s = self.base(fs, bold, italic, align, valign)
        s.update(rounded=1 if rounded else 0, arcSize=arc, absoluteArcSize=1, fillColor=fill, strokeColor=stroke,
                 strokeWidth=sw, spacing=spacing)
        if dashed:
            s.update(dashed=1, dashPattern="6 4")
        if shadow:
            s["shadow"] = 1
        return self.raw_vertex(x, y, w, h, text, style(**s) + extra)

    def text(self, x, y, w, h, text, fs=None, bold=False, italic=False, align="center", valign="middle",
             color="#000000", extra=""):
        s = self.base(fs, bold, italic, align, valign)
        s.update(text=None, strokeColor="none", fillColor="none", fontColor=color)
        st = "text;" + style(**{k: v for k, v in s.items() if k != "text"}) + extra
        return self.raw_vertex(x, y, w, h, text, st)

    def group(self, x, y, w, h, title, pal="gray", fs=None, dashed=False, title_h=26, align="left", sw=1.2,
              bold=True, rounded=True, title_fill=None, italic=False):
        """A titled container drawn as background (title at top-left)."""
        fill, stroke = PAL[pal] if isinstance(pal, str) else pal
        s = self.base(fs or self.fs, bold, italic, align, "top")
        s.update(rounded=1 if rounded else 0, arcSize=10, absoluteArcSize=1, fillColor=fill, strokeColor=stroke,
                 strokeWidth=sw, spacingLeft=10, spacingTop=4, container=0)
        if dashed:
            s.update(dashed=1, dashPattern="8 4")
        return self.raw_vertex(x, y, w, h, title, style(**s))

    def ellipse(self, x, y, w, h, text, pal="white", fs=None, bold=False, extra=""):
        fill, stroke = PAL[pal] if isinstance(pal, str) else pal
        s = self.base(fs, bold)
        s.update(ellipse=None, fillColor=fill, strokeColor=stroke, strokeWidth=1.2)
        st = "ellipse;" + style(**{k: v for k, v in s.items() if k != "ellipse"}) + extra
        return self.raw_vertex(x, y, w, h, text, st)

    def rhombus(self, x, y, w, h, text, pal="white", fs=None):
        fill, stroke = PAL[pal] if isinstance(pal, str) else pal
        s = self.base(fs)
        s.update(fillColor=fill, strokeColor=stroke, strokeWidth=1.2)
        return self.raw_vertex(x, y, w, h, text, "rhombus;" + style(**s))

    def cylinder(self, x, y, w, h, text, pal="gray", fs=None, bold=False):
        fill, stroke = PAL[pal] if isinstance(pal, str) else pal
        s = self.base(fs, bold)
        s.update(shape="cylinder3", boundedLbl=1, backgroundOutline=1, size=10, fillColor=fill, strokeColor=stroke,
                 strokeWidth=1.2)
        return self.raw_vertex(x, y, w, h, text, style(**s))

    def doc(self, x, y, w, h, text, pal="white", fs=None):
        fill, stroke = PAL[pal] if isinstance(pal, str) else pal
        s = self.base(fs)
        s.update(shape="note", size=12, fillColor=fill, strokeColor=stroke, strokeWidth=1.2)
        return self.raw_vertex(x, y, w, h, text, style(**s))

    def cube(self, x, y, w, h, text, pal="gray", fs=None, bold=True, valign="top", align="center"):
        fill, stroke = PAL[pal] if isinstance(pal, str) else pal
        s = self.base(fs, bold, False, align, valign)
        s.update(shape="cube", size=12, boundedLbl=1, backgroundOutline=1, darkOpacity=0.05, darkOpacity2=0.1,
                 fillColor=fill, strokeColor=stroke, strokeWidth=1.2, spacingTop=6)
        return self.raw_vertex(x, y, w, h, text, style(**s))

    def cloud(self, x, y, w, h, text, pal="white", fs=None, bold=False):
        fill, stroke = PAL[pal] if isinstance(pal, str) else pal
        s = self.base(fs, bold)
        s.update(shape="cloud", fillColor=fill, strokeColor=stroke, strokeWidth=1.2)
        return self.raw_vertex(x, y, w, h, text, "ellipse;" + style(**s))

    def actor(self, x, y, text, w=34, h=60, fs=None):
        s = self.base(fs, False, False, "center", "top")
        s.update(shape="umlActor", verticalLabelPosition="bottom", labelPosition="center", outlineConnect=0,
                 fillColor="#FFFFFF", strokeColor="#333333", strokeWidth=1.4)
        return self.raw_vertex(x, y, w, h, text, style(**s))

    def circle(self, x, y, d, fill="#000000"):
        return self.raw_vertex(x, y, d, d, "", f"ellipse;html=1;fillColor={fill};strokeColor={fill};")

    def end_state(self, x, y, d=26):
        return self.raw_vertex(x, y, d, d, "",
                               "ellipse;html=1;shape=endState;fillColor=#000000;strokeColor=#000000;")

    def hline(self, x1, x2, y, color="#999999", dashed=True, sw=1):
        st = f"endArrow=none;html=1;strokeColor={color};strokeWidth={sw};" + ("dashed=1;" if dashed else "")
        return self.free_edge(x1, y, x2, y, "", st)

    # UML class / ERD table as stack swimlane
    def uml(self, x, y, w, name, rows: list[str], methods: list[str] | None = None, pal="white", fs=None,
            row_h=18, head_h=28, stereotype=None, mono=False):
        fs = fs or self.fs - 1
        fill, stroke = PAL[pal] if isinstance(pal, str) else pal
        n_rows = len(rows) + (len(methods) if methods else 0)
        h = head_h + n_rows * row_h + (8 if methods is not None else 0) + 6
        title = name if not stereotype else f"«{stereotype}»<br>{name}"
        st = style(swimlane=None, fontStyle=1, align="center", verticalAlign="top", childLayout="stackLayout",
                   horizontal=1, startSize=head_h, horizontalStack=0, resizeParent=1, resizeParentMax=0,
                   resizeLast=0, collapsible=0, marginBottom=0, html=1, whiteSpace="wrap", fontFamily=FONT,
                   fontSize=fs + 1, fillColor=fill, strokeColor=stroke, swimlaneFillColor="#FFFFFF",
                   strokeWidth=1.2, rounded=0)
        st = st.replace("swimlane=None;", "swimlane;")
        cid = self.raw_vertex(x, y, w, h, title, st)
        yy = head_h
        ff = "Consolas" if mono else FONT
        rst = style(text=None, strokeColor="none", fillColor="none", align="left", verticalAlign="middle",
                    spacingLeft=6, spacingRight=4, overflow="hidden", rotatable=0, html=1, whiteSpace="wrap",
                    fontFamily=ff, fontSize=fs).replace("text=None;", "text;")
        for r in rows:
            self.raw_vertex(0, yy, w, row_h, r, rst, parent=cid)
            yy += row_h
        if methods is not None:
            self.raw_vertex(0, yy, w, 8, "", "line;strokeWidth=1;fillColor=none;align=left;verticalAlign=middle;"
                                             "spacingTop=-1;spacingLeft=3;spacingRight=3;rotatable=0;"
                                             "labelPosition=right;points=[];portConstraint=eastwest;"
                                             f"strokeColor={stroke};", parent=cid)
            yy += 8
            for m in methods:
                self.raw_vertex(0, yy, w, row_h, m, rst, parent=cid)
                yy += row_h
        self._track(x, y, w, h)
        return cid, h

    # ------------------------------------------------------------------ edges
    def edge(self, s, t, label="", st="", pts=None, exit=None, entry=None, fs=None, dashed=False,
             arrow="block", end_fill=1, color="#333333", sw=1.3, start_arrow=None, label_bg=True, curved=False,
             orth=False, lpos=None, loff=None):
        e = dict(html=1, fontFamily=FONT, fontSize=fs or self.fs - 1, rounded=1, endArrow=arrow, endFill=end_fill,
                 strokeColor=color, strokeWidth=sw, jettySize="auto", orthogonalLoop=1)
        if orth:
            e["edgeStyle"] = "orthogonalEdgeStyle"
        if curved:
            e["curved"] = 1
        if dashed:
            e.update(dashed=1, dashPattern="6 4")
        if start_arrow:
            e.update(startArrow=start_arrow, startFill=1 if start_arrow in ("block", "classic", "diamond") else 0)
        if label_bg:
            e["labelBackgroundColor"] = "#FFFFFF"
        if exit:
            e.update(exitX=exit[0], exitY=exit[1], exitDx=0, exitDy=0)
        if entry:
            e.update(entryX=entry[0], entryY=entry[1], entryDx=0, entryDy=0)
        stl = style(**e) + st
        cid = self._id("e")
        geo = '<mxGeometry relative="1" as="geometry"'
        inner = ""
        if lpos is not None:
            geo = f'<mxGeometry x="{lpos}" relative="1" as="geometry"'
        if loff is not None:
            inner += f'<mxPoint x="{loff[0]}" y="{loff[1]}" as="offset"/>'
        if pts:
            inner += "<Array as=\"points\">" + "".join(f'<mxPoint x="{px}" y="{py}"/>' for px, py in pts) + "</Array>"
        self.cells.append(
            f'<mxCell id="{cid}" value="{esc(label)}" style="{stl}" edge="1" parent="1" source="{s}" target="{t}">'
            f'{geo}>{inner}</mxGeometry></mxCell>')
        return cid

    def free_edge(self, x1, y1, x2, y2, label="", st="", pts=None, fs=None, lpos=None, loff=None):
        cid = self._id("f")
        base = f"html=1;fontFamily={FONT};fontSize={fs or self.fs - 1};"
        geo = '<mxGeometry relative="1" as="geometry"' if lpos is None else \
            f'<mxGeometry x="{lpos}" relative="1" as="geometry"'
        inner = f'<mxPoint x="{x1}" y="{y1}" as="sourcePoint"/><mxPoint x="{x2}" y="{y2}" as="targetPoint"/>'
        if loff is not None:
            inner += f'<mxPoint x="{loff[0]}" y="{loff[1]}" as="offset"/>'
        if pts:
            inner += "<Array as=\"points\">" + "".join(f'<mxPoint x="{px}" y="{py}"/>' for px, py in pts) + "</Array>"
        self.cells.append(f'<mxCell id="{cid}" value="{esc(label)}" style="{base}{st}" edge="1" parent="1">'
                          f'{geo}>{inner}</mxGeometry></mxCell>')
        self._track(min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1))
        return cid

    def arrow(self, x1, y1, x2, y2, label="", dashed=False, color="#333333", sw=1.3, open_arrow=False, pts=None,
              fs=None, label_above=True, lpos=None, loff=None, bg=True):
        st = (f"endArrow={'open' if open_arrow else 'block'};endFill={0 if open_arrow else 1};"
              f"strokeColor={color};strokeWidth={sw};rounded=1;")
        if bg:
            st += "labelBackgroundColor=#FFFFFF;"
        if dashed:
            st += "dashed=1;dashPattern=6 4;"
        if label_above:
            st += "verticalAlign=bottom;"
        return self.free_edge(x1, y1, x2, y2, label, st, pts=pts, fs=fs, lpos=lpos, loff=loff)

    # ------------------------------------------------------------------ output
    def save(self, path: Path, pad=20):
        w = int(self.maxx + pad)
        h = int(self.maxy + pad)
        body = "".join(self.cells)
        if MONO:
            body = _COLOR_RE.sub(_mono, body)
        xml = (f'<mxfile host="drawio" agent="lmsrag-report" version="24.0.0">'
               f'<diagram name="{esc(self.name)}" id="{esc(self.name)}">'
               f'<mxGraphModel dx="{w}" dy="{h}" grid="1" gridSize="10" guides="1" tooltips="1" connect="1" '
               f'arrows="1" fold="1" page="1" pageScale="1" pageWidth="{w}" pageHeight="{h}" math="0" shadow="0">'
               f'<root><mxCell id="0"/><mxCell id="1" parent="0"/>{body}</root></mxGraphModel></diagram></mxfile>')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(xml, encoding="utf-8")
        return path


class Seq:
    """Sequence diagram helper on top of Diagram: lifelines at fixed x, messages at increasing y."""

    def __init__(self, d: Diagram, top=20, head_h=46, gap=34):
        self.d = d
        self.top = top
        self.head_h = head_h
        self.x: dict[str, float] = {}
        self.parts: list[tuple] = []
        self.y = top + head_h + 24
        self.gap = gap

    def part(self, key, x, label, kind="box", w=120, pal="white"):
        self.x[key] = x
        self.parts.append((key, x, label, kind, w, pal))

    def step(self, dy=None):
        self.y += dy if dy is not None else self.gap
        return self.y

    def msg(self, a, b, label, ret=False, dy=None, fs=None):
        y = self.y
        x1, x2 = self.x[a], self.x[b]
        if a == b:  # self call
            self.d.free_edge(x1 + 4, y, x1 + 4, y + 18, label,
                             "endArrow=block;endFill=1;rounded=0;align=left;spacingLeft=6;verticalAlign=middle;"
                             "strokeColor=#333333;strokeWidth=1.2;labelBackgroundColor=none;",
                             pts=[(x1 + 34, y), (x1 + 34, y + 18)], fs=fs)
            self.y += (dy if dy is not None else self.gap) + 14
            return y
        off = 5 if x2 > x1 else -5
        self.d.arrow(x1 + off, y, x2 - off, y, label, dashed=ret, open_arrow=ret, fs=fs, sw=1.2, bg=True)
        self.y += dy if dy is not None else self.gap
        return y

    def frame(self, x, y, w, h, kind, guard="", pal_line="#666666"):
        st = (f"shape=umlFrame;whiteSpace=wrap;html=1;width=56;height=22;fontFamily={FONT};fontSize=11;"
              f"fontStyle=1;strokeColor={pal_line};fillColor=none;swimlaneFillColor=none;")
        self.d.raw_vertex(x, y, w, h, kind, st)
        if guard:
            self.d.text(x + 60, y + 1, w - 64, 20, guard, fs=11, italic=True, align="left")

    def else_line(self, x, w, y, guard):
        self.d.hline(x, x + w, y, color="#666666", dashed=True)
        self.d.text(x + 8, y + 1, w - 16, 20, guard, fs=11, italic=True, align="left")

    def note(self, x, y, w, h, text, fs=None):
        return self.d.doc(x, y, w, h, text, pal=("#FFFBE6", "#B3A15A"), fs=fs or 11)

    def finish(self, bottom_pad=30):
        bottom = self.y + bottom_pad
        d = self.d
        n_before = len(d.cells)
        for key, x, label, kind, w, pal in self.parts:
            if kind == "actor":
                d.actor(x - 15, self.top, label, w=30, h=self.head_h - 12, fs=12)
                y0 = self.top + self.head_h + 14
            elif kind == "db":
                d.cylinder(x - w / 2, self.top, w, self.head_h, label, pal=pal, fs=11, bold=True)
                y0 = self.top + self.head_h
            else:
                d.box(x - w / 2, self.top, w, self.head_h, label, pal=pal, fs=11, bold=True, rounded=False)
                y0 = self.top + self.head_h
            d.free_edge(x, y0, x, bottom, "", "endArrow=none;dashed=1;dashPattern=4 4;strokeColor=#808080;"
                                              "strokeWidth=1;")
        d._track(0, 0, 10, bottom)
        # lifelines go to the back (z-order): move the cells added by finish() to the front of the list
        added = d.cells[n_before:]
        del d.cells[n_before:]
        d.cells[0:0] = added
        return bottom


def _side(f):
    fx, fy = f
    if fx == 0:
        return "h"
    if fx == 1:
        return "h"
    if fy == 0 or fy == 1:
        return "v"
    return "h"


def link(d: Diagram, a, b, label="", exit=(1, 0.5), entry=(0, 0.5), via=None, **kw):
    """Orthogonal edge from side point `exit` of a to side point `entry` of b, with L/Z waypoints.

    via: x of the vertical segment (h->h) or y of the horizontal segment (v->v)."""
    S = d.P(a, *exit)
    E = d.P(b, *entry)
    se, ee = _side(exit), _side(entry)
    pts = []
    if se == "h" and ee == "h":
        if abs(S[1] - E[1]) > 0.5:
            mx = via if via is not None else round((S[0] + E[0]) / 2, 2)
            pts = [(mx, S[1]), (mx, E[1])]
    elif se == "v" and ee == "v":
        if abs(S[0] - E[0]) > 0.5:
            my = via if via is not None else round((S[1] + E[1]) / 2, 2)
            pts = [(S[0], my), (E[0], my)]
    elif se == "h" and ee == "v":
        pts = [(E[0], S[1])]
    else:
        pts = [(S[0], E[1])]
    if "pts" in kw:
        pts = kw.pop("pts")
    return d.edge(a, b, label, exit=exit, entry=entry, pts=pts, **kw)
