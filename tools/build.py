#!/usr/bin/env python3
"""Generate the profile cards in assets/*.svg.

Everything visual on the profile comes from this file: the drawings, the card
layouts, the animations and the embedded font subsets. Edit the text below,
then run:

    pip install -r tools/requirements.txt
    python tools/build.py

Each SVG is self-contained (GitHub only renders SVGs that load nothing
external), so fonts are subset to the glyphs a card uses and inlined.
"""
from __future__ import annotations

import base64
import html
import io
import math
import random
import textwrap
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "tools" / "fonts"
OUT = ROOT / "assets"

# ── palette: royal blues, white, and the gold trim on Frieren's robe ──────────
INK = "#0b1a52"      # deepest blue, text on white cards
NIGHT = "#0d2170"
ROYAL = "#1a3fc4"
BLUE = "#3d73f5"
SKY = "#8db4ff"
MIST = "#b7ceff"     # secondary text on blue
ICE = "#dfe9ff"
PAPER = "#f7faff"
WHITE = "#ffffff"
SLATE = "#4460a8"    # secondary text on white
GOLD = "#ffc94d"
GOLD_INK = "#96640a"  # gold that stays readable on white
SKIN = "#ffe8dc"

W = 1000  # every card is 1000 units wide; README scales it to the column
ADV = 0.6  # JetBrains Mono advance width, in em

FONT_FILES = {
    ("J", 400): "JetBrainsMono-Regular.ttf",
    ("J", 700): "JetBrainsMono-Bold.ttf",
    ("M", 400): "Marcellus-Regular.ttf",
}

BASE_CSS = """
text{font-family:J,ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
.m{font-family:M,Georgia,serif}
.up{animation:up 1.1s cubic-bezier(.2,.7,.2,1) backwards}
@keyframes up{from{opacity:0;transform:translateY(10px)}}
.blink{animation:blink 1.1s steps(1) infinite}
@keyframes blink{50%{opacity:0}}
.ants{stroke-dasharray:3 6;animation:ants 1.4s linear infinite}
@keyframes ants{to{stroke-dashoffset:-18}}
.cw{animation:spin 90s linear infinite}
.ccw{animation:spin 60s linear infinite reverse}
@keyframes spin{to{transform:rotate(360deg)}}
.tw{animation:tw 3.6s ease-in-out infinite}
@keyframes tw{50%{opacity:.15}}
.sway{animation:sway 4.5s ease-in-out infinite alternate}
@keyframes sway{from{transform:rotate(-5deg)}to{transform:rotate(6deg)}}
.met{opacity:.55;animation:met 9s linear infinite backwards}
@keyframes met{0%{opacity:0;transform:translateX(0)}3%{opacity:1}13%{opacity:1}20%,100%{opacity:0;transform:translateX(620px)}}
.pet{animation:pet 14s linear infinite backwards}
@keyframes pet{0%{opacity:0;transform:translate(0,0) rotate(0)}10%{opacity:.95}80%{opacity:.8}100%{opacity:0;transform:translate(-420px,-150px) rotate(-540deg)}}
.glow{animation:glow 3.2s ease-in-out infinite alternate}
@keyframes glow{from{opacity:.45}to{opacity:1}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
"""


def esc(s: str) -> str:
    return html.escape(s, quote=False)


def delay(s: float) -> str:
    return f"animation-delay:{s:.2f}s"


def font_face(family: str, weight: int, chars: set[str]) -> str:
    font = TTFont(FONTS / FONT_FILES[(family, weight)])
    cmap = font.getBestCmap()
    missing = sorted(ch for ch in chars if ord(ch) not in cmap and not ch.isspace())
    if missing:
        raise SystemExit(f"{FONT_FILES[(family, weight)]} lacks glyphs: {ascii(missing)}")
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.layout_features = ["kern"] if family == "M" else []  # code stays free of ligatures
    opts.hinting = False
    sub = subset.Subsetter(opts)
    sub.populate(text="".join(sorted(chars | {" "})))
    sub.subset(font)
    buf = io.BytesIO()
    font.flavor = "woff2"
    font.save(buf)
    b64 = base64.b64encode(buf.getvalue()).decode()
    return (f"@font-face{{font-family:{family};font-weight:{weight};"
            f"src:url(data:font/woff2;base64,{b64}) format('woff2')}}")


class Card:
    RADIUS = 16

    def __init__(self, name: str, height: int, title: str, desc: str, *, sky, border):
        """sky = [(offset, colour), ...], the card's vertical background gradient."""
        self.name, self.h, self.title, self.desc = name, height, title, desc
        self.sky, self.border = sky, border
        self.body: list[str] = []
        self.defs: list[str] = []
        self.used: dict[tuple[str, int], set[str]] = {}

    def add(self, *parts: str) -> None:
        self.body.extend(parts)

    def text(self, x, y, s, *, size, fill, weight=400, serif=False, spacing=0,
             anchor=None, cls="", style=None, extra="") -> str:
        """One line. s is a string, or [(text, colour), ...] for several colours."""
        runs = [(s, None)] if isinstance(s, str) else s
        family = "M" if serif else "J"
        for t, _ in runs:
            self.used.setdefault((family, weight), set()).update(t)
        a = [f'x="{x:g}" y="{y:g}" font-size="{size:g}" fill="{fill}" xml:space="preserve"']
        if weight != 400:
            a.append(f'font-weight="{weight}"')
        if spacing:
            a.append(f'letter-spacing="{spacing:g}"')
        if anchor:
            a.append(f'text-anchor="{anchor}"')
        if serif or cls:
            a.append(f'class="{" ".join(filter(None, ["m" if serif else "", cls]))}"')
        if style:
            a.append(f'style="{style}"')
        inner = "".join(esc(t) if f is None else f'<tspan fill="{f}">{esc(t)}</tspan>' for t, f in runs)
        return f'<text {" ".join(a)} {extra}>{inner}</text>'

    def heading(self, y, s, *, note="", light=False) -> str:
        fg, sub = (INK, SLATE) if light else (WHITE, MIST)
        out = spark(64, y - 9, 9, GOLD if not light else "#e0a21c") + self.text(84, y, s, size=27, fill=fg, serif=True)
        if note:
            out += self.text(944, y - 2, note, size=13, fill=sub, anchor="end")
        return out

    def render(self) -> str:
        faces = "".join(font_face(f, wt, ch) for (f, wt), ch in sorted(self.used.items()))
        r, h = self.RADIUS, self.h
        stops = "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in self.sky)
        nl = "\n"
        return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {h}" width="{W}" height="{h}" role="img" aria-labelledby="t d">
