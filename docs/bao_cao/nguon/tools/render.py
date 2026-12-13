"""Render the .drawio files written by dio.py to SVG (labels as HTML foreignObject) and PNG (headless Chrome).

Only the style vocabulary that dio.py writes is supported. Edges are polylines through their waypoints, which is
how draw.io draws edges with edgeStyle=none, so the PNG matches the diagram opened in draw.io.
"""
from __future__ import annotations

import html
import math
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

CHROME = r"C:/Program Files/Google/Chrome/Application/chrome.exe"
PROFILE = Path(__file__).resolve().parent.parent / "chrome_prof"


def parse_style(s: str) -> dict:
    out = {}
    for part in (s or "").split(";"):
        if not part:
            continue
        if "=" in part:
            k, v = part.split("=", 1)
            out[k] = v
        else:
            out[part] = True
    return out


def num(d, k, default=0.0):
    try:
        return float(d.get(k, default))
    except (TypeError, ValueError):
        return default


class Cell:
    def __init__(self, el):
        self.id = el.get("id")
        self.value = el.get("value", "") or ""
        self.style = parse_style(el.get("style", ""))
        self.vertex = el.get("vertex") == "1"
        self.edge = el.get("edge") == "1"
        self.parent = el.get("parent")
        self.source = el.get("source")
        self.target = el.get("target")
        g = el.find("mxGeometry")
        self.x = self.y = self.w = self.h = 0.0
        self.points = []
        self.sp = self.tp = None
        self.offset = None
        self.rel_x = 0.0
        if g is not None:
            self.x = float(g.get("x", 0) or 0)
            self.y = float(g.get("y", 0) or 0)
            self.w = float(g.get("width", 0) or 0)
            self.h = float(g.get("height", 0) or 0)
            if self.edge:
                self.rel_x = float(g.get("x", 0) or 0)
            for p in g.findall("mxPoint"):
                pt = (float(p.get("x", 0)), float(p.get("y", 0)))
                if p.get("as") == "sourcePoint":
                    self.sp = pt
                elif p.get("as") == "targetPoint":
                    self.tp = pt
                elif p.get("as") == "offset":
                    self.offset = pt
            arr = g.find("Array")
            if arr is not None:
                self.points = [(float(p.get("x", 0)), float(p.get("y", 0))) for p in arr.findall("mxPoint")]
        self.ax = self.x
        self.ay = self.y


def esc(s):
    return html.escape(s, quote=True)


def label_html(cell: Cell, st: dict) -> str:
    v = cell.value
    if not v:
        return ""
    if st.get("html") != "1":
        v = esc(v).replace("\n", "<br/>")
    # make it XHTML-safe: <br> -> <br/>, <hr> -> <hr/>
    v = v.replace("<br>", "<br/>").replace("<hr>", "<hr/>")
    return v


def font_css(st, default_fs=12):
    fs = num(st, "fontSize", default_fs)
    fstyle = int(num(st, "fontStyle", 0))
    css = [f"font-family:{st.get('fontFamily', 'Arial')},Helvetica,sans-serif", f"font-size:{fs}px",
           f"color:{st.get('fontColor', '#000000')}", "line-height:1.2"]
    if fstyle & 1:
        css.append("font-weight:bold")
    if fstyle & 2:
        css.append("font-style:italic")
    if fstyle & 4:
        css.append("text-decoration:underline")
    return ";".join(css)


def fo(x, y, w, h, inner, st, default_align="center", default_valign="middle", pad=(4, 4, 4, 4), wrap=True):
    """foreignObject label box. pad = (top, right, bottom, left)."""
    if not inner:
        return ""
    align = st.get("align", default_align)
    valign = st.get("verticalAlign", default_valign)
    jc = {"left": "flex-start", "center": "center", "right": "flex-end"}[align]
    ai = {"top": "flex-start", "middle": "center", "bottom": "flex-end"}[valign]
    t, r, b, l = pad
    ws = "normal" if wrap else "nowrap"
    return (f'<foreignObject x="{x}" y="{y}" width="{w}" height="{h}" overflow="visible">'
            f'<div xmlns="http://www.w3.org/1999/xhtml" style="display:flex;box-sizing:border-box;width:{w}px;'
            f'height:{h}px;padding:{t}px {r}px {b}px {l}px;justify-content:{jc};align-items:{ai};">'
            f'<div style="text-align:{align};{font_css(st)};white-space:{ws};overflow-wrap:break-word;'
            f'max-width:100%;">{inner}</div></div></foreignObject>')


