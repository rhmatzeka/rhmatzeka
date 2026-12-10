#!/usr/bin/env python3
"""Generate the animated ASCII SVGs for the profile README.

Every character gets its own x position, so the grid stays aligned no matter
which monospace font the viewer's browser picks. All motion is CSS inside the
SVG (GitHub keeps it when it shows the image); the 3D parts are rendered here
in Python as frames, the way donut.c does it, and the SVG flips through them.

Usage: python3 scripts/gen_ascii.py   (writes into assets/)
"""
import math
import random
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
FONT = "ui-monospace,SFMono-Regular,'DejaVu Sans Mono',Menlo,Consolas,'Liberation Mono',monospace"

YELLOW, PINK, GREEN, BLUE, LILAC = "#FFD23F", "#FF90BC", "#A0E8AF", "#8EC5FF", "#C9A7FF"

THEMES = {
    "dark": dict(
        panel="#0b0f15", border="#30363d", bar="#161b22", title="#7d8590",
        text="#e6edf3", dim="#7d8590",
        name="#FFF6E5", name_sh="#4a5260", satria=PINK, satria_sh="#7c3d5a",
        shine="#ffffff", prompt=GREEN, key=YELLOW,
        tags=(YELLOW, BLUE, GREEN),
        gem=(YELLOW, PINK, BLUE, GREEN),
        ink="#FFF6E5", hair="#9aa6c2", skin="#F4C9A1", teal="#7FD0CB", shirt="#c3c9d1", pack="#7d88a6",
        dots=(PINK, YELLOW, GREEN), dot_stroke=None,
    ),
    "light": dict(
        panel="#FFF6E5", border="#111111", bar="#FFD23F", title="#111111",
        text="#111111", dim="#6b6152",
        name="#111111", name_sh="#c9b896", satria="#E0457F", satria_sh="#f3b3cb",
        shine="#FFD23F", prompt="#1f8a4c", key="#b3361f",
        tags=("#a87700", "#1f6fd1", "#1f8a4c"),
        gem=("#e0a800", "#E0457F", "#1f6fd1", "#1f8a4c"),
        ink="#111111", hair="#222222", skin="#c47f4a", teal="#21857f", shirt="#6f6f6f", pack="#3a3a3a",
        dots=(PINK, "#ffffff", GREEN), dot_stroke="#111111",
    ),
}

# ANSI Shadow figlet letters
GLYPHS = {
    "R": ["██████╗ ", "██╔══██╗", "██████╔╝", "██╔══██╗", "██║  ██║", "╚═╝  ╚═╝"],
    "A": [" █████╗ ", "██╔══██╗", "███████║", "██╔══██║", "██║  ██║", "╚═╝  ╚═╝"],
    "H": ["██╗  ██╗", "██║  ██║", "███████║", "██╔══██║", "██║  ██║", "╚═╝  ╚═╝"],
    "M": ["███╗   ███╗", "████╗ ████║", "██╔████╔██║", "██║╚██╔╝██║", "██║ ╚═╝ ██║", "╚═╝     ╚═╝"],
    "T": ["████████╗", "╚══██╔══╝", "   ██║   ", "   ██║   ", "   ██║   ", "   ╚═╝   "],
    "E": ["███████╗", "██╔════╝", "█████╗  ", "██╔══╝  ", "███████╗", "╚══════╝"],
    "K": ["██╗  ██╗", "██║ ██╔╝", "█████╔╝ ", "██╔═██╗ ", "██║  ██╗", "╚═╝  ╚═╝"],
    "S": ["███████╗", "██╔════╝", "███████╗", "╚════██║", "███████║", "╚══════╝"],
    "I": ["██╗", "██║", "██║", "██║", "██║", "╚═╝"],
    " ": ["  "] * 6,
}

NOISE = "▓▒░#%@&$*?!<>/\\"


def f1(v):
    """Short number for SVG output."""
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


def f2(v):
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return s or "0"


def chars(x0, y, s, cw, fill=None, cls="", style=""):
    """One <text> whose characters sit on a fixed grid (spaces skipped)."""
    xs, out = [], []
    for i, ch in enumerate(s):
        if ch != " ":
            xs.append(f1(x0 + i * cw))
            out.append(ch)
    if not out:
        return ""
    attrs = f' class="{cls}"' if cls else ""
    attrs += f' fill="{fill}"' if fill else ""
    attrs += f' style="{style}"' if style else ""
    return f'<text x="{" ".join(xs)}" y="{f1(y)}"{attrs}>{escape("".join(out))}</text>'


