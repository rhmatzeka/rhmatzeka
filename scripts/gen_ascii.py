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
        ink="#FFF6E5", skin="#F4C9A1", teal="#7FD0CB", shirt="#9aa3ad", pack="#5b6573",
        dots=(PINK, YELLOW, GREEN), dot_stroke=None,
    ),
    "light": dict(
        panel="#FFF6E5", border="#111111", bar="#FFD23F", title="#111111",
        text="#111111", dim="#6b6152",
        name="#111111", name_sh="#c9b896", satria="#E0457F", satria_sh="#f3b3cb",
        shine="#FFD23F", prompt="#1f8a4c", key="#b3361f",
        tags=("#a87700", "#1f6fd1", "#1f8a4c"),
        gem=("#e0a800", "#E0457F", "#1f6fd1", "#1f8a4c"),
        ink="#111111", skin="#c47f4a", teal="#21857f", shirt="#7a7a7a", pack="#3a3a3a",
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
    lh_ratio units tall, so the numbers stay short.
    """
    rows = {}
    for (r, c), (ch, k) in cells.items():
        rows.setdefault((k, r), []).append((c, ch))
    out = []
    for k in sorted({k for k, _ in rows}, key=str):
        spans = []
        for (kk, r), items in sorted(rows.items(), key=lambda kv: (str(kv[0][0]), kv[0][1])):
            if kk != k:
                continue
            items.sort()
            spans.append(f'<tspan x="{" ".join(str(c) for c, _ in items)}" y="{f2(r * lh_ratio)}">'
                         f'{escape("".join(ch for _, ch in items))}</tspan>')
        out.append(f'<text class="{colors[k]}">{"".join(spans)}</text>')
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

def portrait(cols=52):
    """Avatar -> {(row, col): (char, region)}. Lines follow the direction of the drawing."""
    im = Image.open(ROOT / "scripts" / "avatar.jpg").convert("RGB").crop((88, 66, 336, 400))
    cw = im.width / cols
    chh = cw / 0.55
    rows = int(im.height / chh)
    px = im.load()

    def region(R, G, B):
        if R > 200 and G > 200 and B < 120:
            return None
        if 0.3 * R + 0.59 * G + 0.11 * B < 70:
            return "ink"
        if G > R and B > R:
            return "teal"
        if R > 200 and G > 160:
            return "skin"
        return "shirt"

    cells = {}
    for r in range(rows):
        for c in range(cols):
            x0, x1 = int(c * cw), int((c + 1) * cw)
            y0, y1 = int(r * chh), min(im.height, int((r + 1) * chh))
            cnt = {"ink": 0, "skin": 0, "teal": 0, "shirt": 0}
            pts, tot = [], 0
            for y in range(y0, y1):
                for x in range(x0, x1):
                    k = region(*px[x, y])
                    tot += 1
                    if k:
                        cnt[k] += 1
                        if k == "ink":
                            pts.append((x - x0, y - y0))
            if sum(cnt.values()) / tot < 0.3:
                continue
            ink = cnt["ink"] / tot
            fill = max(("skin", "teal", "shirt"), key=lambda k: cnt[k])
            if ink > 0.55:
                cells[(r, c)] = ("@", "ink")
            elif ink > 0.12:
                mx = sum(p[0] for p in pts) / len(pts)
                my = sum(p[1] for p in pts) / len(pts)
                sxx = sum((p[0] - mx) ** 2 for p in pts)
                syy = sum((p[1] - my) ** 2 for p in pts)
                sxy = sum((p[0] - mx) * (p[1] - my) for p in pts)
                an = (math.degrees(0.5 * math.atan2(2 * sxy, sxx - syy)) + 180) % 180
                ecc = math.hypot(sxx - syy, 2 * sxy) / (sxx + syy + 1e-9)
                if ecc < 0.35:
                    ch = "#"
                elif an < 22 or an > 158:
                    ch = "-"
                elif an < 68:
                    ch = "\\"
                elif an < 112:
                    ch = "|"
                else:
                    ch = "/"
                cells[(r, c)] = (ch, "ink")
            else:
                cells[(r, c)] = ({"skin": ".", "teal": "%", "shirt": ":"}[fill], fill)
    return cells, rows, cols


def spin_frames(cells, rows, cols, n):
    """Rotate the portrait around a vertical axis, with a back side, z-buffered."""
    ext = {}
    for (r, c) in cells:
        lo, hi = ext.get(r, (c, c))
        ext[r] = (min(lo, c), max(hi, c))
    torso_from = min(r for (r, c), (_, k) in cells.items() if k == "teal")
    x_axis = sum(c for (_, c) in cells) / len(cells)
    pts = []
    for (r, c), (ch, k) in cells.items():
        lo, hi = ext[r]
        mid, half = (lo + hi) / 2, (hi - lo) / 2 + 0.6
        u = max(-1.0, min(1.0, (c - mid) / half))
        nz = math.sqrt(max(0.0, 1 - u * u))
        z = (0.85 if r < torso_from else 0.42) * half * nz
        pts.append((r, c - x_axis, z, u, nz, ch, k, 1))
        # back side: hair on the head, backpack on the torso, sleeves at the edges
        if r < torso_from:
            bch, bk = ("@" if nz > 0.5 else "#"), "ink"
        elif abs(u) > 0.62:
            bch, bk = "%", "teal"
        else:
            bch, bk = ("#" if nz > 0.55 else "="), "pack"
        pts.append((r, c - x_axis, -z, u, -nz, bch, bk, -1))
    frames = []
    for i in range(n):
        p = i / n
        th = 2 * math.pi * (p * p * (3 - 2 * p))  # ease in and out
        ct, st = math.cos(th), math.sin(th)
        zbuf, out = {}, {}
        for r, x, z, u, nz, ch, k, side in pts:
            xr = x * ct + z * st
            zr = -x * st + z * ct
            col = round(x_axis + xr)
            key = (r, col)
            if key in zbuf and zbuf[key] >= zr - (0.01 if side > 0 else -0.01):
                continue
            zbuf[key] = zr
            facing = -u * st * (1 if side > 0 else -1) + nz * ct
            if i and facing < 0.28:
                ch = "." if facing < 0.12 else ":"
            out[key] = (ch, k)
        frames.append(out)
    return frames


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
    cells, rows, cols = portrait()
    H = round(70 + rows * plh + 64)
    x0, y0 = 30, 72
    px0, py0 = x0, y0 + 26
    colors = {k: k[0] for k in ("ink", "skin", "teal", "shirt", "pack")}
    colors["shirt"] = "h"

    # one loop: assemble -> hold -> 3D spin -> hold -> shatter -> (gone) -> again
    T, start = 13.0, 1.1
    a_end, s_from, s_to, b_from, b_to = 0.13, 0.27, 0.67, 0.78, 0.95
    css = BASE_CSS + """
.ln{opacity:0;animation:fade .35s ease-out forwards}
.sw{animation:sw 3s ease-in-out infinite}
@keyframes sw{0%,100%{transform:translateY(0)}50%{transform:translateY(-3px)}}
.pc{transform-box:fill-box;transform-origin:center}
"""
    css += "".join(f".{v}{{fill:{t[k]}}}" for k, v in colors.items())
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
    frames = spin_frames(cells, rows, cols, 44)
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