<title id="t">{esc(self.title)}</title>
<desc id="d">{esc(self.desc)}</desc>
<defs>
<style>{faces}{BASE_CSS}</style>
<clipPath id="card"><rect width="{W}" height="{h}" rx="{r}"/></clipPath>
<linearGradient id="sky" x2="0" y2="1">{stops}</linearGradient>
{nl.join(self.defs)}
</defs>
<g clip-path="url(#card)">
<rect width="{W}" height="{h}" fill="url(#sky)"/>
{nl.join(self.body)}
</g>
<rect x=".75" y=".75" width="{W - 1.5}" height="{h - 1.5}" rx="{r}" fill="none" stroke="{self.border}" stroke-width="1.5"/>
</svg>
"""

    def save(self) -> None:
        svg = self.render()
        (OUT / f"{self.name}.svg").write_text(svg, encoding="utf-8", newline="\n")
        print(f"assets/{self.name}.svg  {len(svg) / 1024:6.1f} KB")


# ── drawing kit ───────────────────────────────────────────────────────────────

def spark(x, y, r, fill, cls="", style="") -> str:
    """Four-pointed star."""
    k = r * 0.16
    return (f'<path class="{cls}" style="{style}" fill="{fill}" d="M{x:g},{y - r:g} Q{x + k:.1f},{y - k:.1f} {x + r:g},{y:g} '
            f'Q{x + k:.1f},{y + k:.1f} {x:g},{y + r:g} Q{x - k:.1f},{y + k:.1f} {x - r:g},{y:g} '
            f'Q{x - k:.1f},{y - k:.1f} {x:g},{y - r:g}Z"/>')


def stars(rng, n, x1, y1, x2, y2, *, dim=1.0) -> str:
    out = []
    for i in range(n):
        x, y = rng.uniform(x1, x2), rng.uniform(y1, y2)
        r = rng.choice([.7, .8, 1, 1.2, 1.6])
        tw = f' class="tw" style="{delay(-rng.uniform(0, 4))}"' if i % 3 == 0 else ""
        out.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r}" fill="{WHITE}" opacity="{rng.uniform(.4, .95) * dim:.2f}"{tw}/>')
    return "".join(out)


def meteors(card: Card, spots) -> str:
    """spots = [(x, y, length, delay, colour), ...]; each falls toward the lower left."""
    out = []
    for i, (x, y, ln, dl, col) in enumerate(spots):
        card.defs.append(f'<linearGradient id="mt{i}"><stop offset="0" stop-color="{col}" stop-opacity="0"/>'
                         f'<stop offset="1" stop-color="{col}"/></linearGradient>')
        out.append(f'<g transform="translate({x} {y}) rotate(152)"><g class="met" style="{delay(dl)}">'
                   f'<path d="M0,0 L{ln},-1.3 A1.3,1.3 0 0 1 {ln},1.3Z" fill="url(#mt{i})"/>'
                   f'<circle cx="{ln}" r="2" fill="{WHITE}"/></g></g>')
    return "".join(out)


def ridge(base, h, amp, seed, *, step=20, jag=0.0) -> str:
    """Closed path for a hill or mountain line running the full width."""
    rng = random.Random(seed)
    ph = [rng.uniform(0, 6.28) for _ in range(3)]
    pts = []
    for x in range(0, W + step, step):
        y = base - amp * (.6 * math.sin(x / 170 + ph[0]) + .3 * math.sin(x / 73 + ph[1]) + .1 * math.sin(x / 31 + ph[2]))
        pts.append((x, y - rng.uniform(0, jag)))
    return "M0,%d L" % h + " ".join(f"{x},{y:.1f}" for x, y in pts) + f" L{W},{h}Z"


def flower_defs(card: Card) -> None:
    """Blue-moon weed: white petals shading to blue, gold heart."""
    petals = "".join(f'<path d="M0,0 C-5.5,-4 -5,-11 0,-13 C5,-11 5.5,-4 0,0Z" transform="rotate({a})"/>' for a in range(0, 360, 72))
    card.defs.append(
        f'<radialGradient id="petal" gradientUnits="userSpaceOnUse" cx="0" cy="0" r="13"><stop offset=".1" stop-color="{BLUE}"/>'
        f'<stop offset=".6" stop-color="{ICE}"/><stop offset="1" stop-color="{WHITE}"/></radialGradient>'
        f'<g id="fl"><g fill="url(#petal)">{petals}</g><circle r="2.7" fill="{GOLD}"/></g>'
        f'<path id="pt" d="M0,0 C-4,-3 -4,-9 0,-11 C4,-9 4,-3 0,0Z" fill="{ICE}"/>')


def field(rng, n, x1, x2, ground, h, *, scale=(.45, .8), stem="#2a56d6") -> str:
    """Swaying flowers rooted between ground(x) and the card's bottom edge."""
    spots = []
    for i in range(n):
        x = x1 + (x2 - x1) * (i + rng.uniform(0, 1)) / n  # one per slot, so they spread out
        top = ground(x)
        spots.append((rng.uniform(top, h + 6), x))
    out = []
    for y, x in sorted(spots):
        depth = (y - ground(x)) / max(h - ground(x), 1)
        s = scale[0] + (scale[1] - scale[0]) * depth
        ln = 20 + rng.uniform(0, 12)
        out.append(f'<g transform="translate({x:.0f} {y:.0f}) scale({s:.2f})"><g class="sway" style="{delay(-x / 160)}">'
                   f'<path d="M0,14 Q3,{-ln / 2:.0f} 0,{-ln:.0f}" stroke="{stem}" stroke-width="2" fill="none"/>'
                   f'<use href="#fl" transform="translate(0 {-ln:.0f}) scale(1 .82) rotate({rng.randrange(72)})"/></g></g>')
    return "".join(out)