def grid_text(cells, colors, lh_ratio):
    """cells: {(row, col): (char, colour_key)} -> compact SVG text in grid units.

    Wrap the result in grid_group(): x is the column number and one row is
    lh_ratio units tall. Each unbroken run of characters is one <text> whose
    textLength pins it to the grid, so alignment survives any monospace font.
    """
    by_row = {}
    for (r, c), v in cells.items():
        by_row.setdefault(r, {})[c] = v
    out = []
    for r in sorted(by_row):
        row = by_row[r]
        cs = sorted(row)
        segs, cur = [], [cs[0]]
        for c in cs[1:]:
            if c == cur[-1] + 1:
                cur.append(c)
            else:
                segs.append(cur)
                cur = [c]
        segs.append(cur)
        for seg in segs:
            spans, run, key = [], "", None
            for c in seg:
                ch, k = row[c]
                if k != key and run:
                    spans.append(f'<tspan class="{colors[key]}">{escape(run)}</tspan>')
                    run = ""
                key = k
                run += ch
            spans.append(f'<tspan class="{colors[key]}">{escape(run)}</tspan>')
            tl = f' textLength="{len(seg)}"' if len(seg) > 1 else ""
            out.append(f'<text x="{seg[0]}" y="{f2(r * lh_ratio + 0.8)}"{tl}>{"".join(spans)}</text>')
    return "".join(out)


def grid_group(x0, y0, cw, font_size, inner, extra=""):
    return (f'<g transform="translate({f1(x0)} {f1(y0)}) scale({cw})" '
            f'font-size="{font_size / cw:.3f}"{extra}>{inner}</g>')


def typed(x0, y, s, cw, start, step, fill):
    parts = []
    for i, ch in enumerate(s):
        if ch != " ":
            parts.append(f'<text x="{f1(x0 + i * cw)}" y="{f1(y)}" fill="{fill}" class="ty" '
                         f'style="animation-delay:{start + i * step:.2f}s">{escape(ch)}</text>')
    return "".join(parts)


def window(t, w, h, title):
    sw = 3 if t["dot_stroke"] else 1.5
    stroke = f' stroke="{t["dot_stroke"]}" stroke-width="1.5"' if t["dot_stroke"] else ""
    dots = "".join(f'<circle cx="{28 + i * 18}" cy="21" r="5.5" fill="{c}"{stroke}/>'
                   for i, c in enumerate(t["dots"]))
    return (
        f'<rect x="2" y="2" width="{w - 4}" height="{h - 4}" rx="14" fill="{t["panel"]}" '
        f'stroke="{t["border"]}" stroke-width="{sw}"/>'
        f'<path d="M2 16a14 14 0 0 1 14-14H{w - 16}a14 14 0 0 1 14 14V40H2Z" fill="{t["bar"]}"/>'
        f'<path d="M2 40H{w - 2}" stroke="{t["border"]}" stroke-width="{sw}"/>'
        f'{dots}<text x="{w / 2}" y="26" text-anchor="middle" fill="{t["title"]}" font-size="13">'
        f'{escape(title)}</text>'
    )


BASE_CSS = """
text{font-family:FONT;white-space:pre}
.ty{opacity:0;animation:on .01s forwards}
@keyframes on{to{opacity:1}}
.fade{opacity:0;animation:fade .5s ease-out forwards}
@keyframes fade{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}
.cur{animation:blink 1.05s steps(1) infinite}
@keyframes blink{50%{opacity:0}}
""".replace("FONT", FONT)


def flipbook_css(name, period, frames):
    """Frames shown one after another: each is visible for 1/frames of the period."""
    return (f".{name}{{opacity:0;animation:{name} {period}s step-end infinite}}"
            f"@keyframes {name}{{0%{{opacity:1}}{100 / frames:.4f}%{{opacity:0}}}}")


# ---------------------------------------------------------------- hero

def crystal_frames(n=36, cols=24, rows=16, cw=7.2, lh=11.0):
    """A spinning, shaded octahedron (donut.c style), one char grid per frame."""
    ramp = ".,-~:;=!*#$@"
    light = (-0.45, 0.65, 0.62)
    ln = math.sqrt(sum(v * v for v in light))
    light = tuple(v / ln for v in light)
    scale = 52.0  # pixels per unit
    a, b = 1.0, 1.55  # half width / half height
    tilt = 0.32
    frames = []
    for f in range(n):
        th = 2 * math.pi * f / n
        ct, st, cp, sp = math.cos(th), math.sin(th), math.cos(tilt), math.sin(tilt)

        def to_obj(x, y, z):
            # undo tilt (around x), then undo spin (around y)
            y1, z1 = y * cp + z * sp, -y * sp + z * cp
            return x * ct - z1 * st, y1, x * st + z1 * ct

        def to_world(x, y, z):
            x1, z1 = x * ct + z * st, -x * st + z * ct
            return x1, y * cp - z1 * sp, y * sp + z1 * cp

        cells = {}
        for r in range(rows):
            for c in range(cols):
                u = (c - (cols - 1) / 2) * cw / scale
                v = ((rows - 1) / 2 - r) * lh / scale
                z = 2.0
                while z > -2.0:
                    ox, oy, oz = to_obj(u, v, z)
                    if abs(ox) / a + abs(oy) / b + abs(oz) / a <= 1.0:
                        sx, sy, sz = (1 if ox >= 0 else -1), (1 if oy >= 0 else -1), (1 if oz >= 0 else -1)
                        nx, ny, nz = to_world(sx / a, sy / b, sz / a)
                        nl = math.sqrt(nx * nx + ny * ny + nz * nz)
                        lum = (nx * light[0] + ny * light[1] + nz * light[2]) / nl
                        ch = ramp[max(0, min(len(ramp) - 1, int((lum * 0.5 + 0.5) * len(ramp))))]
                        face = (0 if sx * sz > 0 else 1) if sy > 0 else (2 if sx * sz > 0 else 3)
                        cells[(r, c)] = (ch, face)
                        break
                    z -= 0.025
        frames.append(cells)
    return frames


