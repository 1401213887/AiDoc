# -*- coding: utf-8 -*-
"""SVG 原语库：统一配色与字号，图只做组合（对齐 AiDoc 既有深色样式）。"""

BG = "#0f1420"
PANEL = "#161d2e"
PANEL2 = "#1c2540"
LINE = "#2a3552"
TXT = "#dbe4f5"
DIM = "#8b96b5"
ACC = "#35d0a5"
WARN = "#f0b95c"
BAD = "#f07c7c"
INFO = "#5aa7ff"

FONT = "Segoe UI, sans-serif"


def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


class Svg:
    def __init__(self, w, h, title):
        self.w, self.h = w, h
        self.parts = []
        self.parts.append(
            f'<svg style="width:100%;height:auto;display:block" xmlns="http://www.w3.org/2000/svg" '
            f'viewBox="0 0 {w} {h}" width="{w}" height="{h}" font-family="{FONT}">'
        )
        self.parts.append(f'<rect x="0" y="0" width="{w}" height="{h}" fill="{BG}"/>')
        self.defs()

    def defs(self):
        mk = ""
        for mid, color in (("ah", ACC), ("ahb", INFO), ("ahw", WARN), ("ahr", BAD), ("ahd", DIM)):
            mk += (f'<marker id="{mid}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
                   f'markerHeight="7" orient="auto-start-reverse">'
                   f'<path d="M0,0 L10,5 L0,10 z" fill="{color}"/></marker>')
        self.parts.append("<defs>" + mk + "</defs>")

    # ---- primitives ----
    def raw(self, s):
        self.parts.append(s)

    def title(self, s, y=22):
        self.parts.append(f'<text x="{self.w/2:.0f}" y="{y}" font-size="13" fill="{DIM}" '
                          f'text-anchor="middle">{esc(s)}</text>')

    def rect(self, x, y, w, h, fill=PANEL, stroke=LINE, rx=8, sw=1.2, dash=None, op=None):
        extra = ""
        if dash:
            extra += f' stroke-dasharray="{dash}"'
        if op is not None:
            extra += f' opacity="{op}"'
        self.parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{sw}"{extra}/>')

    def text(self, x, y, s, fs=11.5, fill=TXT, anchor="start", weight=None):
        w = f' font-weight="{weight}"' if weight else ""
        self.parts.append(
            f'<text x="{x}" y="{y}" font-size="{fs}" fill="{fill}" text-anchor="{anchor}"{w}>{esc(s)}</text>')

    def box(self, x, y, w, h, title, lines=(), stroke=LINE, fill=PANEL, title_fs=12.5, line_fs=11.5,
            tcolor=TXT, lcolor=DIM, sw=1.2):
        """多行块：标题左对齐 y+19，正文行 y+36 起每 15.5px（左对齐）。"""
        self.rect(x, y, w, h, fill=fill, stroke=stroke, sw=sw)
        if title:
            self.text(x + 10, y + 19, title, fs=title_fs, fill=tcolor, weight="600")
        ly = y + 36
        for s in lines:
            self.text(x + 10, ly, s, fs=line_fs, fill=lcolor)
            ly += 15.5

    def line(self, x1, y1, x2, y2, color=DIM, sw=1.2, dash=None):
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        self.parts.append(
            f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{sw}"{extra}/>')

    def arrow(self, x1, y1, x2, y2, color=ACC, sw=1.6, dash=None):
        mid = {"#35d0a5": "ah", "#5aa7ff": "ahb", "#f0b95c": "ahw", "#f07c7c": "ahr"}.get(color, "ahd")
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        self.parts.append(
            f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{sw}" '
            f'marker-end="url(#{mid})"{extra}/>')

    def poly(self, pts, color=ACC, sw=1.6, dash=None, arrow=True):
        mid = {"#35d0a5": "ah", "#5aa7ff": "ahb", "#f0b95c": "ahw", "#f07c7c": "ahr"}.get(color, "ahd")
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        mark = f' marker-end="url(#{mid})"' if arrow else ""
        self.parts.append(
            f'<polyline points="{" ".join(f"{x},{y}" for x, y in pts)}" fill="none" stroke="{color}" '
            f'stroke-width="{sw}"{extra}{mark}/>')

    def save(self, path):
        self.parts.append("</svg>")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(self.parts))


def lbl(svg, x, y, s, color=DIM, fs=11, anchor="start"):
    """箭头/数据标注（普通文本）。"""
    svg.text(x, y, s, fs=fs, fill=color, anchor=anchor)