def petals(rng, n, x1, x2, y1, y2) -> str:
    return "".join(
        f'<g transform="translate({rng.uniform(x1, x2):.0f} {rng.uniform(y1, y2):.0f})"><g class="pet" style="{delay(-i * 14 / n)}">'
        f'<use href="#pt" transform="scale({rng.uniform(.55, 1):.2f})"/></g></g>' for i in range(n))


def polygon(n, skip, r) -> str:
    pts, k = [], 0
    for _ in range(n):
        a = 2 * math.pi * k / n - math.pi / 2
        pts.append(f"{r * math.cos(a):.1f},{r * math.sin(a):.1f}")
        k += skip
    return "M" + " L".join(pts) + "Z"


def spell_circle(card: Card, cx, cy, r, runes: str) -> str:
    """A magic circle whose runes are code. Rings turn against each other."""
    ro = r * .9
    card.defs.append(f'<path id="runes" d="M0,{-ro:.1f} A{ro:.1f},{ro:.1f} 0 1 1 -.01,{-ro:.1f}"/>'
                     f'<radialGradient id="halo"><stop offset="0" stop-color="{SKY}" stop-opacity=".75"/>'
                     f'<stop offset=".55" stop-color="{BLUE}" stop-opacity=".35"/><stop offset="1" stop-color="{BLUE}" stop-opacity="0"/></radialGradient>')
    card.used.setdefault(("J", 700), set()).update(runes)
    ring = lambda rr, w, o=1: f'<circle r="{rr:.1f}" stroke-width="{w}" opacity="{o}"/>'  # noqa: E731
    gems = "".join(f'<g transform="rotate({a}) translate(0 {-r:.1f})"><circle r="7" fill="{ROYAL}"/><circle r="2.6" fill="{GOLD}" stroke="none"/></g>'
                   for a in range(0, 360, 60))
    size = r * .076
    length = 2 * math.pi * ro
    return (f'<g transform="translate({cx} {cy})"><circle r="{r * 1.45:.0f}" fill="url(#halo)" class="glow"/>'
            f'<g fill="none" stroke="{GOLD}">'
            f'<g class="cw">{ring(r, 1.6)}{ring(r * .84, 1)}'
            f'<text font-size="{size:.1f}" font-weight="700" fill="{WHITE}" stroke="none" xml:space="preserve">'
            f'<textPath href="#runes" textLength="{length - 4:.0f}" lengthAdjust="spacing">{esc(runes)}</textPath></text>{gems}</g>'
            f'<g class="ccw" stroke="{ICE}">{ring(r * .78, 1, .8)}<path d="'
            f'{polygon(3, 1, r * .78)}" stroke-width="1.2" opacity=".85"/><path d="{polygon(3, 1, r * .78)}" transform="rotate(180)" stroke-width="1.2" opacity=".85"/>'
            f'{ring(r * .39, 1, .8)}</g>'
            f'<g class="cw" stroke="{GOLD}"><path d="{polygon(8, 3, r * .39)}" stroke-width="1" opacity=".9"/></g>'
            '</g></g>')


def morph(a: str, b: str, dur: float) -> str:
    return (f'<animate attributeName="d" values="{a};{b};{a}" dur="{dur}s" repeatCount="indefinite" '
            'calcMode="spline" keyTimes="0;.5;1" keySplines=".45 0 .55 1;.45 0 .55 1"/>')