def hero(theme):
    t = THEMES[theme]
    W, H = 800, 440
    fs, cw, lh = 15, 9.0, 17.6
    x0 = 30
    T = 10.0          # name loop period
    t0 = 0.9          # name first appears
    css = BASE_CSS + f"""
.real{{opacity:0;animation:real {T}s linear infinite}}
@keyframes real{{0%{{opacity:0;filter:brightness(2.5)}}5%{{opacity:1;filter:none}}88%{{opacity:1}}91%{{opacity:0}}100%{{opacity:0}}}}
.scr{{opacity:0;animation:scr {T}s linear infinite}}
@keyframes scr{{0%{{opacity:1}}5%{{opacity:0}}88%{{opacity:0}}91%{{opacity:1}}100%{{opacity:1}}}}
.na,.nb{{animation:nz .16s steps(1) infinite}}.nb{{animation-delay:-.08s}}
@keyframes nz{{50%{{opacity:0}}}}
.lift{{animation:lift 3.4s cubic-bezier(.4,0,.2,1) infinite}}
@keyframes lift{{0%,34%,100%{{transform:none}}12%{{transform:translate(-3px,-7px)}}22%{{transform:translate(0,1px)}}}}
.tag{{opacity:0;animation:fade .45s ease-out forwards}}
.bob{{animation:bob 3s ease-in-out infinite}}
@keyframes bob{{0%,100%{{transform:translateY(0)}}50%{{transform:translateY(-5px)}}}}
"""
    body = [window(t, W, H, "rhmatzeka@jakarta: ~")]
    y = 72
    body.append(f'<text x="{x0}" y="{y}" fill="{t["prompt"]}" font-size="14">$</text>')
    body.append(f'<g font-size="14">{typed(x0 + 16, y, "whoami", 8.4, 0.25, 0.08, t["text"])}</g>')

    # big name: decodes from noise, holds while a wave lifts each letter off its
    # shadow, then dissolves back into noise and decodes again
    name_svg, idx = [], 0
    for r, (word, satria_from) in enumerate((("RAHMAT", 99), ("EKA SATRIA", 4))):
        top = 104 + r * (6 * lh + 14)
        col = 0
        for li, letter in enumerate(word):
            g = GLYPHS[letter]
            if letter == " ":
                col += len(g[0])
                continue
            is_s = li >= satria_from
            lx = x0 + col * cw
            na, nb, blk, sh = [], [], [], []
            for k, line in enumerate(g):
                yy = top + k * lh
                blk.append(chars(lx, yy, "".join(c if c == "█" else " " for c in line), cw))
                sh.append(chars(lx, yy, "".join(c if c not in " █" else " " for c in line), cw))
                na.append(chars(lx, yy, "".join(" " if c == " " else NOISE[(k * 5 + j * 3 + idx * 7) % len(NOISE)]
                                                for j, c in enumerate(line)), cw))
                nb.append(chars(lx, yy, "".join(" " if c == " " else NOISE[(k * 3 + j * 7 + idx * 5 + 4) % len(NOISE)]
                                                for j, c in enumerate(line)), cw))
            d = t0 + idx * 0.06
            noise_col = t["satria"] if is_s else t["dim"]
            name_svg.append(
                f'<g class="scr" style="animation-delay:{d - 0.25:.2f}s" fill="{noise_col}">'
                f'<g class="na">{"".join(na)}</g><g class="nb">{"".join(nb)}</g></g>'
                f'<g class="real" style="animation-delay:{d:.2f}s">'
                f'<g fill="{t["satria_sh"] if is_s else t["name_sh"]}">{"".join(sh)}</g>'
                f'<g class="lift" style="animation-delay:{2.2 + idx * 0.09:.2f}s" '
                f'fill="url(#{"shP" if is_s else "shN"})">{"".join(blk)}</g></g>'
            )
            col += len(g[0])
            idx += 1
    defs = []
    for gid, base in (("shN", t["name"]), ("shP", t["satria"])):
        defs.append(
            f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="-300" y1="0" x2="-120" y2="70">'
            f'<stop offset="0" stop-color="{base}"/><stop offset=".42" stop-color="{base}"/>'
            f'<stop offset=".5" stop-color="{t["shine"]}"/><stop offset=".58" stop-color="{base}"/>'
            f'<stop offset="1" stop-color="{base}"/>'
            f'<animate attributeName="x1" values="-300;-300;800" keyTimes="0;.5;1" dur="4.5s" begin="2.4s" repeatCount="indefinite"/>'
            f'<animate attributeName="x2" values="-120;-120;980" keyTimes="0;.5;1" dur="4.5s" begin="2.4s" repeatCount="indefinite"/>'
            f'</linearGradient>'
        )
    body.append(f'<g font-size="{fs}">{"".join(name_svg)}</g>')

    # spinning ASCII crystal where the old star was
    frames = crystal_frames()
    n = len(frames)
    period = 3.6
    css += flipbook_css("cf", period, n)
    gem_cls = {i: f"g{i}" for i in range(4)}
    css += "".join(f".g{i}{{fill:{c}}}" for i, c in enumerate(t["gem"]))
    gx, gy = W - 215, 50
    fr = "".join(
        f'<g class="cf" style="animation-delay:{i * period / n:.3f}s">{grid_text(cells, gem_cls, 11.0 / 7.2)}</g>'
        for i, cells in enumerate(frames)
    )
    body.append(f'<g class="fade" style="animation-delay:1.5s"><g class="bob" font-weight="bold">'
                f'{grid_group(gx, gy, 7.2, 12, fr)}</g></g>')

    # tags as ASCII boxes
    ty0 = 104 + 2 * (6 * lh + 14) + 4
    tcw, tx, tags = 8.4, x0, []
    for i, (label, color) in enumerate(zip(("WEB3", "AI AGENTS", "FULLSTACK"), t["tags"])):
        inner = f" {label} "
        box = ["┌" + "─" * len(inner) + "┐", "│" + inner + "│", "└" + "─" * len(inner) + "┘"]
        g = "".join(chars(tx, ty0 + k * 16, l, tcw) for k, l in enumerate(box))
        tags.append(f'<g class="tag" style="animation-delay:{1.85 + i * 0.15:.2f}s" fill="{color}" font-weight="bold">{g}</g>')
        tx += (len(box[0]) + 2) * tcw
    body.append(f'<g font-size="14">{"".join(tags)}</g>')

    cy = H - 24
    body.append(f'<g class="fade" style="animation-delay:2.4s" font-size="14">'
                f'<text x="{x0}" y="{cy}" fill="{t["prompt"]}">$</text>'
                f'<rect class="cur" x="{x0 + 16}" y="{cy - 12}" width="8.4" height="15" fill="{t["text"]}"/></g>')
    css += """@media (prefers-reduced-motion:reduce){*{animation:none!important}
.ty,.fade,.tag,.real{opacity:1!important;transform:none!important}.scr,.cf{opacity:0!important}.cf0{opacity:1!important}}"""
    body_s = "".join(body).replace('class="cf" style="animation-delay:0.000s"', 'class="cf cf0" style="animation-delay:0.000s"')
    return svg(W, H, css, "".join(defs), body_s, "Hello, I'm Rahmat Eka Satria. Web3, AI agents, fullstack.")


