#!/usr/bin/env python3
"""Generate the animated ASCII SVGs for the profile README.

Every character gets its own x position, so the grid stays aligned no matter
which monospace font the viewer's browser picks. All motion is CSS inside the
SVG (GitHub keeps it when it shows the image). The crystal is rendered here
in Python as frames, the way donut.c does it, and the SVG flips through them.
The portrait is drawn in braille dots and broken into pieces that fly apart
and back together.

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
        ink="#FFF6E5", hair="#aab4c4", skin="#F4C9A1", teal="#7FD0CB", shirt="#9aa3ad",
        dots=(PINK, YELLOW, GREEN), dot_stroke=None,
        scanhl=GREEN, wavehl="#ffffff", wavehl2=YELLOW,
    ),
    "light": dict(
        panel="#FFF6E5", border="#111111", bar="#FFD23F", title="#111111",
        text="#111111", dim="#6b6152",
        name="#111111", name_sh="#c9b896", satria="#E0457F", satria_sh="#f3b3cb",
        shine="#FFD23F", prompt="#1f8a4c", key="#b3361f",
        tags=("#a87700", "#1f6fd1", "#1f8a4c"),
        gem=("#e0a800", "#E0457F", "#1f6fd1", "#1f8a4c"),
        ink="#111111", hair="#111111", skin="#c47f4a", teal="#21857f", shirt="#6f6f6f",
        dots=(PINK, "#ffffff", GREEN), dot_stroke="#111111",
        scanhl="#1f8a4c", wavehl="#E0457F", wavehl2="#1f6fd1",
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

# ordered dithering for the flat colour areas
BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
DOT_DENSITY = {"skin": 0.12, "shirt": 0.3, "teal": 0.45, "hair": 0.9}
# braille dot (col, row) -> bit
DOT_BIT = {(0, 0): 0, (0, 1): 1, (0, 2): 2, (0, 3): 6, (1, 0): 3, (1, 1): 4, (1, 2): 5, (1, 3): 7}


def portrait(cols=60, crop=(80, 60, 344, 400), density=None):
    """Avatar -> {(row, col): (braille char, region)}.

    Each character cell holds 2x4 braille dots, so the drawing keeps its
    detail: lines of the drawing are solid dots, hair and bag straps are a
    dense dither, skin, shirt and sleeves get lighter dithers in their colour.
    """
    im = Image.open(ROOT / "scripts" / "avatar.jpg").convert("RGB").crop(crop)
    w, h = im.size
    px = im.load()

    def region(R, G, B):
        if R > 200 and G > 200 and B < 120:
            return "bg"
        if 0.3 * R + 0.59 * G + 0.11 * B < 80:
            return "ink"
        if G > R + 20 and B > R + 20:
            return "teal"
        if R > 200 and G > 160:
            return "skin"
        return "shirt"

    kind = [[region(*px[x, y]) for x in range(w)] for y in range(h)]
    ii = [[0] * (w + 1) for _ in range(h + 1)]  # integral image of ink
    for y in range(h):
        run = 0
        for x in range(w):
            run += kind[y][x] == "ink"
            ii[y + 1][x + 1] = ii[y][x + 1] + run

    def ink_frac(x0, y0, x1, y1):
        x0, x1 = max(0, int(x0)), min(w, int(x1))
        y0, y1 = max(0, int(y0)), min(h, int(y1))
        if x1 <= x0 or y1 <= y0:
            return 0.0
        return (ii[y1][x1] - ii[y0][x1] - ii[y1][x0] + ii[y0][x0]) / ((x1 - x0) * (y1 - y0))

    cwi = w / cols
    chi = cwi / 0.55
    rows = int(h / chi)
    dw, dh = cwi / 2, chi / 4
    cells = {}
    for r in range(rows):
        for c in range(cols):
            bits, line, regs = 0, False, {}
            for (i, j), bit in DOT_BIT.items():
                x0, y0 = c * cwi + i * dw, r * chi + j * dh
                cnt = {}
                for y in range(int(y0), min(h, int(y0 + dh) + 1)):
                    for x in range(int(x0), min(w, int(x0 + dw) + 1)):
                        cnt[kind[y][x]] = cnt.get(kind[y][x], 0) + 1
                tot = sum(cnt.values()) or 1
                if cnt.get("bg", 0) / tot > 0.5:
                    continue
                gx, gy = c * 2 + i, r * 4 + j
                if ink_frac(x0 - 6, y0 - 6, x0 + dw + 6, y0 + dh + 6) > 0.62:
                    reg = "hair"  # big solid black areas: hair and bag straps
                elif cnt.get("ink", 0) / tot > 0.28:
                    reg, line = "ink", True
                else:
                    reg = max((k for k in cnt if k not in ("bg", "ink")), key=lambda k: cnt[k], default="skin")
                if reg == "ink" or BAYER[gy % 4][gx % 4] / 16 < (density or DOT_DENSITY)[reg]:
                    bits |= 1 << bit
                    regs[reg] = regs.get(reg, 0) + 1
            if bits:
                cells[(r, c)] = (chr(0x2800 + bits), "ink" if line else max(regs, key=regs.get))
    return cells, rows, cols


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


def blocks_of(cells, bw, bh):
    """Group cells into bw x bh blocks: {(block_row, block_col): {cell: value}}."""
    out = {}
    for (r, c), v in cells.items():
        out.setdefault((r // bh, c // bw), {})[(r, c)] = v
    return out


class Pane:
    """Where the portrait sits and how big a character cell is."""

    def __init__(self, x, y, cw, rows, cols, colors):
        self.x, self.y, self.cw = x, y, cw
        self.lh, self.fs = cw / 0.55, cw / 0.6
        self.rows, self.cols, self.colors = rows, cols, colors
        self.w, self.h = cols * cw, rows * self.lh

    def draw(self, cells, colors=None):
        return grid_group(self.x, self.y, self.cw, self.fs,
                          grid_text(cells, colors or self.colors, self.lh / self.cw))


def anim_shatter(t, cells, p, start, H):
    """Pieces fly together, hold, burst apart and fall, again."""
    T = 9.0
    a_end, b_from, b_to = 0.17, 0.72, 0.92
    css = ".pc{transform-box:fill-box;transform-origin:center}"
    rnd = random.Random(11)
    cx = sum(c for _, c in cells) / len(cells)
    cy = sum(r for r, _ in cells) / len(cells)
    pieces = []
    for i, g in enumerate(shards(cells, 64)):
        gr = sum(r for r, _ in g) / len(g)
        gc = sum(c for _, c in g) / len(g)
        dx, dy = (gc - cx) * p.cw, (gr - cy) * p.lh
        dl = math.hypot(dx, dy) or 1.0
        sp = rnd.uniform(70, 150)
        vx = dx / dl * sp + rnd.uniform(-25, 25)
        vy = dy / dl * sp * 0.6 - rnd.uniform(30, 70)
        grav = rnd.uniform(160, 260)
        spin = rnd.uniform(-260, 260)

        def at(s):
            return vx * s, vy * s + grav * s * s, spin * s

        ex, ey, er = at(1.0)
        steps = [(0.0, ex, ey, er, 0, "cubic-bezier(.15,.75,.25,1)"),
                 (0.025, ex * 0.8, ey * 0.8, er * 0.8, 0.7, "cubic-bezier(.2,.7,.2,1)"),
                 (a_end + rnd.uniform(-0.03, 0.0), 0, 0, 0, 1, None),
                 (b_from, 0, 0, 0, 1, "linear")]
        for s in (0.25, 0.5, 0.75, 1.0):
            px_, py_, pr_ = at(s)
            steps.append((b_from + (b_to - b_from) * s, px_, py_, pr_, max(0.0, 1 - s ** 1.6), "linear"))
        kf = "".join(
            f"{q * 100:.2f}%{{transform:translate({f1(x)}px,{f1(y)}px) rotate({f1(r)}deg);opacity:{o:.2f}"
            + (f";animation-timing-function:{tf}" if tf else "") + "}"
            for q, x, y, r, o, tf in steps)
        css += f"@keyframes p{i}{{{kf}100%{{transform:translate({f1(ex)}px,{f1(ey)}px) rotate({f1(er)}deg);opacity:0}}}}"
        css += f".p{i}{{opacity:0;animation:p{i} {T}s {start}s infinite}}"
        pieces.append(f'<g class="pc p{i} still">{p.draw(g)}</g>')
    defs = f'<clipPath id="pclip"><rect x="0" y="44" width="{f1(p.x + p.w + 20)}" height="{H - 50}"/></clipPath>'
    return css, f'<g clip-path="url(#pclip)">{"".join(pieces)}</g>', defs


def sweep(p, dense, cls, color, angle_deg, band, dur, begin, pause, opacity=1.0):
    """A soft band that travels over a denser, brighter copy of the portrait."""
    a = math.radians(angle_deg)
    ux, uy = math.cos(a), math.sin(a)
    # project the pane corners on the travel direction to know where to start and stop
    proj = [(p.x + dx) * ux + (p.y + dy) * uy for dx in (0, p.w) for dy in (0, p.h)]
    lo, hi = min(proj) - band, max(proj) + band
    x1, y1 = lo * ux, lo * uy
    x2, y2 = (lo + band) * ux, (lo + band) * uy
    dist = hi - lo
    gid = f"sw{cls}"
    defs = (f'<linearGradient id="{gid}g" gradientUnits="userSpaceOnUse" x1="{f1(x1)}" y1="{f1(y1)}" '
            f'x2="{f1(x2)}" y2="{f1(y2)}">'
            f'<stop offset="0" stop-color="#000"/><stop offset=".5" stop-color="#fff" stop-opacity="1"/>'
            f'<stop offset="1" stop-color="#000"/>'
            f'<animateTransform attributeName="gradientTransform" type="translate" '
            f'values="0 0;{f1(dist * ux)} {f1(dist * uy)};{f1(dist * ux)} {f1(dist * uy)}" '
            f'keyTimes="0;{1 - pause:.3f};1" dur="{dur}s" begin="{begin}s" repeatCount="indefinite"/>'
            f'</linearGradient>'
            f'<mask id="{gid}" maskUnits="userSpaceOnUse" x="0" y="0" width="800" height="2000">'
            f'<rect width="800" height="2000" fill="url(#{gid}g)"/></mask>')
    css = f".{cls}{{fill:{color}}}"
    body = (f'<g class="swp" mask="url(#{gid})" opacity="{opacity}">'
            f'{p.draw(dense, {k: cls for k in p.colors})}</g>')
    return css, body, defs


def anim_print(t, cells, p, start, H, dense):
    """Printed row by row like terminal output, then a scanner line passes now and then."""
    dt = 0.045
    css = (".pr{opacity:0;animation:pr .14s ease-out forwards}"
           "@keyframes pr{from{opacity:0}to{opacity:1}}")
    rows = {}
    for (r, c), v in cells.items():
        rows.setdefault(r, {})[(r, c)] = v
    body = "".join(f'<g class="pr still" style="animation-delay:{start + r * dt:.3f}s">{p.draw(g)}</g>'
                   for r, g in sorted(rows.items()))
    # the print head: a bright line riding along the row being printed
    end = p.rows * dt
    css += (f".head{{opacity:0;animation:head {end:.2f}s steps({p.rows}) {start}s forwards}}"
            f"@keyframes head{{0%{{opacity:1;transform:translateY(0)}}99.9%{{opacity:1;"
            f"transform:translateY({f1(p.h)}px)}}100%{{opacity:0;transform:translateY({f1(p.h)}px)}}}}")
    body += (f'<g class="head"><rect x="{f1(p.x - 4)}" y="{f1(p.y - p.lh * 0.85)}" width="{f1(p.w + 8)}" '
             f'height="{f1(p.lh)}" fill="{t["prompt"]}" opacity=".16"/>'
             f'<rect x="{f1(p.x - 4)}" y="{f1(p.y + p.lh * 0.15)}" width="{f1(p.w + 8)}" height="1.5" '
             f'fill="{t["prompt"]}"/></g>')
    c2, b2, d2 = sweep(p, dense, "hlp", t["scanhl"], 90, 46, 6.0, start + end + 0.6, 0.55)
    return css + c2, body + b2, d2


def anim_sand(t, cells, p, start, H):
    """Grains rain down and settle from the bottom up, then the wind blows them away."""
    T = 10.0
    rnd = random.Random(5)
    css = ""
    parts = []
    blocks = blocks_of(cells, 3, 3)
    nbr = max(br for br, _ in blocks) + 1
    nbc = max(bc for _, bc in blocks) + 1
    for i, ((br, bc), g) in enumerate(sorted(blocks.items())):
        rowf, colf = br / max(1, nbr - 1), bc / max(1, nbc - 1)
        land = 0.02 + 0.30 * (1 - rowf) + rnd.uniform(0, 0.05)
        fall = 0.07
        gone = 0.62 + 0.22 * colf + 0.04 * rowf + rnd.uniform(0, 0.03)
        blow = 0.09
        dx, dy = rnd.uniform(40, 95), rnd.uniform(-45, -10)
        drop = -rnd.uniform(26, 44)
        kf = (f"0%{{transform:translateY({f1(drop)}px);opacity:0}}"
              f"{land * 100:.2f}%{{transform:translateY({f1(drop)}px);opacity:0;animation-timing-function:cubic-bezier(.55,0,1,.45)}}"
              f"{(land + fall) * 100:.2f}%{{transform:none;opacity:1}}"
              f"{gone * 100:.2f}%{{transform:none;opacity:1;animation-timing-function:cubic-bezier(.4,0,.9,.6)}}"
              f"{(gone + blow) * 100:.2f}%{{transform:translate({f1(dx)}px,{f1(dy)}px);opacity:0}}"
              f"100%{{transform:translate({f1(dx)}px,{f1(dy)}px);opacity:0}}")
        css += f"@keyframes s{i}{{{kf}}}.s{i}{{opacity:0;animation:s{i} {T}s {start}s infinite}}"
        parts.append(f'<g class="s{i} still">{p.draw(g)}</g>')
    defs = f'<clipPath id="pclip"><rect x="0" y="44" width="{f1(p.x + p.w + 24)}" height="{H - 50}"/></clipPath>'
    return css, f'<g clip-path="url(#pclip)">{"".join(parts)}</g>', defs


def anim_wave(t, cells, p, start, H, dense):
    """The portrait stays; soft waves keep rolling over it, dots light up and thicken as they pass."""
    css = (f".wv{{opacity:0;animation:fade .8s ease-out {start}s forwards}}")
    body = f'<g class="wv still">{p.draw(cells)}</g>'
    c1, b1, d1 = sweep(p, dense, "hlw", t["wavehl"], 55, 120, 3.6, start + 0.4, 0.0)
    c2, b2, d2 = sweep(p, dense, "hlv", t["wavehl2"], 55, 70, 3.6, start + 2.2, 0.0, 0.8)
    return css + c1 + c2, body + b1 + b2, d1 + d2


def anim_decode(t, cells, p, start, H):
    """Starts as flickering noise in the shape of the portrait and locks in from the face outward."""
    T = 10.0
    rnd = random.Random(9)
    css = (f".rl{{opacity:0;animation:rl {T}s linear infinite}}"
           f"@keyframes rl{{0%{{opacity:0}}3%{{opacity:1}}82%{{opacity:1}}85%{{opacity:0}}100%{{opacity:0}}}}"
           f".nz{{animation:nz2 {T}s linear infinite}}"
           f"@keyframes nz2{{0%{{opacity:1}}3%{{opacity:0}}82%{{opacity:0}}85%{{opacity:1}}100%{{opacity:1}}}}"
           ".fa,.fb{animation:fl .18s steps(1) infinite}.fb{animation-delay:-.09s}"
           "@keyframes fl{50%{opacity:0}}")
    # the face is the centre of the reveal
    face = [(r, c) for (r, c), (_, k) in cells.items() if k == "skin"]
    fr = sum(r for r, _ in face) / len(face) * 0.5 + sum(r for r, _ in cells) / len(cells) * 0.5
    fc = sum(c for _, c in face) / len(face)
    blocks = blocks_of(cells, 4, 3)
    far = max(math.hypot((br * 3 - fr) * 1.8, bc * 4 - fc) for br, bc in blocks) or 1
    parts = []
    for (br, bc), g in sorted(blocks.items()):
        d = math.hypot((br * 3 + 1 - fr) * 1.8, bc * 4 + 1.5 - fc) / far
        delay = start + 0.4 + d * 2.2 + rnd.uniform(0, 0.25)
        na = {k: (chr(0x2800 + rnd.randrange(1, 256)), v[1]) for k, v in g.items()}
        nb = {k: (chr(0x2800 + rnd.randrange(1, 256)), v[1]) for k, v in g.items()}
        parts.append(f'<g class="nz noise" style="animation-delay:{delay:.2f}s">'
                     f'<g class="fa">{p.draw(na)}</g><g class="fb">{p.draw(nb)}</g></g>'
                     f'<g class="rl still" style="animation-delay:{delay:.2f}s">{p.draw(g)}</g>')
    return css, "".join(parts), ""


ANIMS = ("shatter", "print", "sand", "wave", "decode")


def stack(theme, anim="decode"):
    t = THEMES[theme]
    W = 800
    cells, rows, cols = portrait()
    colors = {m: m[0] for m in ("ink", "hair", "skin", "teal")}
    colors["shirt"] = "g"
    x0, y0 = 30, 72
    p = Pane(x0, y0 + 26, 5.3, rows, cols, colors)
    H = round(70 + p.h + 64)
    start = 0.9

    css = BASE_CSS + """