def frieren(card: Card, x, y, s=1.0, key="f") -> str:
    """Frieren seen from behind, staff in hand, wind from the right. Feet at (x, y)."""
    card.defs.append(
        f'<linearGradient id="hair{key}" x2="0" y2="1"><stop offset="0" stop-color="{WHITE}"/><stop offset=".55" stop-color="#eef3ff"/><stop offset="1" stop-color="{MIST}"/></linearGradient>'
        f'<linearGradient id="robe{key}" x2="1" y2=".4"><stop offset="0" stop-color="{MIST}"/><stop offset=".45" stop-color="{WHITE}"/><stop offset="1" stop-color="#cbdaff"/></linearGradient>')
    hair, robe = f"url(#hair{key})", f"url(#robe{key})"
    line = "#8ea9ea"

    def shape(a, b, fill, dur, extra=""):
        return f'<path d="{a}" fill="{fill}" {extra}>{morph(a, b, dur)}</path>'

    def stroke(a, b, col, w, dur):
        return f'<path d="{a}" fill="none" stroke="{col}" stroke-width="{w}" stroke-linecap="round">{morph(a, b, dur)}</path>'

    staff = (f'<path d="M57,6 L47,-250" stroke="#27398c" stroke-width="4.6" stroke-linecap="round"/>'
             f'<path d="M56,6 L46,-250" stroke="{SKY}" stroke-width="1.1" opacity=".8"/>'
             f'<path d="M50.6,-160 l-6,.2 M51.4,-140 l-6,.2 M46,-246 l5,-.2" stroke="{GOLD}" stroke-width="3"/>'
             # crescent head around a floating gem
             f'<path d="M47,-250 C22,-258 20,-296 46,-304 C32,-292 33,-268 48,-264 C62,-268 64,-290 52,-302 C76,-294 72,-258 47,-250Z" fill="{GOLD}"/>'
             f'<circle cx="48" cy="-283" r="17" fill="{SKY}" opacity=".45" class="glow"/>'
             f'<path d="M48,-294 L55,-283 L48,-272 L41,-283Z" fill="{WHITE}"/><path d="M48,-294 L55,-283 L48,-283Z" fill="{SKY}"/>')
    boots = (f'<path d="M-17,-52 L-4,-52 L-4,-6 Q-4,1 -11,1 L-20,1 Q-21,-5 -17,-9Z M4,-52 L17,-52 L17,-9 Q21,-5 20,1 L11,1 Q4,1 4,-6Z" fill="#13256f"/>'
             f'<path d="M-17,-30 H-4 M4,-30 H17" stroke="{GOLD}" stroke-width="2"/>')
    sk1 = "M-19,-140 L19,-140 C25,-108 33,-74 37,-46 Q20,-36 0,-39 Q-24,-34 -46,-44 C-38,-72 -26,-108 -19,-140Z"
    sk2 = "M-19,-140 L19,-140 C25,-108 32,-74 35,-46 Q16,-39 -4,-36 Q-30,-38 -55,-49 C-42,-74 -27,-108 -19,-140Z"
    ht1, ht2 = "M-44,-50 Q-23,-40 0,-45 Q20,-42 36,-52", "M-53,-55 Q-29,-44 -4,-42 Q16,-45 34,-52"
    fold1, fold2 = "M-6,-120 Q-10,-80 -20,-44 M10,-120 Q14,-84 16,-46", "M-6,-120 Q-12,-80 -27,-46 M10,-120 Q13,-84 13,-46"
    cp1 = "M-13,-198 L13,-198 C28,-192 33,-160 37,-124 Q18,-112 -2,-117 Q-24,-110 -46,-120 C-38,-158 -30,-190 -13,-198Z"
    cp2 = "M-13,-198 L13,-198 C28,-192 33,-160 35,-124 Q14,-116 -6,-114 Q-32,-114 -56,-127 C-42,-160 -30,-190 -13,-198Z"
    ct1, ct2 = "M-44.5,-126 Q-24,-116 -2,-123 Q18,-118 36,-130", "M-54,-133 Q-32,-120 -6,-120 Q14,-122 34,-130"
    arm = (f'<path d="M24,-176 Q42,-166 53,-152 L47,-142 Q32,-150 22,-158Z" fill="{NIGHT}"/>'
           f'<path d="M38,-167 L33,-150 M45,-161 L40,-146" stroke="{WHITE}" stroke-width="2.4"/>'
           f'<circle cx="51" cy="-148" r="5.4" fill="{SKIN}"/>')
    # twin tails: tied high at the sides, wind from the right
    la = "M-22,-250 C-44,-262 -60,-240 -60,-212 C-60,-176 -78,-146 -112,-106 C-96,-110 -84,-108 -72,-116 C-50,-136 -42,-172 -40,-204 C-39,-222 -34,-232 -24,-236Z"
    lb = "M-22,-250 C-44,-262 -62,-242 -64,-216 C-68,-182 -94,-158 -134,-132 C-116,-131 -100,-124 -84,-130 C-58,-146 -45,-176 -42,-206 C-40,-223 -34,-232 -24,-236Z"
    ra = "M22,-250 C44,-262 59,-240 58,-212 C57,-172 48,-134 20,-90 C21,-112 18,-128 23,-146 C34,-170 40,-196 39,-212 C38,-226 32,-232 24,-236Z"
    rb = "M22,-250 C44,-262 59,-240 57,-212 C54,-174 38,-140 4,-102 C9,-122 7,-136 14,-152 C30,-174 38,-198 38,-212 C38,-226 32,-232 24,-236Z"
    lsa, lsb = "M-34,-246 C-52,-232 -48,-194 -62,-164 C-70,-146 -80,-132 -92,-118", "M-34,-246 C-54,-232 -52,-196 -70,-170 C-82,-154 -96,-144 -110,-134"
    rsa, rsb = "M34,-246 C52,-230 48,-194 38,-160 C34,-142 30,-124 24,-108", "M34,-246 C52,-230 47,-194 32,-162 C26,-146 18,-130 10,-116"
    back = (f'<path d="M0,-264 C24,-264 33,-246 32,-224 C31,-206 22,-192 17,-184 Q0,-172 -17,-184 C-22,-192 -31,-206 -32,-224 C-33,-246 -24,-264 0,-264Z" fill="{hair}" stroke="{line}" stroke-width="1.2"/>'
            f'<path d="M0,-263 Q2,-226 0,-179 M-4,-261 Q-20,-254 -27,-241 M4,-261 Q20,-254 27,-241 M-8,-228 Q-11,-204 -10,-184 M8,-228 Q11,-204 10,-184 M-26,-232 Q-24,-208 -17,-192 M26,-232 Q24,-208 17,-192" '
            f'fill="none" stroke="{line}" stroke-width="1.2" stroke-linecap="round"/>')
    ears = "".join(
        f'<g transform="scale({m} 1)"><path d="M27,-226 Q44,-238 66,-240 Q55,-216 28,-212Z" fill="{SKIN}" stroke="#7d92d6" stroke-width="1.1" stroke-linejoin="round"/>'
        f'<path d="M34,-223 Q46,-231 56,-233" stroke="#e9b9a6" stroke-width="1.3" fill="none"/>'
        f'<path d="M36,-212 l3.4,8 l-3.4,8 l-3.4,-8Z" fill="{GOLD}"/>'
        f'<path d="M21,-254 L27,-236" stroke="{GOLD}" stroke-width="4.6" stroke-linecap="round"/></g>' for m in (-1, 1))
    shade = f'<path d="M-22,-184 Q0,-166 22,-184 L26,-172 Q0,-150 -26,-172Z" fill="{SKY}" opacity=".45"/>'
    return (f'<g transform="translate({x} {y}) scale({s})">'
            + staff + boots
            + shape(sk1, sk2, robe, 4.6) + stroke(fold1, fold2, line, 1.2, 4.6) + stroke(ht1, ht2, GOLD, 2.6, 4.6)
            + arm + shape(cp1, cp2, robe, 4.2, f'stroke="{line}" stroke-width="1"') + stroke(ct1, ct2, GOLD, 2.8, 4.2) + shade
            + shape(la, lb, hair, 3.8, f'stroke="{line}" stroke-width="1"') + stroke(lsa, lsb, line, 1.1, 3.8)
            + shape(ra, rb, hair, 3.8, f'stroke="{line}" stroke-width="1"') + stroke(rsa, rsb, line, 1.1, 3.8)
            + back + ears + "</g>")