def stroke_attrs(st, default_stroke="#333333", default_width=1.0):
    stroke = st.get("strokeColor", default_stroke)
    if stroke == "none":
        return 'stroke="none"'
    sw = num(st, "strokeWidth", default_width)
    a = f'stroke="{stroke}" stroke-width="{sw}"'
    if st.get("dashed") == "1":
        pat = st.get("dashPattern", "3 3")
        a += f' stroke-dasharray="{pat}"'
    return a


def fill_attr(st, default="#FFFFFF"):
    f = st.get("fillColor", default)
    if f in ("none", "", None):
        return 'fill="none"'
    return f'fill="{f}"'


def render_vertex(c: Cell, st: dict, out: list, children: list):
    x, y, w, h = c.ax, c.ay, c.w, c.h
    inner = label_html(c, st)
    sp = num(st, "spacing", 2)
    pad = (sp + num(st, "spacingTop", 0), sp + num(st, "spacingRight", 0), sp + num(st, "spacingBottom", 0),
           sp + num(st, "spacingLeft", 0))
    shape = st.get("shape")
    sa = stroke_attrs(st)
    fa = fill_attr(st)
    if "text" in st:
        out.append(fo(x, y, w, h, inner, st, pad=pad))
        return
    if "line" in st and c.parent != "1":
        yy = y + h / 2
        out.append(f'<line x1="{x}" y1="{yy}" x2="{x + w}" y2="{yy}" {stroke_attrs(st)}/>')
        return
    if "swimlane" in st:
        sh = num(st, "startSize", 26)
        fill = st.get("fillColor", "#FFFFFF")
        body = st.get("swimlaneFillColor", "#FFFFFF")
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{body}" {sa}/>')
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{sh}" fill="{fill}" {sa}/>')
        out.append(fo(x, y, w, sh, inner, st, default_valign="middle", pad=(2, 4, 2, 4)))
        return
    if shape == "umlFrame":
        tw, th = num(st, "width", 60), num(st, "height", 22)
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" {sa}/>')
        pts = f"{x},{y} {x + tw},{y} {x + tw},{y + th - 6} {x + tw - 8},{y + th} {x},{y + th}"
        out.append(f'<polygon points="{pts}" fill="#F2F2F2" {sa}/>')
        out.append(fo(x, y, tw, th, inner, st, pad=(1, 6, 1, 4)))
        return
    if shape == "umlActor":
        cx = x + w / 2
        r = min(w, h) * 0.18
        stroke = st.get("strokeColor", "#333333")
        swd = num(st, "strokeWidth", 1.2)
        g = f'stroke="{stroke}" stroke-width="{swd}" fill="none"'
        out.append(f'<circle cx="{cx}" cy="{y + r}" r="{r}" fill="#FFFFFF" stroke="{stroke}" stroke-width="{swd}"/>')
        out.append(f'<line x1="{cx}" y1="{y + 2 * r}" x2="{cx}" y2="{y + h * 0.66}" {g}/>')
        out.append(f'<line x1="{x}" y1="{y + h * 0.36}" x2="{x + w}" y2="{y + h * 0.36}" {g}/>')
        out.append(f'<line x1="{cx}" y1="{y + h * 0.66}" x2="{x + 2}" y2="{y + h}" {g}/>')
        out.append(f'<line x1="{cx}" y1="{y + h * 0.66}" x2="{x + w - 2}" y2="{y + h}" {g}/>')
        out.append(fo(x - 60, y + h + 2, w + 120, 40, inner, st, default_valign="top", pad=(0, 0, 0, 0)))
        return
    if shape == "endState":
        cx, cy, r = x + w / 2, y + h / 2, min(w, h) / 2
        out.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#FFFFFF" stroke="#000000" stroke-width="1.5"/>')
        out.append(f'<circle cx="{cx}" cy="{cy}" r="{r * 0.6}" fill="#000000"/>')
        return
    if shape == "cloud":
        # approximate cloud with arcs
        p = (f"M {x + 0.25 * w} {y + 0.25 * h} "
             f"C {x + 0.05 * w} {y + 0.25 * h} {x} {y + 0.5 * h} {x + 0.16 * w} {y + 0.55 * h} "
             f"C {x} {y + 0.6 * h} {x + 0.02 * w} {y + 0.9 * h} {x + 0.2 * w} {y + 0.8 * h} "
             f"C {x + 0.25 * w} {y + 1.0 * h} {x + 0.6 * w} {y + 1.0 * h} {x + 0.65 * w} {y + 0.8 * h} "
             f"C {x + 0.85 * w} {y + 0.95 * h} {x + 1.0 * w} {y + 0.75 * h} {x + 0.88 * w} {y + 0.55 * h} "
             f"C {x + 1.0 * w} {y + 0.4 * h} {x + 0.9 * w} {y + 0.1 * h} {x + 0.7 * w} {y + 0.2 * h} "
             f"C {x + 0.6 * w} {y} {x + 0.3 * w} {y} {x + 0.25 * w} {y + 0.25 * h} Z")
        out.append(f'<path d="{p}" {fa} {sa}/>')
        out.append(fo(x + 0.12 * w, y + 0.15 * h, 0.76 * w, 0.7 * h, inner, st, pad=(2, 2, 2, 2)))
        return
    if "ellipse" in st:
        out.append(f'<ellipse cx="{x + w / 2}" cy="{y + h / 2}" rx="{w / 2}" ry="{h / 2}" {fa} {sa}/>')
        out.append(fo(x + w * 0.08, y, w * 0.84, h, inner, st, pad=pad))
        return
    if "rhombus" in st:
        pts = f"{x + w / 2},{y} {x + w},{y + h / 2} {x + w / 2},{y + h} {x},{y + h / 2}"
        out.append(f'<polygon points="{pts}" {fa} {sa}/>')
        out.append(fo(x + w * 0.18, y + h * 0.18, w * 0.64, h * 0.64, inner, st, pad=(0, 0, 0, 0)))
        return
    if shape == "cylinder3":
        s = num(st, "size", 10)
        p = (f"M {x} {y + s} A {w / 2} {s} 0 0 1 {x + w} {y + s} L {x + w} {y + h - s} "
             f"A {w / 2} {s} 0 0 1 {x} {y + h - s} Z")
        out.append(f'<path d="{p}" {fa} {sa}/>')
        out.append(f'<path d="M {x} {y + s} A {w / 2} {s} 0 0 0 {x + w} {y + s}" fill="none" {sa}/>')
        out.append(fo(x, y + 2 * s, w, h - 3 * s, inner, st, pad=pad))
        return
    if shape == "note":
        s = num(st, "size", 12)
        pts = f"{x},{y} {x + w - s},{y} {x + w},{y + s} {x + w},{y + h} {x},{y + h}"
        out.append(f'<polygon points="{pts}" {fa} {sa}/>')
        out.append(f'<polyline points="{x + w - s},{y} {x + w - s},{y + s} {x + w},{y + s}" fill="none" {sa}/>')
        out.append(fo(x, y, w, h, inner, st, pad=pad))
        return
    if shape == "cube":
        s = num(st, "size", 12)
        out.append(f'<polygon points="{x},{y + s} {x + s},{y} {x + w},{y} {x + w},{y + h - s} {x + w - s},{y + h} '
                   f'{x},{y + h}" {fa} {sa}/>')
        out.append(f'<polyline points="{x},{y + s} {x + w - s},{y + s} {x + w},{y}" fill="none" {sa}/>')
        out.append(f'<line x1="{x + w - s}" y1="{y + s}" x2="{x + w - s}" y2="{y + h}" {sa}/>')
        out.append(fo(x, y + s, w - s, h - s, inner, st, default_valign="top", pad=pad))
        return
    # rectangle
    rx = 0
    if st.get("rounded") == "1":
        if st.get("absoluteArcSize") == "1":
            rx = num(st, "arcSize", 10) / 2
        else:
            rx = min(w, h) * num(st, "arcSize", 15) / 100
    sh = ' filter="url(#sh)"' if st.get("shadow") == "1" else ""
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" {fa} {sa}{sh}/>')
    valign = st.get("verticalAlign", "middle")
    out.append(fo(x, y, w, h, inner, st, default_valign=valign, pad=pad))