# ---------------------------------------------------------------- portrait

# ---------------------------------------------------------------- 3D bust

RAMP = ".,-~:;=!*#$@"
# each material gets its own density range, so the drawn lines stay readable
MAT_RAMP = {
    "skin": ".,:;=+*",
    "shirt": ".,-:;=+",
    "teal": ",:;=+*%",
    "hair": ":=*#%@@",
    "pack": ":;=*#%%",
    "ink": "-=+*#",
}


class Bust:
    """A solid 3D bust built from the avatar's silhouette.

    Every image row becomes an elliptical cross-section (round for the head,
    flatter for the torso) and a backpack sits behind the torso. The avatar is
    the texture on the front; the back gets hair, shirt, sleeves and the bag.
    Frames are ray cast per character cell and lit like donut.c.
    """

    CROP = (80, 66, 344, 400)

    def __init__(self, cols=56):
        im = Image.open(ROOT / "scripts" / "avatar.jpg").convert("RGB").crop(self.CROP)
        self.w, self.h = im.size
        self.cols = cols
        self.cwi = self.w / cols
        self.chi = self.cwi / 0.55
        self.rows = int(self.h / self.chi)
        px = im.load()
        mats = ("ink", "skin", "teal", "shirt")
        # integral images per material, for box sampling
        self.ii = {m: [[0] * (self.w + 1) for _ in range(self.h + 1)] for m in mats}
        ext = []
        for y in range(self.h):
            lo = hi = None
            run = {m: 0 for m in mats}
            for x in range(self.w):
                R, G, B = px[x, y]
                if R > 200 and G > 200 and B < 120:
                    m = None
                else:
                    if lo is None:
                        lo = x
                    hi = x
                    L = 0.3 * R + 0.59 * G + 0.11 * B
                    m = "ink" if L < 70 else "teal" if (G > R and B > R) else "skin" if (R > 200 and G > 160) else "shirt"
                for k in mats:
                    run[k] += 1 if m == k else 0
                    self.ii[k][y + 1][x + 1] = self.ii[k][y][x + 1] + run[k]
            ext.append((lo, hi))
        # smooth the silhouette a little so the solid has no jagged steps
        self.sec = []
        for y in range(self.h):
            win = [ext[j] for j in range(max(0, y - 3), min(self.h, y + 4)) if ext[j][0] is not None]
            if not win or ext[y][0] is None:
                self.sec.append(None)
                continue
            lo = sum(e[0] for e in win) / len(win)
            hi = sum(e[1] for e in win) / len(win)
            self.sec.append(((lo + hi) / 2, (hi - lo) / 2 + 1.5))
        # where the shoulders start (first teal), and the chin/neck band
        self.torso_y = next(y for y in range(self.h) if self.box(0, y, self.w, y + 1)["teal"] > 3)
        self.neck_y = self.torso_y - 22
        xs = [s[0] for s in self.sec if s]
        self.axis = sum(xs) / len(xs)
        self.lines = self._line_art(px)

    def _line_art(self, px):
        """Per cell: a line character that follows the drawing, '@' for solid ink, or None."""
        grid = {}
        for r in range(self.rows):
            for c in range(self.cols):
                x0, x1 = int(c * self.cwi), int((c + 1) * self.cwi)
                y0, y1 = int(r * self.chi), min(self.h, int((r + 1) * self.chi))
                pts, tot = [], 0
                for y in range(y0, y1):
                    for x in range(x0, x1):
                        R, G, B = px[x, y]
                        tot += 1
                        if not (R > 200 and G > 200 and B < 120) and 0.3 * R + 0.59 * G + 0.11 * B < 70:
                            pts.append((x - x0, y - y0))
                ink = len(pts) / max(tot, 1)
                if ink > 0.55:
                    grid[(r, c)] = "@"
                elif ink > 0.12:
                    mx = sum(p[0] for p in pts) / len(pts)
                    my = sum(p[1] for p in pts) / len(pts)
                    sxx = sum((p[0] - mx) ** 2 for p in pts)
                    syy = sum((p[1] - my) ** 2 for p in pts)
                    sxy = sum((p[0] - mx) * (p[1] - my) for p in pts)
                    an = (math.degrees(0.5 * math.atan2(2 * sxy, sxx - syy)) + 180) % 180
                    ecc = math.hypot(sxx - syy, 2 * sxy) / (sxx + syy + 1e-9)
                    grid[(r, c)] = ("#" if ecc < 0.35 else "-" if an < 22 or an > 158 else
                                    "\\" if an < 68 else "|" if an < 112 else "/")
        return grid

    def box(self, x0, y0, x1, y1):
        x0, x1 = max(0, int(x0)), min(self.w, int(x1))
        y0, y1 = max(0, int(y0)), min(self.h, int(y1))
        if x1 <= x0 or y1 <= y0:
            return {m: 0 for m in self.ii}
        return {m: a[y1][x1] - a[y0][x1] - a[y1][x0] + a[y0][x0] for m, a in self.ii.items()}

    def depth_ratio(self, y):
        # round head, flatter torso, blended over the neck
        if y < self.neck_y:
            return 0.92
        if y > self.torso_y + 25:
            return 0.5
        f = (y - self.neck_y) / (self.torso_y + 25 - self.neck_y)
        return 0.92 + (0.5 - 0.92) * f

    def front_material(self, x, y):
        c = self.box(x - self.cwi * 0.55, y - self.chi * 0.5, x + self.cwi * 0.55, y + self.chi * 0.5)
        tot = sum(c.values())
        if tot == 0:
            return "skin" if y < self.torso_y else "shirt"
        if c["ink"] / tot > 0.2:
            return "ink"
        return max(("skin", "teal", "shirt"), key=lambda k: c[k])

    def back_material(self, rel, y):
        if y < self.neck_y + 6:
            return "hair"
        if y < self.torso_y:
            return "skin"
        return "teal" if abs(rel) > 0.64 else "shirt"

    def render(self, theta, light=(-0.4, 0.45, 0.8)):
        ln = math.sqrt(sum(v * v for v in light))
        L = tuple(v / ln for v in light)
        ct, st = math.cos(theta), math.sin(theta)
        out = {}
        for r in range(self.rows):
            y = (r + 0.5) * self.chi
            yi = min(self.h - 1, int(y))
            sec = self.sec[yi]
            if not sec:
                continue
            cx, a = sec
            b = a * self.depth_ratio(y)
            # slope of the silhouette gives the up/down tilt of the surface
            up = self.sec[max(0, yi - 4)]
            dn = self.sec[min(self.h - 1, yi + 4)]
            slope = ((dn[1] if dn else a) - (up[1] if up else a)) / 8.0
            parts = [("body", cx, 0.0, a, b)]
            if y > self.torso_y + 6:
                parts.append(("pack", cx + a * 0.05, -b * 0.82, a * 0.5, b * 0.5))
            for c in range(self.cols):
                dx = (c + 0.5) * self.cwi - self.axis
                best = None
                for name, pcx, pcz, pa, pb in parts:
                    u0 = self.axis + dx * ct - pcx
                    w0 = dx * st - pcz
                    A = st * st / (pa * pa) + ct * ct / (pb * pb)
                    B = 2 * (-u0 * st / (pa * pa) + w0 * ct / (pb * pb))
                    C = u0 * u0 / (pa * pa) + w0 * w0 / (pb * pb) - 1
                    disc = B * B - 4 * A * C
                    if disc < 0:
                        continue
                    tz = (-B + math.sqrt(disc)) / (2 * A)
                    if best is None or tz > best[0]:
                        best = (tz, name, pcx, pcz, pa, pb)
                if best is None:
                    continue
                tz, name, pcx, pcz, pa, pb = best
                ox = self.axis + dx * ct - tz * st
                oz = dx * st + tz * ct
                ex, ez = (ox - pcx) / (pa * pa), (oz - pcz) / (pb * pb)
                el = math.hypot(ex, ez) or 1.0
                ex, ez = ex / el, ez / el
                ny = slope * 0.9 if name == "body" else 0.0
                nx, nz = ex * ct + ez * st, -ex * st + ez * ct
                nl = math.sqrt(nx * nx + ny * ny + nz * nz)
                lum = 0.22 + 0.78 * max(0.0, (nx * L[0] + ny * L[1] + nz * L[2]) / nl)
                line = None
                if name == "pack":
                    mat = "pack"
                elif oz >= 0:
                    line = self.lines.get((r, min(self.cols - 1, max(0, int(ox / self.cwi)))))
                    mat = "hair" if line == "@" else self.front_material(ox, y)
                    if mat == "ink" and line is None:
                        mat = "skin" if y < self.torso_y else "shirt"
                else:
                    mat = self.back_material((ox - pcx) / pa, y)
                level = 0 if lum > 0.6 else 1 if lum > 0.36 else 2
                if line and line != "@":
                    # drawn line on the surface: keep its stroke, dim it on the dark side
                    face = nx * 0 + nz  # how much this bit faces the viewer
                    ch = line if face > 0.45 else ("." if face < 0.2 else ":")
                    out[(r, c)] = (ch, ("ink", 0 if lum > 0.36 else 1))
                    continue
                ramp = MAT_RAMP[mat]
                out[(r, c)] = (ramp[min(len(ramp) - 1, int(lum * len(ramp)))], (mat, level))
        return out