def typing(card: Card, x, y, phrases, *, size, prompt=">>> ", char_t=0.075, hold=1.7,
           del_t=0.028, gap=0.4) -> str:
    """Prompt line that types and erases each phrase in turn (SMIL)."""
    cw = size * ADV
    px = x + len(prompt) * cw
    t, spans = 0.0, []
    for text, _ in phrases:
        n = len(text)
        ev = [(t + k * char_t, k) for k in range(1, n + 1)]
        t_end = ev[-1][0] + hold
        ev += [(t_end + i * del_t, k) for i, k in enumerate(range(n - 1, -1, -1))]
        t = ev[-1][0] + gap
        spans.append(ev)
    total = t

    def keyed(ev):
        pts = [(0.0, 0)] + [(tt / total, k * cw) for tt, k in ev]
        return ";".join(f"{tt:.4f}" for tt, _ in pts), [v for _, v in pts]

    out = [card.text(x, y, prompt.rstrip(), size=size, fill=GOLD, weight=700)]
    for i, ((text, fill), ev) in enumerate(zip(phrases, spans)):
        times, vals = keyed(ev)
        width0 = len(text) * cw + 2 if i == 0 else 0  # what shows without SMIL
        card.defs.append(
            f'<clipPath id="ty{i}"><rect x="{px:.1f}" y="{y - size:.1f}" width="{width0:.1f}" height="{size * 1.5:.1f}">'
            f'<animate attributeName="width" dur="{total:.2f}s" repeatCount="indefinite" calcMode="discrete" '
            f'keyTimes="{times}" values="{";".join(f"{v:.1f}" for v in vals)}"/></rect></clipPath>')
        out.append(f'<g clip-path="url(#ty{i})">' + card.text(px, y, text, size=size, fill=fill) + "</g>")
    times, vals = keyed(sorted(e for ev in spans for e in ev))
    out.append(f'<rect class="blink" x="{px:.1f}" y="{y - size * 0.82:.1f}" width="{cw * 0.9:.1f}" height="{size * 1.05:.1f}" fill="{GOLD}">'
               f'<animate attributeName="x" dur="{total:.2f}s" repeatCount="indefinite" calcMode="discrete" '
               f'keyTimes="{times}" values="{";".join(f"{px + v:.1f}" for v in vals)}"/></rect>')
    return "".join(out)


def pulse(cx, cy, *, r=3.5, color=GOLD, dur=2.2) -> str:
    return (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" stroke-width="1.4">'
            f'<animate attributeName="r" values="{r};{r * 3.4}" dur="{dur}s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values=".9;0" dur="{dur}s" repeatCount="indefinite"/></circle>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{color}"/>')


# ── cards ─────────────────────────────────────────────────────────────────────

NIGHT_SKY = [(0, "#0a1a5c"), (.45, "#173bb8"), (.8, "#2f66ea"), (1, "#8db4ff")]


def hero() -> None:
    c = Card("hero", 500, "Auvendra",
             "Frieren stands in a field of blue flowers under a meteor shower, in front of a spell circle written in code. "
             "Auvendra: AI automation, integration and systems. I like making things easier. "
             "Especially the repetitive stuff. Based in Lithuania, building with AI, open to work.",
             sky=NIGHT_SKY, border="#4d7df0")
    rng = random.Random(11)
    flower_defs(c)
    ground = lambda x: 452 - 34 * math.exp(-((x - 745) / 210) ** 2)  # noqa: E731
    hill = "M0,500 L" + " ".join(f"{x},{ground(x):.1f}" for x in range(0, W + 20, 20)) + f" L{W},500Z"

    c.add(stars(rng, 60, 520, 8, 990, 330), stars(rng, 36, 10, 8, 520, 330, dim=.55),
          meteors(c, [(560, 20, 130, .6, WHITE), (980, 40, 170, 2.1, WHITE), (700, -10, 110, 3.4, GOLD), (420, 10, 120, 4.6, WHITE),
                      (1010, 150, 150, 5.7, WHITE), (860, -10, 190, 6.9, WHITE), (300, 0, 100, 8.0, WHITE)]),
          f'<path d="{ridge(400, 500, 30, 5, jag=16)}" fill="#6c9afb" opacity=".55"/>',
          f'<path d="{ridge(424, 500, 20, 9, jag=6)}" fill="#3565e6" opacity=".8"/>',
          spell_circle(c, 745, 212, 172, "while bugs: fix(spell) · explain() · build() · test() · make_it_easier() · return magic · "),
          f'<path d="{hill}" fill="#1b44c9"/>',
          field(rng, 46, 0, 1000, ground, 500, scale=(.42, .7)),
          frieren(c, 748, 440, .98),
          field(rng, 34, 0, 1000, lambda x: ground(x) + 28, 506, scale=(.75, 1.05)),
          petals(rng, 12, 900, 1080, 330, 490))

    x = 56
    c.add(c.text(x, 62, "~/auvendra/grimoire", size=14, fill=MIST, cls="up", style=delay(.3)),
          c.text(x - 3, 148, "AUVENDRA", size=78, fill=WHITE, serif=True, spacing=3, cls="up", style=delay(.5)),
          c.text(x, 184, "AI AUTOMATION · INTEGRATION · SYSTEMS", size=14, fill=GOLD, weight=700, spacing=1.4, cls="up", style=delay(.7)),
          c.text(x, 242, "I like making things easier.", size=20, fill=WHITE, cls="up", style=delay(.9)),
          c.text(x, 272, "Especially the repetitive stuff.", size=20, fill=WHITE, cls="up", style=delay(1)),
          f'<g class="up" style="{delay(1.2)}">'
          + typing(c, x, 320, [("explain(idea)", WHITE), ("build(spell)", WHITE), ("test(spell)", WHITE), ("fix(spell)", GOLD)],
                   size=19) + "</g>")
    for i, (fx, k, v) in enumerate([(x, "BASE", "Lithuania · EET"), (x + 160, "MODE", "building with AI"),
                                    (x + 336, "STATUS", "open to work")]):
        g = c.text(fx, 366, k, size=12, fill=ICE, weight=700, spacing=1.5)
        if k == "STATUS":
            g += pulse(fx + 4, 386.5) + c.text(fx + 16, 391, v, size=14.5, fill=WHITE)
        else:
            g += c.text(fx, 391, v, size=14.5, fill=WHITE)
        c.add(f'<g class="up" style="{delay(1.4 + i * .1)}">{g}</g>')
    c.save()