def perimeter(c: Cell, st: dict, toward):
    cx, cy = c.ax + c.w / 2, c.ay + c.h / 2
    dx, dy = toward[0] - cx, toward[1] - cy
    if dx == 0 and dy == 0:
        return cx, cy
    if "ellipse" in st or st.get("shape") in ("endState",):
        a, b = c.w / 2, c.h / 2
        t = 1 / math.sqrt((dx / a) ** 2 + (dy / b) ** 2)
        return cx + dx * t, cy + dy * t
    if "rhombus" in st:
        a, b = c.w / 2, c.h / 2
        t = 1 / (abs(dx) / a + abs(dy) / b)
        return cx + dx * t, cy + dy * t
    if st.get("shape") == "umlActor":
        pass
    hw, hh = c.w / 2, c.h / 2
    tx = hw / abs(dx) if dx else float("inf")
    ty = hh / abs(dy) if dy else float("inf")
    t = min(tx, ty)
    return cx + dx * t, cy + dy * t


def arrow_head(p_from, p_to, kind, fill, color, sw, size=9):
    if kind in (None, "none", ""):
        return ""
    ang = math.atan2(p_to[1] - p_from[1], p_to[0] - p_from[0])
    ca, sa_ = math.cos(ang), math.sin(ang)

    def rot(px, py):
        return p_to[0] + px * ca - py * sa_, p_to[1] + px * sa_ + py * ca

    if kind in ("block", "classic"):
        pts = [rot(0, 0), rot(-size * 1.15, size * 0.5), rot(-size * 1.15, -size * 0.5)]
        f = color if fill else "#FFFFFF"
        return (f'<polygon points="{" ".join(f"{a:.2f},{b:.2f}" for a, b in pts)}" fill="{f}" stroke="{color}" '
                f'stroke-width="{sw}"/>')
    if kind == "open":
        a1, a2 = rot(-size * 1.1, size * 0.55), rot(-size * 1.1, -size * 0.55)
        return (f'<polyline points="{a1[0]:.2f},{a1[1]:.2f} {p_to[0]:.2f},{p_to[1]:.2f} {a2[0]:.2f},{a2[1]:.2f}" '
                f'fill="none" stroke="{color}" stroke-width="{sw}"/>')
    if kind.startswith("ER"):
        L, Wd = 11, 6
        parts = []

        def line(a, b):
            (x1, y1), (x2, y2) = rot(*a), rot(*b)
            parts.append(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{color}" '
                         f'stroke-width="{sw}"/>')

        def bar(x):
            line((x, -Wd), (x, Wd))

        def ring(x):
            cx, cy = rot(x, 0)
            parts.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="4" fill="#FFFFFF" stroke="{color}" '
                         f'stroke-width="{sw}"/>')

        def crow():
            line((-L, 0), (0, Wd))
            line((-L, 0), (0, -Wd))

        if kind == "ERmany":
            crow()
        elif kind == "ERone":
            bar(-6)
        elif kind == "ERmandOne":
            bar(-6)
            bar(-10)
        elif kind == "ERzeroToOne":
            bar(-6)
            ring(-14)
        elif kind == "ERzeroToMany":
            crow()
            ring(-16)
        elif kind == "ERoneToMany":
            crow()
            bar(-14)
        return "".join(parts)
    if kind in ("diamond", "diamondThin"):
        s = size
        pts = [rot(0, 0), rot(-s, s * 0.5), rot(-2 * s, 0), rot(-s, -s * 0.5)]
        f = color if fill else "#FFFFFF"
        return (f'<polygon points="{" ".join(f"{a:.2f},{b:.2f}" for a, b in pts)}" fill="{f}" stroke="{color}" '
                f'stroke-width="{sw}"/>')
    return ""