.ln{opacity:0;animation:fade .35s ease-out forwards}
.sw{animation:sw 3s ease-in-out infinite}
@keyframes sw{0%,100%{transform:translateY(0)}50%{transform:translateY(-3px)}}
"""
    css += "".join(f".{v}{{fill:{t[m]}}}" for m, v in colors.items())
    body = [window(t, W, H, "rhmatzeka@jakarta: ~/stack")]
    body.append(f'<text x="{x0}" y="{y0}" fill="{t["prompt"]}" font-size="14">$</text>')
    body.append(f'<g font-size="14">{typed(x0 + 16, y0, "neofetch", 8.4, 0.2, 0.07, t["text"])}</g>')

    if anim in ("print", "wave"):
        dense, _, _ = portrait(density={"skin": 0.5, "shirt": 0.62, "teal": 0.75, "hair": 1.0})
        c, b, defs = {"print": anim_print, "wave": anim_wave}[anim](t, cells, p, start, H, dense)
    else:
        c, b, defs = {"shatter": anim_shatter, "sand": anim_sand, "decode": anim_decode}[anim](t, cells, p, start, H)
    css += c
    body.append(f'<g font-weight="bold">{b}</g>')
    pw = p.w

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
    iy = p.y + 30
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
    # without motion: the portrait, assembled and still
    css += """@media (prefers-reduced-motion:reduce){*{animation:none!important}
.ty,.fade,.ln,.still{opacity:1!important;transform:none!important}.noise,.swp,.head{display:none}}"""
    body_s = "".join(body)
    alt = ("Tech stack: TypeScript, React, Next.js, Svelte, Tailwind, Node.js, Solidity, Rust, Python, "
           "Laravel, Flutter, Postgres. Ships on Monad, Base, Solana, Ethereum, Avalanche, Algorand. "
           "Daily driver: Debian, Hyprland, Neovim, Ghostty, Obsidian, Git.")
    return svg(W, H, css, defs, body_s, alt)


# ---------------------------------------------------------------- buttons

BUTTONS = [("portfolio", YELLOW), ("linkedin", BLUE), ("email", PINK), ("telegram", GREEN), ("instagram", LILAC)]
BUTTON_STYLES = ("type", "snake", "key", "decode")
STILL = "@media (prefers-reduced-motion:reduce){*{animation:none!important}.rv{opacity:1!important}.nv{opacity:0!important}}"


def btn_colors(theme, color):
    """Dark: dark key, coloured text. Light: coloured key, ink text (like the light cards)."""
    if theme == "dark":
        return dict(bg="#0d1117", fg=color, edge=color, prompt=GREEN, dim=color)
    return dict(bg=color, fg="#111111", edge="#111111", prompt="#111111", dim="#111111")


def btn_type(label, c, idx):
    """A prompt that types `$ open <label>` with a moving cursor, and retypes every few seconds."""
    fs, cw, h, pad = 15, 9.0, 40, 14
    cmd = f"open {label}"
    w = pad * 2 + (len(cmd) + 3) * cw
    T, step = 9.0, 0.055
    base = 0.4 + idx * 0.45
    css = (f".ch{{opacity:0;animation:ch {T}s linear infinite}}"
           f"@keyframes ch{{0%{{opacity:0}}0.5%{{opacity:1}}90%{{opacity:1}}90.5%{{opacity:0}}100%{{opacity:0}}}}"
           ".bl{animation:bl 1s steps(1) infinite}@keyframes bl{50%{opacity:0}}")
    x0 = pad + 2 * cw
    span = len(cmd) * step / T * 100
    css += (f".cu{{animation:cu {T}s {base:.2f}s infinite}}"
            f"@keyframes cu{{0%{{transform:none;animation-timing-function:steps({len(cmd)},end)}}"
            f"{span:.2f}%{{transform:translateX({f1(len(cmd) * cw)}px)}}90%{{transform:translateX({f1(len(cmd) * cw)}px)}}"
            f"90.5%{{transform:none}}100%{{transform:none}}}}")
    parts = [f'<rect x="1" y="1" width="{f1(w - 2)}" height="{h - 2}" rx="8" fill="{c["bg"]}" stroke="{c["edge"]}" stroke-opacity=".45"/>',
             f'<text x="{pad}" y="26" fill="{c["prompt"]}">$</text>']
    for i, ch in enumerate(cmd):
        if ch != " ":
            col = c["fg"] if i >= 5 else c["dim"]
            op = "" if i >= 5 else ' fill-opacity=".7"'
            parts.append(f'<text class="ch rv" x="{f1(x0 + i * cw)}" y="26" fill="{col}"{op} '
                         f'style="animation-delay:{base + i * step:.3f}s">{escape(ch)}</text>')
    parts.append(f'<g class="cu"><rect class="bl" x="{f1(x0)}" y="13" width="{f1(cw)}" height="17" fill="{c["fg"]}"/></g>')
    return round(w), h, css, f'<g font-size="{fs}" font-weight="bold">{"".join(parts)}</g>'


def ascii_box(label, cw, lh, x, y):
    inner = f" {label} ↗ "
    rows = ["╭" + "─" * len(inner) + "╮", "│" + inner + "│", "╰" + "─" * len(inner) + "╯"]
    return rows, [(x, y + k * lh) for k in range(3)]


def btn_snake(label, c, idx):
    """An ASCII box whose border has a bright spot running around it."""
    fs, cw, lh, pad = 16, 9.6, 17, 8
    rows, pos = ascii_box(label, cw, lh, pad, 19)
    n_w = len(rows[0])
    w, h = pad * 2 + n_w * cw, 61
    # perimeter in order: top left->right, right side, bottom right->left, left side
    per = [(0, j) for j in range(n_w)] + [(1, n_w - 1)] + [(2, j) for j in range(n_w - 1, -1, -1)] + [(1, 0)]
    P = 2.6
    css = (f".b{{opacity:.22;animation:sn {P}s linear infinite}}"
           f"@keyframes sn{{0%{{opacity:1}}24%{{opacity:.22}}100%{{opacity:.22}}}}")
    parts = [f'<rect x="1" y="1" width="{f1(w - 2)}" height="{h - 2}" rx="8" fill="{c["bg"]}"/>']
    for k, (r, j) in enumerate(per):
        x, y = pos[r][0] + j * cw, pos[r][1]
        d = -P * (1 - k / len(per)) - idx * 0.37
        parts.append(f'<text class="b" x="{f1(x)}" y="{y}" style="animation-delay:{d:.3f}s">{escape(rows[r][j])}</text>')
    mid = rows[1][1:-1]
    parts.append(f'<g fill="{c["fg"]}">{chars(pos[1][0] + cw, pos[1][1], mid, cw)}</g>')
    return round(w), h, css, f'<g font-size="{fs}" font-weight="bold" fill="{c["edge"]}">{"".join(parts)}</g>'


def btn_key(label, c, idx):
    """A keycap with a shadow; the keys get pressed one after another, like someone typing."""
    fs, cw, lh, pad, off = 16, 9.6, 17, 6, 3
    rows, pos = ascii_box(label, cw, lh, pad, 18)
    n_w = len(rows[0])
    w, h = pad * 2 + n_w * cw + off + 2, 61
    T = 5.0
    css = (f".kp{{animation:kp {T}s cubic-bezier(.3,0,.3,1) infinite}}"
           f"@keyframes kp{{0%,9%,100%{{transform:none}}3%,5%{{transform:translate({off}px,{off}px)}}}}")
    shadow = "".join(chars(x + off, y + off, r, cw) for r, (x, y) in zip(rows, pos))
    front = "".join(chars(x, y, r, cw) for r, (x, y) in zip((rows[0], rows[1][0] + " " * (n_w - 2) + rows[1][-1], rows[2]), pos))
    label_t = chars(pos[1][0] + cw, pos[1][1], rows[1][1:-1], cw)
    face = (f'<rect x="{f1(pad + cw * 0.5)}" y="{f1(pos[0][1] - lh * 0.3)}" width="{f1((n_w - 1) * cw)}" '
            f'height="{f1(lh * 2.6)}" fill="{c["bg"]}"/>')
    body = (f'<rect x="1" y="1" width="{f1(w - 2)}" height="{h - 2}" rx="8" fill="{c["bg"]}"/>'
            f'<g fill="{c["edge"]}" opacity=".35">{shadow}</g>'
            f'<g class="kp" style="animation-delay:{0.6 + idx * 0.42:.2f}s">{face}'
            f'<g fill="{c["edge"]}">{front}</g><g fill="{c["fg"]}">{label_t}</g></g>')
    return round(w), h, css, f'<g font-size="{fs}" font-weight="bold">{body}</g>'


def btn_decode(label, c, idx):
    """`[ > label ↗ ]` whose name scrambles and decodes again, like the header and the portrait."""
    fs, cw, h, pad = 16, 9.6, 40, 12
    line = f"[ > {label} ↗ ]"
    w = pad * 2 + len(line) * cw
    T = 8.0
    base = 0.3 + idx * 0.4
    css = (f".rv{{opacity:0;animation:rv {T}s linear infinite}}"
           f"@keyframes rv{{0%{{opacity:0}}1%{{opacity:1}}84%{{opacity:1}}85%{{opacity:0}}100%{{opacity:0}}}}"
           f".nv{{animation:nv {T}s linear infinite}}"
           f"@keyframes nv{{0%{{opacity:1}}1%{{opacity:0}}84%{{opacity:0}}85%{{opacity:1}}100%{{opacity:1}}}}"
           ".na,.nb{animation:fl .14s steps(1) infinite}.nb{animation-delay:-.07s}@keyframes fl{50%{opacity:0}}")
    rnd = random.Random(label)
    start = line.index(label)
    parts = [f'<rect x="1" y="1" width="{f1(w - 2)}" height="{h - 2}" rx="8" fill="{c["bg"]}" stroke="{c["edge"]}" stroke-opacity=".45"/>']
    fixed = "".join(ch if not (start <= i < start + len(label)) else " " for i, ch in enumerate(line))
    parts.append(chars(pad, 26, fixed, cw, fill=c["fg"]))
    for j, ch in enumerate(label):
        x = pad + (start + j) * cw
        d = base + j * 0.06
        na, nb = rnd.choice(NOISE), rnd.choice(NOISE)
        parts.append(f'<g class="nv" style="animation-delay:{d:.2f}s" fill="{c["dim"]}" fill-opacity=".6">'
                     f'<text class="na" x="{f1(x)}" y="26">{escape(na)}</text><text class="nb" x="{f1(x)}" y="26">{escape(nb)}</text></g>'
                     f'<text class="rv" x="{f1(x)}" y="26" fill="{c["fg"]}" style="animation-delay:{d:.2f}s">{escape(ch)}</text>')
    return round(w), h, css, f'<g font-size="{fs}" font-weight="bold">{"".join(parts)}</g>'


def button(label, color, theme="dark", style="type", idx=0):
    c = btn_colors(theme, color)
    fn = {"type": btn_type, "snake": btn_snake, "key": btn_key, "decode": btn_decode}[style]
    w, h, css, body = fn(label, c, idx)
    css = f"text{{font-family:{FONT};white-space:pre}}" + css + STILL
    return svg(w, h, css, "", body, label)


def svg(w, h, css, defs, body, label):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="{escape(label)}"><style>{css}</style>'
            f"<defs>{defs}</defs>{body}</svg>\n")


def main():
    import sys
    if len(sys.argv) > 2 and sys.argv[1] == "--preview":
        # every portrait animation, for picking one; does not touch assets/
        out = Path(sys.argv[2])
        out.mkdir(parents=True, exist_ok=True)
        for theme in THEMES:
            for anim in ANIMS:
                (out / f"stack-{anim}-{theme}.svg").write_text(stack(theme, anim), encoding="utf-8")
            for style in BUTTON_STYLES:
                for i, (name, color) in enumerate(BUTTONS):
                    (out / f"btn-{style}-{name}-{theme}.svg").write_text(
                        button(name, color, theme, style, i), encoding="utf-8")
        print("preview ok")
        return
    for theme in THEMES:
        (ASSETS / f"ascii-hero-{theme}.svg").write_text(hero(theme), encoding="utf-8")
        (ASSETS / f"ascii-stack-{theme}.svg").write_text(stack(theme), encoding="utf-8")
        for i, (name, color) in enumerate(BUTTONS):
            (ASSETS / f"ascii-btn-{name}-{theme}.svg").write_text(button(name, color, theme, idx=i), encoding="utf-8")
    print("ok")


if __name__ == "__main__":
    main()