SPELLS = [("Python", "the spell for making a chore", "do itself"),
          ("SQL", "the spell for asking a pile of", "data one clear question"),
          ("APIs", "the spell for getting two tools", "to talk to each other")]

KW, FN, VAR, NOTE = "#1f4fe0", GOLD_INK, INK, "#5a73b5"
CODE = [
    [("# finds the easy way", NOTE)],
    [("def ", KW), ("make_easier", FN), ("(task):", VAR)],
    [("    spell = ", VAR), ("explain", FN), ("(task)", VAR)],
    [("    while ", KW), ("bugs := ", VAR), ("test", FN), ("(spell):", VAR)],
    [("        spell = ", VAR), ("fix", FN), ("(spell, bugs)", VAR)],
    [("    return ", KW), ("spell", VAR)],
]


def grimoire() -> None:
    c = Card("grimoire", 430, "My grimoire",
             "An open spellbook. Left page, spells I'm learning: "
             + "; ".join(f"{n}, {a} {b}" for n, a, b in SPELLS)
             + ". Right page, a short Python function called make_easier: explain the task, "
             "then keep testing and fixing until there are no bugs left.",
             sky=[(0, "#2a5bea"), (1, "#7ba7ff")], border="#4d7df0")
    rng = random.Random(4)
    flower_defs(c)
    c.defs.append(f'<linearGradient id="pl"><stop offset="0" stop-color="{WHITE}"/><stop offset=".8" stop-color="{PAPER}"/><stop offset="1" stop-color="#c9d9ff"/></linearGradient>'
                  f'<linearGradient id="pr"><stop offset="0" stop-color="#c9d9ff"/><stop offset=".2" stop-color="{PAPER}"/><stop offset="1" stop-color="{WHITE}"/></linearGradient>')
    # cover, page edges, pages
    c.add(stars(rng, 40, 0, 0, 1000, 430),
          f'<path d="M34,50 Q260,22 500,54 Q740,22 966,50 V402 Q740,376 500,406 Q260,376 34,402Z" fill="{NIGHT}"/>'
          f'<path d="M40,56 Q260,28 500,60 Q740,28 960,56 V396 Q740,370 500,400 Q260,370 40,396Z" fill="none" stroke="{GOLD}" stroke-width="2"/>')
    for o in (6, 3, 0):
        c.add(f'<path d="M{54 - o},{44 + o} Q270,14 500,{52 + o} V{388 + o} Q270,{352 + o} {54 - o},{382 + o}Z" fill="url(#pl)" stroke="#a9c1fa" stroke-width=".8"/>'
              f'<path d="M{946 + o},{44 + o} Q730,14 500,{52 + o} V{388 + o} Q730,{352 + o} {946 + o},{382 + o}Z" fill="url(#pr)" stroke="#a9c1fa" stroke-width=".8"/>')
    c.add(f'<path d="M494,50 h12 V424 l-6,-9 l-6,9Z" fill="{GOLD}"/>')

    x = 92
    c.add(c.text(x, 92, "Spells I’m learning", size=27, fill=INK, serif=True),
          f'<path d="M{x},108 H452" stroke="{GOLD}" stroke-width="1.6"/>')
    for i, (name, a, b) in enumerate(SPELLS):
        y = 150 + i * 72
        c.add(f'<g class="up" style="{delay(.3 + i * .2)}">'
              + f'<g transform="translate({x + 17} {y + 6})"><g class="{"cw" if i % 2 else "ccw"}" fill="none" stroke="{BLUE}" stroke-width="1.3">'
              f'<circle r="17"/><path d="{polygon([3, 4, 5][i], [1, 1, 2][i], 17)}"/></g><circle r="3.4" fill="{GOLD}"/></g>'
              + c.text(x + 52, y - 1, name, size=17, fill=INK, weight=700)
              + c.text(x + 52, y + 20, a, size=14, fill=SLATE) + c.text(x + 52, y + 38, b, size=14, fill=SLATE) + "</g>")

    x, size, total = 548, 15.5, 15.0
    cw = size * ADV
    c.add(c.text(x, 92, "make_easier.py", size=17, fill=INK, weight=700),
          f'<path d="M{x},108 H908" stroke="{GOLD}" stroke-width="1.6"/>')
    t = .6
    for i, runs in enumerate(CODE):
        y, n = 146 + i * 30, sum(len(s) for s, _ in runs)
        lead = len(runs[0][0]) - len(runs[0][0].lstrip())
        end = t + (n - lead) * .055
        full = n * cw + 4
        c.defs.append(f'<clipPath id="cl{i}"><rect x="{x}" y="{y - 18}" width="{full:.0f}" height="26">'
                      f'<animate attributeName="width" dur="{total}s" repeatCount="indefinite" '
                      f'keyTimes="0;{t / total:.4f};{end / total:.4f};.97;1" values="0;{lead * cw:.0f};{full:.0f};{full:.0f};0"/></rect></clipPath>')
        c.add(f'<g clip-path="url(#cl{i})">' + c.text(x, y, runs, size=size, fill=INK) + "</g>")
        t = end + .3
    c.add(c.text(x, 342, [(">>> ", GOLD_INK), ("make_easier(everything)", INK)], size=size, fill=INK, weight=700),
          f'<rect class="blink" x="{x + 27 * cw + 3:.0f}" y="329" width="8" height="16" fill="{GOLD}"/>',
          petals(rng, 7, 620, 1040, 330, 430))
    c.save()