def shorten(p_from, p_to, by):
    d = math.dist(p_from, p_to)
    if d == 0 or by <= 0:
        return p_to
    t = max(0.0, (d - by) / d)
    return p_from[0] + (p_to[0] - p_from[0]) * t, p_from[1] + (p_to[1] - p_from[1]) * t


def render_edge(c: Cell, st: dict, cells: dict, out: list, labels: list):
    pts = list(c.points)
    src = cells.get(c.source) if c.source else None
    tgt = cells.get(c.target) if c.target else None
    sst = parse_style_cache(src) if src else {}
    tst = parse_style_cache(tgt) if tgt else {}

    def fixed(cell, kx, ky):
        return cell.ax + float(st[kx]) * cell.w, cell.ay + float(st[ky]) * cell.h

    # target point first guess (for source perimeter)
    if tgt is not None and "entryX" in st:
        t_fix = fixed(tgt, "entryX", "entryY")
    else:
        t_fix = None
    if src is not None and "exitX" in st:
        s_fix = fixed(src, "exitX", "exitY")
    else:
        s_fix = None
    if src is not None:
        if s_fix is None:
            nxt = pts[0] if pts else (t_fix if t_fix else (tgt.ax + tgt.w / 2, tgt.ay + tgt.h / 2) if tgt else c.tp)
            s_fix = perimeter(src, sst, nxt)
    else:
        s_fix = c.sp
    if tgt is not None:
        if t_fix is None:
            prv = pts[-1] if pts else s_fix
            t_fix = perimeter(tgt, tst, prv)
    else:
        t_fix = c.tp
    poly = [s_fix] + pts + [t_fix]
    color = st.get("strokeColor", "#333333")
    sw = num(st, "strokeWidth", 1.0)
    end = st.get("endArrow", "classic")
    start = st.get("startArrow", "none")
    end_fill = st.get("endFill", "1") != "0"
    start_fill = st.get("startFill", "1") != "0"
    draw = list(poly)
    if end not in ("none", "") and len(draw) >= 2:
        back = 9 * 1.0 if end in ("block", "classic") else (18 if end.startswith("diamond") else 0)
        draw[-1] = shorten(draw[-2], draw[-1], back)
    if start not in ("none", "") and len(draw) >= 2:
        back = 9 if start in ("block", "classic") else (18 if start.startswith("diamond") else 0)
        draw[0] = shorten(draw[1], draw[0], back)
    dash = ""
    if st.get("dashed") == "1":
        dash = f' stroke-dasharray="{st.get("dashPattern", "3 3")}"'
    ptxt = " ".join(f"{a:.2f},{b:.2f}" for a, b in draw)
    out.append(f'<polyline points="{ptxt}" fill="none" stroke="{color}" stroke-width="{sw}"{dash} '
               f'stroke-linejoin="round"/>')
    out.append(arrow_head(poly[-2], poly[-1], end, end_fill, color, sw))
    out.append(arrow_head(poly[1], poly[0], start, start_fill, color, sw))
    # label
    inner = label_html(c, st)
    if inner:
        total = sum(math.dist(poly[i], poly[i + 1]) for i in range(len(poly) - 1))
        frac = (c.rel_x + 1) / 2 if c.rel_x else 0.5
        target_len = total * frac
        acc = 0.0
        lx, ly = poly[0]
        for i in range(len(poly) - 1):
            seg = math.dist(poly[i], poly[i + 1])
            if acc + seg >= target_len and seg > 0:
                t = (target_len - acc) / seg
                lx = poly[i][0] + (poly[i + 1][0] - poly[i][0]) * t
                ly = poly[i][1] + (poly[i + 1][1] - poly[i][1]) * t
                break
            acc += seg
        if c.offset:
            lx += c.offset[0]
            ly += c.offset[1]
        bg = st.get("labelBackgroundColor", "none")
        valign = st.get("verticalAlign", "middle")
        align = st.get("align", "center")
        W, H = 420, 80
        css_bg = f"background:{bg};" if bg not in ("none", None) else ""
        if align == "left":
            x0 = lx + num(st, "spacingLeft", 0)
            jc = "flex-start"
        else:
            x0 = lx - W / 2
            jc = "center"
        if valign == "bottom":
            y0, ai = ly - H - 1, "flex-end"
        elif valign == "top":
            y0, ai = ly + 1, "flex-start"
        else:
            y0, ai = ly - H / 2, "center"
        labels.append(
            f'<foreignObject x="{x0}" y="{y0}" width="{W}" height="{H}" overflow="visible">'
            f'<div xmlns="http://www.w3.org/1999/xhtml" style="display:flex;width:{W}px;height:{H}px;'
            f'justify-content:{jc};align-items:{ai};"><div style="{css_bg}padding:0 2px;text-align:center;'
            f'{font_css(st, 11)};">{inner}</div></div></foreignObject>')


