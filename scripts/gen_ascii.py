#!/usr/bin/env python3
"""Generate the animated ASCII SVGs for the profile README.

Every character gets its own x position, so the grid stays aligned no matter
which monospace font the viewer's browser picks. Animation is plain CSS inside
the SVG, which GitHub keeps when it shows the image.

Usage: python3 scripts/gen_ascii.py   (writes into assets/)
"""
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
FONT = "ui-monospace,SFMono-Regular,'DejaVu Sans Mono',Menlo,Consolas,'Liberation Mono',monospace"

YELLOW, PINK, GREEN, BLUE = "#FFD23F", "#FF90BC", "#A0E8AF", "#8EC5FF"

THEMES = {
    "dark": dict(
        bg="#0d1117", panel="#0b0f15", border="#30363d", bar="#161b22",
        text="#e6edf3", dim="#7d8590", faint="#3b434e",
        name="#FFF6E5", name_sh="#4a5260", satria=PINK, satria_sh="#7c3d5a",
        shine="#ffffff", prompt=GREEN, key=YELLOW,
        tags=(YELLOW, BLUE, GREEN), star=YELLOW,
        ink="#FFF6E5", skin="#F4C9A1", teal="#7FD0CB", shirt="#B4B4B4", scan="#FFD23F",
    ),
    "light": dict(
        bg="#ffffff", panel="#FFF6E5", border="#111111", bar="#FFD23F",
        text="#111111", dim="#6b6152", faint="#d9ccb4",
        name="#111111", name_sh="#c9b896", satria="#E0457F", satria_sh="#f3b3cb",
        shine="#FFD23F", prompt="#1f8a4c", key="#b3361f",
        tags=("#b07d00", "#1f6fd1", "#1f8a4c"), star="#e0a800",
        ink="#111111", skin="#c98b5a", teal="#2a9690", shirt="#6f6f6f", scan="#E0457F",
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

SCRAMBLE = "▓▒░█▚▞#%@"


def chars(x0, y, s, cw, cls="", fill=None, style=""):
    """One <text> whose characters sit on a fixed grid (spaces skipped)."""
    xs, out = [], []
    for i, ch in enumerate(s):
        if ch != " ":
            xs.append(f"{x0 + i * cw:.1f}")
            out.append(ch)
    if not out:
        return ""
    attrs = f' class="{cls}"' if cls else ""
    attrs += f' fill="{fill}"' if fill else ""
    attrs += f' style="{style}"' if style else ""
    return f'<text x="{" ".join(xs)}" y="{y:.1f}"{attrs}>{escape("".join(out))}</text>'


def typed(x0, y, s, cw, start, step, fill, extra=""):
    """Characters that appear one by one, like typing."""
    parts = []
    for i, ch in enumerate(s):
        if ch == " ":
            continue
        d = start + i * step
        parts.append(
            f'<text x="{x0 + i * cw:.1f}" y="{y:.1f}" fill="{fill}" class="ty" '
            f'style="animation-delay:{d:.2f}s"{extra}>{escape(ch)}</text>'
        )
    return "".join(parts)


def window(t, w, h, title):
    light = t is THEMES["light"]
    dots = "".join(
        f'<circle cx="{28 + i * 18}" cy="21" r="5.5" fill="{c}"'
        + (f' stroke="{t["border"]}" stroke-width="1.5"' if light else "") + "/>"
        for i, c in enumerate((PINK, "#ffffff" if light else YELLOW, GREEN))
    )
    return (
        f'<rect x="2" y="2" width="{w - 4}" height="{h - 4}" rx="14" fill="{t["panel"]}" '
        f'stroke="{t["border"]}" stroke-width="{3 if t is THEMES["light"] else 1.5}"/>'
        f'<path d="M2 16 a14 14 0 0 1 14 -14 H{w - 16} a14 14 0 0 1 14 14 V40 H2 Z" fill="{t["bar"]}"/>'
        f'<line x1="2" y1="40" x2="{w - 2}" y2="40" stroke="{t["border"]}" '
        f'stroke-width="{3 if t is THEMES["light"] else 1.5}"/>'
        f"{dots}"
        f'<text x="{w / 2}" y="26" text-anchor="middle" fill="{t["text"] if t is THEMES["light"] else t["dim"]}" '
        f'font-size="13">{escape(title)}</text>'
    )


BASE_CSS = """
text{font-family:%(font)s;white-space:pre}
.ty{opacity:0;animation:on .01s forwards}
@keyframes on{to{opacity:1}}
.fade{opacity:0;animation:fade .5s ease-out forwards}
@keyframes fade{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}
.cur{animation:blink 1.05s steps(1) infinite}
@keyframes blink{50%{opacity:0}}
"""

REDUCED = """
@media (prefers-reduced-motion:reduce){
*{animation:none!important}
.ty,.fade,.real,.row,.ln{opacity:1!important;transform:none!important}
.scr,.f2,.scan{opacity:0!important}
}
"""


def hero(theme):
    t = THEMES[theme]
    W, H = 800, 440
    fs, cw, lh = 15, 9.0, 17.6
    x0 = 30
    lines = []
    css = BASE_CSS.replace("%(font)s", FONT) + """
.scr{opacity:0;animation:scr .55s steps(1) forwards}
@keyframes scr{0%{opacity:1}30%{opacity:.55}60%{opacity:.85}100%{opacity:0}}
.real{opacity:0;animation:real .35s ease-out forwards}
@keyframes real{from{opacity:0;filter:brightness(2.2)}to{opacity:1;filter:none}}
.f1,.f2{animation:twinkle 1.2s steps(1) infinite}
.f2{animation-delay:-.6s}
@keyframes twinkle{0%{opacity:1}50%{opacity:0}}
.star{transform-box:fill-box;transform-origin:center;animation:pulse 2.4s ease-in-out infinite}
@keyframes pulse{0%,100%{transform:scale(1)}50%{transform:scale(1.12)}}
.tag{opacity:0;animation:fade .45s ease-out forwards}
"""
    body = [window(t, W, H, "rhmatzeka@jakarta: ~")]

    # $ whoami
    y = 72
    body.append(f'<text x="{x0}" y="{y}" fill="{t["prompt"]}" font-size="14">$</text>')
    body.append(f'<g font-size="14">{typed(x0 + 16, y, "whoami", 8.4, 0.25, 0.08, t["text"])}</g>')

    # big name, two rows
    rows = [("RAHMAT", False, 0), ("EKA SATRIA", True, 1)]
    letter_i = 0
    name_svg = []
    shine_defs = []
    for word, has_satria, r in rows:
        top = 104 + r * (6 * lh + 14)
        col = 0
        for li, letter in enumerate(word):
            g = GLYPHS[letter]
            width = len(g[0])
            is_satria = has_satria and li >= 4
            main = t["satria"] if is_satria else t["name"]
            shadow = t["satria_sh"] if is_satria else t["name_sh"]
            grad = "shineP" if is_satria else "shineN"
            if letter == " ":
                col += width
                continue
            delay = 0.95 + letter_i * 0.07
            letter_i += 1
            lx = x0 + col * cw
            scr, blk, sh = [], [], []
            for k, line in enumerate(g):
                yy = top + k * lh
                blocks = "".join(c if c == "█" else " " for c in line)
                shades = "".join(c if c not in " █" else " " for c in line)
                noise = "".join(
                    " " if c == " " else SCRAMBLE[(k * 7 + j * 3 + letter_i) % len(SCRAMBLE)]
                    for j, c in enumerate(line)
                )
                scr.append(chars(lx, yy, noise, cw))
                blk.append(chars(lx, yy, blocks, cw))
                sh.append(chars(lx, yy, shades, cw))
            name_svg.append(
                f'<g class="scr" style="animation-delay:{delay - 0.35:.2f}s" fill="{t["dim"]}">{"".join(scr)}</g>'
                f'<g class="real" style="animation-delay:{delay:.2f}s">'
                f'<g fill="{shadow}">{"".join(sh)}</g>'
                f'<g fill="url(#{grad})">{"".join(blk)}</g></g>'
            )
            col += width
    for gid, base in (("shineN", t["name"]), ("shineP", t["satria"])):
        shine_defs.append(
            f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="-300" y1="0" x2="-100" y2="60">'
            f'<stop offset="0" stop-color="{base}"/><stop offset=".45" stop-color="{base}"/>'
            f'<stop offset=".5" stop-color="{t["shine"]}"/><stop offset=".55" stop-color="{base}"/>'
            f'<stop offset="1" stop-color="{base}"/>'
            f'<animate attributeName="x1" values="-300;-300;800" keyTimes="0;.55;1" dur="5s" begin="2.2s" repeatCount="indefinite"/>'
            f'<animate attributeName="x2" values="-100;-100;1000" keyTimes="0;.55;1" dur="5s" begin="2.2s" repeatCount="indefinite"/>'
            f"</linearGradient>"
        )
    body.append(f'<g font-size="{fs}">{"".join(name_svg)}</g>')

    # twinkling ASCII star, top right (stands in for the old yellow star)
    star_a = ["    |    ", "  \\ | /  ", "--- * ---", "  / | \\  ", "    |    "]
    star_b = ["  .   .  ", "   \\ /   ", " -- + -- ", "   / \\   ", "  .   .  "]
    sx, sy = W - 150, 92
    def star(frame, cls):
        return f'<g class="{cls}">' + "".join(chars(sx, sy + i * 17, l, 10.2) for i, l in enumerate(frame)) + "</g>"
    body.append(
        f'<g class="fade" style="animation-delay:1.6s"><g class="star" fill="{t["star"]}" font-size="17" font-weight="bold">'
        f'{star(star_a, "f1")}{star(star_b, "f2")}</g></g>'
    )

    # tags as ASCII boxes
    ty0 = 104 + 2 * (6 * lh + 14) + 4
    tcw = 8.4
    tx = x0
    tag_svg = []
    for i, (label, color) in enumerate(zip(("WEB3", "AI AGENTS", "FULLSTACK"), t["tags"])):
        inner = f" {label} "
        box = ["┌" + "─" * len(inner) + "┐", "│" + inner + "│", "└" + "─" * len(inner) + "┘"]
        g = "".join(chars(tx, ty0 + k * 16, l, tcw) for k, l in enumerate(box))
        tag_svg.append(
            f'<g class="tag" style="animation-delay:{1.85 + i * 0.15:.2f}s" fill="{color}" font-weight="bold">{g}</g>'
        )
        tx += (len(box[0]) + 2) * tcw
    body.append(f'<g font-size="14">{"".join(tag_svg)}</g>')

    # closing prompt with blinking cursor
    cy = H - 24
    body.append(
        f'<g class="fade" style="animation-delay:2.4s" font-size="14">'
        f'<text x="{x0}" y="{cy}" fill="{t["prompt"]}">$</text>'
        f'<rect class="cur" x="{x0 + 16}" y="{cy - 12}" width="8.4" height="15" fill="{t["text"]}"/></g>'
    )

    return svg(W, H, css + REDUCED, "".join(shine_defs), "".join(body),
               "Hello, I'm Rahmat Eka Satria. Web3, AI agents, fullstack.")


def portrait(cols=38):
    """Turn the avatar into (char, region) cells. Yellow background becomes blank."""
    im = Image.open(ROOT / "scripts" / "avatar.jpg").convert("RGB").crop((88, 70, 336, 400))
    cw = im.width / cols
    chh = cw / 0.55
    rows = int(im.height / chh)
    px = im.load()
    grid = []
    for r in range(rows):
        line = []
        for c in range(cols):
            counts = {"ink": 0, "skin": 0, "teal": 0, "shirt": 0}
            tot = 0
            for y in range(int(r * chh), min(im.height, int((r + 1) * chh))):
                for x in range(int(c * cw), int((c + 1) * cw)):
                    R, G, B = px[x, y]
                    tot += 1
                    if R > 200 and G > 200 and B < 120:
                        continue
                    L = 0.3 * R + 0.59 * G + 0.11 * B
                    if L < 70:
                        counts["ink"] += 1
                    elif G > R and B > R:
                        counts["teal"] += 1
                    elif R > 200 and G > 160:
                        counts["skin"] += 1
                    else:
                        counts["shirt"] += 1
            n = sum(counts.values())
            if n / tot < 0.25:
                line.append((" ", None))
                continue
            ink = counts["ink"] / n
            fill = max(("skin", "teal", "shirt"), key=lambda k: counts[k])
            if ink > 0.45:
                line.append(("@", "ink"))
            elif ink > 0.22:
                line.append(("#", "ink"))
            elif ink > 0.08:
                line.append(({"skin": "+", "teal": "%", "shirt": "="}[fill], fill))
            else:
                line.append(({"skin": ":", "teal": "*", "shirt": "-"}[fill], fill))
        grid.append(line)
    return grid


def stack(theme):
    t = THEMES[theme]
    W = 800
    pcw, plh, pfs = 6.6, 11.4, 11
    grid = portrait()
    H = 70 + len(grid) * plh + 70
    css = BASE_CSS.replace("%(font)s", FONT) + """
.row{opacity:0;animation:fade .25s ease-out forwards}
.ln{opacity:0;animation:fade .35s ease-out forwards}
.scan{animation:scan 4.5s ease-in-out 2.8s infinite;opacity:0}
@keyframes scan{0%{opacity:0;transform:translateY(0)}8%{opacity:.18}92%{opacity:.18}100%{opacity:0;transform:translateY(%(scan)spx)}}
.sw{animation:sw 3s ease-in-out infinite}
@keyframes sw{0%,100%{transform:translateY(0)}50%{transform:translateY(-3px)}}
""".replace("%(scan)s", f"{len(grid) * plh - 10:.0f}")
    body = [window(t, W, H, "rhmatzeka@jakarta: ~/stack")]

    x0, y0 = 30, 72
    body.append(f'<text x="{x0}" y="{y0}" fill="{t["prompt"]}" font-size="14">$</text>')
    body.append(f'<g font-size="14">{typed(x0 + 16, y0, "neofetch", 8.4, 0.2, 0.07, t["text"])}</g>')

    # portrait, revealed row by row
    py = y0 + 26
    pr = []
    for r, line in enumerate(grid):
        yy = py + r * plh
        segs = []
        for region in ("ink", "skin", "teal", "shirt"):
            s = "".join(ch if reg == region else " " for ch, reg in line)
            segs.append(chars(x0, yy, s, pcw, fill=t[region]))
        pr.append(f'<g class="row" style="animation-delay:{0.9 + r * 0.035:.3f}s">{"".join(segs)}</g>')
    pw = len(grid[0]) * pcw
    body.append(f'<g font-size="{pfs}" font-weight="bold">{"".join(pr)}</g>')
    body.append(
        f'<rect class="scan" x="{x0 - 4}" y="{py - 10}" width="{pw + 8}" height="10" fill="{t["scan"]}"/>'
    )

    # info column
    ix = x0 + pw + 34
    icw, ilh, ifs = 7.8, 19.5, 13
    info = [
        ("head", "rhmatzeka@jakarta"),
        ("rule", "─" * 17),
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
    iy = py + 4
    out = []
    for i, (k, v) in enumerate(info):
        yy = iy + i * ilh
        d = 1.0 + i * 0.12
        if k == "head":
            seg = (chars(ix, yy, "rhmatzeka", icw, fill=t["key"], style="font-weight:bold")
                   + chars(ix + 9 * icw, yy, "@", icw, fill=t["text"])
                   + chars(ix + 10 * icw, yy, "jakarta", icw, fill=t["key"], style="font-weight:bold"))
        elif k == "rule":
            seg = chars(ix, yy, v, icw, fill=t["dim"])
        else:
            seg = (chars(ix, yy, k, icw, fill=t["key"], style="font-weight:bold")
                   + chars(ix + 8 * icw, yy, v, icw, fill=t["text"]))
        out.append(f'<g class="ln" style="animation-delay:{d:.2f}s">{seg}</g>')

    # neofetch colour blocks
    by = iy + len(info) * ilh + 8
    blocks = []
    for i, c in enumerate((t["ink"], PINK, YELLOW, GREEN, BLUE, "#c9a7ff", t["dim"], t["text"])):
        blocks.append(
            f'<g class="sw" style="animation-delay:{-i * 0.25:.2f}s">'
            f'<text x="{ix + i * 3 * icw:.1f} {ix + (i * 3 + 1) * icw:.1f} {ix + (i * 3 + 2) * icw:.1f}" '
            f'y="{by}" fill="{c}" font-size="{ifs + 2}">███</text></g>'
        )
    out.append(f'<g class="ln" style="animation-delay:{1.0 + len(info) * 0.12:.2f}s">{"".join(blocks)}</g>')
    body.append(f'<g font-size="{ifs}">{"".join(out)}</g>')

    cy = H - 24
    body.append(
        f'<g class="fade" style="animation-delay:3s" font-size="14">'
        f'<text x="{x0}" y="{cy}" fill="{t["prompt"]}">$</text>'
        f'<rect class="cur" x="{x0 + 16}" y="{cy - 12}" width="8.4" height="15" fill="{t["text"]}"/></g>'
    )
    alt = ("Tech stack: TypeScript, React, Next.js, Svelte, Tailwind, Node.js, Solidity, Rust, Python, "
           "Laravel, Flutter, Postgres. Ships on Monad, Base, Solana, Ethereum, Avalanche, Algorand. "
           "Daily driver: Debian, Hyprland, Neovim, Ghostty, Obsidian, Git.")
    return svg(W, round(H), css + REDUCED, "", "".join(body), alt)


BUTTONS = [
    ("portfolio", "portfolio", YELLOW),
    ("linkedin", "linkedin", BLUE),
    ("email", "email", PINK),
    ("telegram", "telegram", GREEN),
    ("instagram", "instagram", "#c9a7ff"),
]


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
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'role="img" aria-label="{escape(label)}"><style>{css}</style>'
        f"<defs>{defs}</defs>{body}</svg>\n"
    )


def main():
    for theme in THEMES:
        (ASSETS / f"ascii-hero-{theme}.svg").write_text(hero(theme), encoding="utf-8")
        (ASSETS / f"ascii-stack-{theme}.svg").write_text(stack(theme), encoding="utf-8")
    for name, label, color in BUTTONS:
        (ASSETS / f"ascii-btn-{name}.svg").write_text(button(label, color), encoding="utf-8")
    print("ok")


if __name__ == "__main__":
    main()