def method() -> None:
    c = Card("method", 330, "How I write a spell",
             "How I work: find what takes too much time, explain exactly what I want, build with AI, "
             "test it and explain what needs fixing, then put it to use and keep improving it.",
             sky=[(0, "#0e2478"), (1, "#2757e0")], border="#3d6cf0")
    c.add(stars(random.Random(3), 34, 0, 0, 1000, 120, dim=.6),
          c.heading(66, "How I write a spell", note="describe it · test it · fix it"))
    xs, y = [120, 310, 500, 690, 880], 170
    steps = [("Find", ["what keeps taking", "too much time?", "start there."]),
             ("Explain", ["what should it do?", "what goes where?", "write it all down."]),
             ("Build", ["AI writes the code.", "I give directions", "and check the result."]),
             ("Test", ["try it properly.", "find what breaks.", "explain the fix."]),
             ("Use", ["put it to use.", "see what's annoying.", "keep improving it."])]
    # loop from Test back to Explain
    c.add(f'<path d="M{xs[3]},{y - 28} C{xs[3]},{y - 64} {xs[1]},{y - 64} {xs[1]},{y - 28}" fill="none" stroke="{SKY}" stroke-width="1.6" class="ants"/>',
          c.text(500, y - 34, "↩ still bugs? cast it again", size=13, fill=ICE, anchor="middle"))
    cycle, travel = 7.5, .82
    c.add(f'<path d="M{xs[0]},{y} H{xs[-1]}" stroke="{SKY}" stroke-width="1.4" opacity=".6"/>')
    for i, (x, (name, lines)) in enumerate(zip(xs, steps)):
        t = travel * i / 4
        if i == 0:
            kt, vals = "0;.16;1", "1;0;0"
        else:
            e = min(t + .16, .999)
            kt, vals = f"0;{t - .01:.3f};{t:.3f};{e:.3f};1", "0;0;1;0;0"
        c.add(f'<g transform="translate({x} {y})"><circle r="24" fill="#1a40bd"/>'
              f'<circle r="31" fill="none" stroke="{GOLD}" stroke-width="2.4" opacity="0"><animate attributeName="opacity" dur="{cycle}s" repeatCount="indefinite" keyTimes="{kt}" values="{vals}"/></circle>'
              f'<g class="{"ccw" if i % 2 else "cw"}" fill="none" stroke="{WHITE}" stroke-width="1.3"><circle r="24"/><path d="{polygon(i + 3, 1 if i < 2 else 2 if i < 4 else 3, 24)}" stroke="{SKY}"/></g>'
              f'<circle r="4" fill="{GOLD}"/></g>',
              c.text(x, y + 60, name, size=22, fill=WHITE, serif=True, anchor="middle"))
        for j, ln in enumerate(lines):
            c.add(c.text(x, y + 88 + j * 20, ln, size=13.5, fill=ICE if j < 2 else MIST, anchor="middle"))
    c.add(f'<g>{spark(0, 0, 11, GOLD)}<circle r="3" fill="{WHITE}"/>'
          f'<animateMotion path="M{xs[0]},{y} H{xs[-1]}" dur="{cycle}s" repeatCount="indefinite" '
          f'keyPoints="0;1;1" keyTimes="0;{travel};1" calcMode="linear"/>'
          f'<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;{travel};{travel + .06:.2f};1" dur="{cycle}s" repeatCount="indefinite"/></g>')
    c.save()


def roles() -> None:
    steps = [("Automation", "Engineer"), ("Integration", "Engineer"), ("Applied AI", "Engineer"),
             ("Forward-Deployed", "/ Solutions Engineer"), ("Solutions", "Architect")]
    c = Card("roles", 340, "The road north",
             "Where I'm heading: " + ", then ".join(" ".join(r) for r in steps) + ".",
             sky=[(0, "#a9c6ff"), (.55, "#e6eeff"), (1, WHITE)], border="#a9c1fa")
    far = [(0, 190), (90, 128), (170, 176), (270, 104), (370, 170), (455, 118), (560, 178), (660, 86), (760, 150), (850, 86), (940, 130), (1000, 100)]
    c.add("<path d='M0,340 L" + " ".join(f"{x},{y}" for x, y in far) + f" L1000,340Z' fill='#7ea6fb'/>")
    for (x0, y0), (x, y), (x2, y2) in zip(far, far[1:], far[2:]):
        if y < y0 and y < y2:  # snow cap on every peak
            k = .42
            lx, ly, rx, ry = x + (x0 - x) * k, y + (y0 - y) * k, x + (x2 - x) * k, y + (y2 - y) * k
            c.add(f'<path d="M{x},{y} L{rx:.0f},{ry:.0f} L{x + (rx - x) * .4:.0f},{ry - 7:.0f} L{x:.0f},{(ly + ry) / 2 + 5:.0f} L{x + (lx - x) * .45:.0f},{ly - 8:.0f} L{lx:.0f},{ly:.0f}Z" fill="{WHITE}"/>')
    c.add(f'<path d="{ridge(180, 340, 12, 21, jag=5)}" fill="#c3d6ff"/>',
          f'<path d="M0,226 C90,222 250,230 310,219 S440,200 500,199 S630,214 690,208 S860,176 1000,162 V340 H0Z" fill="{WHITE}"/>',
          c.heading(62, "The road north", note="where I'm heading", light=True))
    pts = [(120, 240), (310, 239), (500, 219), (690, 228), (880, 199)]
    d = "M60,244 C90,240 100,240 120,240 S250,250 310,239 S440,220 500,219 S630,234 690,228 S820,206 880,199"
    c.add(f'<path d="{d}" fill="none" stroke="{BLUE}" stroke-width="2.4" stroke-linecap="round" class="ants"/>',
          frieren(c, 58, 247, .42, "r"))
    for i, ((x, y), (a, b)) in enumerate(zip(pts, steps)):
        last = i == 4
        c.add(f'<g class="up" style="{delay(.15 + i * .12)}">'
              + (pulse(x, y, r=6, color="#e0a21c") if last else f'<circle cx="{x}" cy="{y}" r="6" fill="{WHITE}" stroke="{ROYAL}" stroke-width="2.6"/>')
              + c.text(x, 284, a, size=15, fill=INK, weight=700, anchor="middle")
              + c.text(x, 305, b, size=14, fill=GOLD_INK if last else SLATE, weight=700 if last else 400, anchor="middle") + "</g>")
    # snowfall
    rng = random.Random(8)
    for i in range(26):
        x, dur = rng.uniform(0, 1000), rng.uniform(9, 16)
        c.add(f'<circle cx="{x:.0f}" cy="-6" r="{rng.uniform(1.2, 2.6):.1f}" fill="{WHITE}">'
              f'<animateTransform attributeName="transform" type="translate" values="0 0;{rng.uniform(-60, -20):.0f} 240" dur="{dur:.1f}s" begin="{-rng.uniform(0, dur):.1f}s" repeatCount="indefinite"/></circle>')
    c.save()