_style_cache = {}


def parse_style_cache(cell):
    if cell is None:
        return {}
    if cell.id not in _style_cache:
        _style_cache[cell.id] = cell.style
    return _style_cache[cell.id]


def to_svg(drawio: Path) -> tuple[str, int, int]:
    _style_cache.clear()
    root = ET.parse(drawio).getroot()
    model = root.find(".//mxGraphModel")
    w = int(float(model.get("pageWidth")))
    h = int(float(model.get("pageHeight")))
    cells = {}
    order = []
    for el in model.find("root"):
        c = Cell(el)
        cells[c.id] = c
        order.append(c)
    # absolute coords for children
    for c in order:
        if c.vertex and c.parent not in ("0", "1", None) and c.parent in cells:
            p = cells[c.parent]
            c.ax, c.ay = p.ax + c.x, p.ay + c.y
    out, labels = [], []
    children = {}
    for c in order:
        if c.vertex:
            render_vertex(c, c.style, out, children)
        elif c.edge:
            render_edge(c, c.style, cells, out, labels)
    # bounding box of everything (vertices, edge points), then translate so it starts at PAD
    xs, ys = [], []
    for c in order:
        if c.vertex and c.parent in ("1",):
            extra_h = 44 if c.style.get("shape") == "umlActor" else 0
            extra_w = 40 if c.style.get("shape") == "umlActor" else 0
            xs += [c.ax - extra_w, c.ax + c.w + extra_w]
            ys += [c.ay, c.ay + c.h + extra_h]
        elif c.edge:
            for pt in [c.sp, c.tp] + list(c.points):
                if pt:
                    xs.append(pt[0]); ys.append(pt[1])
    PAD = 12
    minx, miny = min(xs), min(ys)
    maxx, maxy = max(xs), max(ys)
    w = int(maxx - minx + 2 * PAD)
    h = int(maxy - miny + 2 * PAD)
    tx, ty = PAD - minx, PAD - miny
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
           f'<defs><filter id="sh" x="-5%" y="-5%" width="115%" height="120%"><feDropShadow dx="2" dy="2" '
           f'stdDeviation="1.5" flood-opacity="0.18"/></filter></defs>'
           f'<rect x="0" y="0" width="{w}" height="{h}" fill="#FFFFFF"/>'
           f'<g transform="translate({tx},{ty})">' + "".join(out) + "".join(labels) + "</g></svg>")
    return svg, w, h


def render(drawio: Path, png: Path, scale=2):
    svg, w, h = to_svg(drawio)
    svg_path = PROFILE.parent / "svg_tmp" / (png.stem + ".svg")
    svg_path.parent.mkdir(parents=True, exist_ok=True)
    svg_path.write_text(svg, encoding="utf-8")
    png.parent.mkdir(parents=True, exist_ok=True)
    cmd = [CHROME, "--headless=new", "--disable-gpu", "--disable-lcd-text", "--no-first-run", "--no-default-browser-check",
           f"--user-data-dir={PROFILE}", "--hide-scrollbars", f"--force-device-scale-factor={scale}",
           f"--window-size={w},{h}", f"--screenshot={png.resolve()}", svg_path.resolve().as_uri()]
    subprocess.run(cmd, check=True, capture_output=True, timeout=120)
    return png


if __name__ == "__main__":
    src = Path(sys.argv[1])
    dst = Path(sys.argv[2])
    files = sorted(src.glob("*.drawio")) if src.is_dir() else [src]
    only = set(sys.argv[3:])
    for f in files:
        if only and f.stem not in only:
            continue
        out = dst / (f.stem + ".png") if dst.suffix != ".png" else dst
        render(f, out)
        print("rendered", out.name)