def mix(c1, c2, f):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * f):02x}" for x, y in zip(a, b))


def shards(cells, count, seed=7):
    """Split the portrait into irregular pieces (nearest-seed regions)."""
    rnd = random.Random(seed)
    keys = sorted(cells)
    seeds = rnd.sample(keys, count)
    groups = {i: {} for i in range(count)}
    for (r, c), v in cells.items():
        best = min(range(count), key=lambda i: (seeds[i][0] - r) ** 2 * 3.3 + (seeds[i][1] - c) ** 2)
        groups[best][(r, c)] = v
    return [g for g in groups.values() if g]


def stack(theme):
    t = THEMES[theme]
    W = 800
    pcw, plh, pfs = 5.6, 10.2, 9.4
    bust = Bust()
    rows, cols = bust.rows, bust.cols
    n_spin = 48
    frames = []
    for i in range(n_spin):
        p = i / n_spin
        frames.append(bust.render(2 * math.pi * (p * p * (3 - 2 * p))))
    cells = frames[0]
    H = round(70 + rows * plh + 64)
    x0, y0 = 30, 72
    px0, py0 = x0, y0 + 26
    mats = ("ink", "hair", "skin", "teal", "shirt", "pack")
    colors = {(m, lv): f"{'abcdef'[i]}{lv}" for i, m in enumerate(mats) for lv in range(3)}

    # one loop: assemble -> hold -> 3D spin -> hold -> shatter -> (gone) -> again
    T, start = 13.0, 1.1
    a_end, s_from, s_to, b_from, b_to = 0.13, 0.27, 0.67, 0.78, 0.95
    css = BASE_CSS + """
.ln{opacity:0;animation:fade .35s ease-out forwards}
.sw{animation:sw 3s ease-in-out infinite}
@keyframes sw{0%,100%{transform:translateY(0)}50%{transform:translateY(-3px)}}
.pc{transform-box:fill-box;transform-origin:center}
"""
    css += "".join(f".{v}{{fill:{mix(t[m], t['panel'], (0, .28, .5)[lv])}}}" for (m, lv), v in colors.items())
    css += (f".shards{{animation:shards {T}s step-end {start}s infinite}}"
            f"@keyframes shards{{0%{{opacity:1}}{s_from * 100:.2f}%{{opacity:0}}{s_to * 100:.2f}%{{opacity:1}}}}")
    body = [window(t, W, H, "rhmatzeka@jakarta: ~/stack")]
    body.append(f'<text x="{x0}" y="{y0}" fill="{t["prompt"]}" font-size="14">$</text>')
    body.append(f'<g font-size="14">{typed(x0 + 16, y0, "neofetch", 8.4, 0.2, 0.07, t["text"])}</g>')

    # pieces that fly together, and later burst apart and fall
    rnd = random.Random(11)
    cx = sum(c for _, c in cells) / len(cells)
    cy = sum(r for r, _ in cells) / len(cells)
    pieces = []
    for i, g in enumerate(shards(cells, 64)):
        gr = sum(r for r, _ in g) / len(g)
        gc = sum(c for _, c in g) / len(g)
        dx, dy = (gc - cx) * pcw, (gr - cy) * plh
        dl = math.hypot(dx, dy) or 1.0
        sp = rnd.uniform(70, 150)
        vx = dx / dl * sp + rnd.uniform(-25, 25)
        vy = dy / dl * sp * 0.6 - rnd.uniform(30, 70)
        grav = rnd.uniform(160, 260)
        spin = rnd.uniform(-260, 260)

        def at(s):
            return vx * s, vy * s + grav * s * s, spin * s

        steps = []
        ex, ey, er = at(1.0)
        steps.append((0.0, ex, ey, er, 0, "cubic-bezier(.15,.75,.25,1)"))
        steps.append((0.025, ex * 0.8, ey * 0.8, er * 0.8, 0.7, "cubic-bezier(.2,.7,.2,1)"))
        steps.append((a_end + rnd.uniform(-0.03, 0.0), 0, 0, 0, 1, None))
        steps.append((b_from, 0, 0, 0, 1, "linear"))
        for s in (0.25, 0.5, 0.75, 1.0):
            px_, py_, pr_ = at(s)
            steps.append((b_from + (b_to - b_from) * s, px_, py_, pr_, max(0.0, 1 - s ** 1.6), "linear"))
        kf = "".join(
            f"{p * 100:.2f}%{{transform:translate({f1(x)}px,{f1(y)}px) rotate({f1(r)}deg);opacity:{o:.2f}"
            + (f";animation-timing-function:{tf}" if tf else "") + "}"
            for p, x, y, r, o, tf in steps
        )
        css += f"@keyframes p{i}{{{kf}100%{{transform:translate({f1(ex)}px,{f1(ey)}px) rotate({f1(er)}deg);opacity:0}}}}"
        css += f".p{i}{{opacity:0;animation:p{i} {T}s {start}s infinite}}"
        pieces.append(f'<g class="pc p{i}">{grid_group(px0, py0, pcw, pfs, grid_text(g, colors, plh / pcw))}</g>')
    body.append(f'<g class="shards" clip-path="url(#pclip)" font-weight="bold">{"".join(pieces)}</g>')

    # 3D spin, shown frame by frame between s_from and s_to
    n = len(frames)
    css += flipbook_css("sf", T, n * T / ((s_to - s_from) * T))
    spin_svg = "".join(
        f'<g class="sf" style="animation-delay:{start + s_from * T + i * (s_to - s_from) * T / n:.3f}s">'
        f'{grid_text(f, colors, plh / pcw)}</g>'
        for i, f in enumerate(frames)
    )
    body.append(f'<g font-weight="bold">{grid_group(px0, py0, pcw, pfs, spin_svg)}</g>')
    pw = cols * pcw
    defs = (f'<clipPath id="pclip"><rect x="0" y="44" width="{f1(px0 + pw + 20)}" height="{H - 50}"/></clipPath>')

    # info column
    ix = x0 + pw + 30
    icw, ilh, ifs = 7.8, 19.5, 13
    info = [
        ("head", ""), ("rule", "─" * 17),
        ("role", "Web3 & AI agent developer"),
        ("from", "Jakarta, Indonesia"),
        ("lang", "TypeScript · Rust · Solidity · Python"),
        ("web", "React · Next.js · Svelte · Tailwind"),
        ("back", "Node.js · Laravel · Postgres"),
        ("mobile", "Flutter"),
        ("chains", "Monad · Base · Solana · Ethereum"),
        ("", "Avalanche · Algorand"),
        ("os", "Debian 13 + Hyprland"),
        ("editor", "Neovim"),
        ("term", "Ghostty"),
        ("tools", "Obsidian · Git"),
    ]
    iy = py0 + 30
    out = []
    for i, (k, v) in enumerate(info):
        yy = iy + i * ilh
        if k == "head":
            seg = (chars(ix, yy, "rhmatzeka", icw, fill=t["key"], style="font-weight:bold")
                   + chars(ix + 9 * icw, yy, "@", icw, fill=t["text"])
                   + chars(ix + 10 * icw, yy, "jakarta", icw, fill=t["key"], style="font-weight:bold"))
        elif k == "rule":
            seg = chars(ix, yy, v, icw, fill=t["dim"])
        else:
            seg = (chars(ix, yy, k, icw, fill=t["key"], style="font-weight:bold")
                   + chars(ix + 8 * icw, yy, v, icw, fill=t["text"]))
        out.append(f'<g class="ln" style="animation-delay:{0.6 + i * 0.1:.2f}s">{seg}</g>')
    by = iy + len(info) * ilh + 8
    blocks = []
    for i, c in enumerate((t["ink"], PINK, YELLOW, GREEN, BLUE, LILAC, t["dim"], t["text"])):
        xs = " ".join(f1(ix + (i * 3 + j) * icw) for j in range(3))
        blocks.append(f'<g class="sw" style="animation-delay:{-i * 0.25:.2f}s">'
                      f'<text x="{xs}" y="{by}" fill="{c}" font-size="{ifs + 2}">███</text></g>')
    out.append(f'<g class="ln" style="animation-delay:{0.6 + len(info) * 0.1:.2f}s">{"".join(blocks)}</g>')
    body.append(f'<g font-size="{ifs}">{"".join(out)}</g>')

    cy = H - 24
    body.append(f'<g class="fade" style="animation-delay:2.5s" font-size="14">'
                f'<text x="{x0}" y="{cy}" fill="{t["prompt"]}">$</text>'
                f'<rect class="cur" x="{x0 + 16}" y="{cy - 12}" width="8.4" height="15" fill="{t["text"]}"/></g>')
    # without motion: show the whole portrait (first spin frame), still
    css += """@media (prefers-reduced-motion:reduce){*{animation:none!important}
.ty,.fade,.ln{opacity:1!important;transform:none!important}.pc{opacity:0!important}.sf0{opacity:1!important}}"""
    body_s = "".join(body).replace('<g class="sf" ', '<g class="sf sf0" ', 1)
    alt = ("Tech stack: TypeScript, React, Next.js, Svelte, Tailwind, Node.js, Solidity, Rust, Python, "
           "Laravel, Flutter, Postgres. Ships on Monad, Base, Solana, Ethereum, Avalanche, Algorand. "
           "Daily driver: Debian, Hyprland, Neovim, Ghostty, Obsidian, Git.")
    return svg(W, H, css, defs, body_s, alt)