PROJECTS = [
    dict(title="Doom Discord Bot", kind="DISCORD BOT",
         desc="A Discord bot for an ARK tribe. It tracks activity, runs votes and timers, "
              "and handles invites and roles, so none of it has to be done by hand.",
         key="FOR", vals=["an ARK tribe"]),
    dict(title="Doomtribe", kind="WEBSITE",
         desc="A tribe's invite-only website: strats, clips, build templates, calculators "
              "and role sign-ups, with separate access for members, allies and admins.",
         key="LIVE", vals=["doomtribe.lol", "28 active users"], live=True),
    dict(title="OnlyUD", kind="REVIEW BUSINESS",
         desc="A software review business I ran myself. I tested products for user "
              "safety, wrote detailed reviews and ratings, and told developers what to fix.",
         key="BEFORE IT CLOSED", vals=["3,000 users", "$2,500 earned"]),
]


def projects() -> None:
    top, row = 96, 114
    c = Card("projects", top + row * len(PROJECTS) + 4, "Quest log",
             "Things I've worked on. " + " ".join(f"{p['title']}: {p['desc']} {', '.join(p['vals'])}." for p in PROJECTS),
             sky=[(0, "#2757e0"), (1, "#0e2478")], border="#3d6cf0")
    c.add(stars(random.Random(6), 26, 0, 0, 1000, 84, dim=.6),
          c.heading(62, "Quest log", note="what I've built and run"))
    for i, p in enumerate(PROJECTS):
        t = top + i * row
        lines = textwrap.wrap(p["desc"], 54)
        if len(lines) > 4:
            raise SystemExit(f"{p['title']}: write-up runs to {len(lines)} lines, a row fits 4")
        g = [f'<path d="M56,{t} H944" stroke="{SKY}" opacity=".45"/>',
             spark(64, t + 34, 7, GOLD, "tw", delay(-i)),
             c.text(84, t + 41, p["title"], size=22, fill=WHITE, serif=True),
             c.text(84, t + 64, p["kind"], size=12, fill=MIST, weight=700, spacing=1.4)]
        g += [c.text(318, t + 38 + j * 22, ln, size=14, fill=ICE) for j, ln in enumerate(lines)]
        g.append(c.text(944, t + 36, p["key"], size=12, fill=GOLD, weight=700, spacing=1.2, anchor="end"))
        if p.get("live"):
            g.append(pulse(944 - len(p["key"]) * (12 * ADV + 1.2) - 14, t + 32))
        g += [c.text(944, t + 60 + j * 21, v, size=14.5, fill=WHITE, anchor="end") for j, v in enumerate(p["vals"])]
        c.add(f'<g class="up" style="{delay(.15 + i * .12)}">' + "".join(g) + "</g>")
    c.save()


def footer() -> None:
    c = Card("field", 330, "The spell for a field of flowers",
             "A field of blue and white flowers under a night sky with falling stars, petals drifting on the wind. "
             "The small spells are the ones people keep using.",
             sky=NIGHT_SKY, border="#4d7df0")
    rng = random.Random(23)
    flower_defs(c)
    g1 = lambda x: 236 + 10 * math.sin(x / 140)  # noqa: E731
    hill = "M0,330 L" + " ".join(f"{x},{g1(x):.1f}" for x in range(0, W + 20, 20)) + f" L{W},330Z"
    c.add(stars(rng, 80, 0, 0, 1000, 190),
          meteors(c, [(760, 0, 130, 1, WHITE), (980, 20, 160, 3.2, GOLD), (520, -5, 110, 5.4, WHITE), (900, -10, 150, 7.2, WHITE)]),
          f'<path d="{ridge(222, 330, 22, 12, jag=10)}" fill="#6c9afb" opacity=".6"/>',
          f'<path d="{hill}" fill="#1b44c9"/>',
          petals(rng, 16, 150, 1100, 250, 330),
          c.text(500, 104, "The small spells are the ones", size=34, fill=WHITE, serif=True, anchor="middle", cls="up", style=delay(.3)),
          c.text(500, 146, "people keep using.", size=34, fill=GOLD, serif=True, anchor="middle", cls="up", style=delay(.5)),
          field(rng, 90, 0, 1000, g1, 330, scale=(.5, 1.1)),
          field(rng, 26, 0, 1000, lambda x: 312, 344, scale=(1.4, 1.9)))
    c.save()


def divider() -> None:
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} 32" width="{W}" height="32">
<defs><linearGradient id="fade" gradientUnits="userSpaceOnUse" x1="0" y1="16" x2="{W}" y2="16">
<stop offset="0" stop-color="{BLUE}" stop-opacity="0"/><stop offset=".45" stop-color="{BLUE}"/>
<stop offset=".55" stop-color="{BLUE}"/><stop offset="1" stop-color="{BLUE}" stop-opacity="0"/>
</linearGradient></defs>
<path d="M0 16H476M524 16H{W}" fill="none" stroke="url(#fade)" stroke-width="1.5"/>
{spark(500, 16, 12, "#e8ac2a")}{spark(480, 16, 4, BLUE)}{spark(520, 16, 4, BLUE)}
</svg>
'''
    (OUT / "divider.svg").write_text(svg, encoding="utf-8", newline="\n")
    print("assets/divider.svg")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    hero()
    grimoire()
    method()
    roles()
    projects()
    footer()
    divider()