# ---------------------------------------------------------------- buttons

BUTTONS = [("portfolio", YELLOW), ("linkedin", BLUE), ("email", PINK), ("telegram", GREEN), ("instagram", LILAC)]


def button(label, color):
    cw, fs, h = 9.6, 16, 40
    line = f"[ > {label} ↗ ]"
    w = len(line) * cw + 24
    css = (f"text{{font-family:{FONT};white-space:pre}}"
           ".arr{animation:nudge 2.6s ease-in-out infinite}"
           "@keyframes nudge{0%,70%,100%{transform:none}80%{transform:translate(2px,-2px)}}"
           "@media (prefers-reduced-motion:reduce){*{animation:none!important}}")
    ai = line.index("↗")
    body = (f'<rect x="1" y="1" width="{w - 2:.0f}" height="{h - 2}" rx="8" fill="#0d1117" stroke="{color}" stroke-opacity=".35"/>'
            f'<g fill="{color}" font-size="{fs}" font-weight="bold">'
            + chars(12, 26, line.replace("↗", " "), cw)
            + f'<g class="arr">{chars(12 + ai * cw, 26, "↗", cw)}</g></g>')
    return svg(round(w), h, css, "", body, label)


def svg(w, h, css, defs, body, label):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="{escape(label)}"><style>{css}</style>'
            f"<defs>{defs}</defs>{body}</svg>\n")


def main():
    for theme in THEMES:
        (ASSETS / f"ascii-hero-{theme}.svg").write_text(hero(theme), encoding="utf-8")
        (ASSETS / f"ascii-stack-{theme}.svg").write_text(stack(theme), encoding="utf-8")
    for name, color in BUTTONS:
        (ASSETS / f"ascii-btn-{name}.svg").write_text(button(name, color), encoding="utf-8")
    print("ok")


if __name__ == "__main__":
    main()
