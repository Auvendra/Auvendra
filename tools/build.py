#!/usr/bin/env python3
"""Generate the profile cards in assets/*.svg.

Everything visual on the profile comes from this file: the picture grading, the
card layouts, the animations and the embedded font subsets. Edit the text
below, then run:

    pip install -r tools/requirements.txt
    python tools/build.py

Each SVG is self-contained (GitHub only renders SVGs that load nothing
external), so pictures and font subsets are inlined.
"""
from __future__ import annotations

import base64
import html
import io
import math
import random
import textwrap
from pathlib import Path

import numpy as np
from fontTools import subset
from fontTools.ttLib import TTFont
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "tools" / "src"
FONTS = ROOT / "tools" / "fonts"
OUT = ROOT / "assets"

# ── palette: royal blues, white, and gold light ───────────────────────────────
INK = "#0b1a52"      # text on white cards
DEEP = "#050d30"
NIGHT = "#0a1950"
ROYAL = "#1a3fc4"
BLUE = "#3d73f5"
SKY = "#8db4ff"
MIST = "#b7ceff"     # secondary text on blue
ICE = "#dfe9ff"
WHITE = "#ffffff"
SLATE = "#4460a8"    # secondary text on white
GOLD = "#ffc94d"
GOLD_INK = "#96640a"  # gold that stays readable on white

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
@keyframes up{from{opacity:0;transform:translateY(12px)}}
.blink{animation:blink 1.1s steps(1) infinite}
@keyframes blink{50%{opacity:0}}
.push{animation:push 16s ease-in-out infinite alternate}
@keyframes push{to{transform:scale(1.07)}}
.mote{opacity:.5;animation:mote 12s linear infinite}
@keyframes mote{0%{opacity:0;transform:translate(0,0)}20%{opacity:1}75%{opacity:.8}100%{opacity:0;transform:translate(-90px,-150px)}}
.fall{opacity:.6;animation:fall 11s linear infinite}
@keyframes fall{0%{opacity:0;transform:translate(0,0) rotate(0)}12%{opacity:1}80%{opacity:.9}100%{opacity:0;transform:translate(-120px,330px) rotate(200deg)}}
.drift{opacity:.7;animation:drift 13s linear infinite}
@keyframes drift{0%{opacity:0;transform:translate(0,0)}10%,85%{opacity:1}100%{opacity:0;transform:translate(-620px,-130px)}}
.ray{animation:ray 7s ease-in-out infinite alternate}
@keyframes ray{from{opacity:.15}to{opacity:.6}}
.bob{animation:bob 3.4s ease-in-out infinite alternate}
@keyframes bob{from{transform:translateY(12px)}to{transform:translateY(0)}}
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


# ── pictures ──────────────────────────────────────────────────────────────────

def load(name: str) -> np.ndarray:
    return np.asarray(Image.open(SRC / name).convert("RGB"), dtype=float) / 255


def mask(name: str) -> np.ndarray:
    return np.asarray(Image.open(SRC / name).convert("L"), dtype=float)[..., None] / 255


def lum(a: np.ndarray) -> np.ndarray:
    return a @ np.array([.299, .587, .114])


def smooth(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def ramp(t: np.ndarray, stops) -> np.ndarray:
    """Map brightness to colour through [(position, hex), ...]."""
    xs = [p for p, _ in stops]
    cs = np.array([[int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)] for _, c in stops])
    return np.stack([np.interp(t, xs, cs[:, k]) for k in range(3)], -1)


def library() -> np.ndarray:
    """Shadows go navy, sunlight stays gold, Frieren keeps the original colours."""
    a, m = load("library.jpg"), mask("library_mask.png")
    t = lum(a)
    blue = ramp(t, [(0, "#050d30"), (.2, "#0c1f66"), (.45, "#1d48c4"), (.7, "#6f9df8"), (1, "#f2f7ff")])
    gold = ramp(t, [(0, "#3a2500"), (.5, "#c98a1c"), (.8, "#ffd06a"), (1, "#fff4d6")])
    warm = (smooth(.5, .82, t) * smooth(.02, .25, a[..., 0] - a[..., 2]))[..., None]
    figure = a * np.array([.95, .97, 1.04]) + np.array([.02, .03, .05])
    return (blue * (1 - warm) + gold * warm) * (1 - m) + figure * m


def forest() -> np.ndarray:
    a, m = load("forest.jpg"), mask("forest_mask.png")
    blue = ramp(lum(a), [(0, "#050d30"), (.3, "#0f2878"), (.6, "#2453d8"), (.85, "#7ba6fb"), (1, "#e6efff")])
    return blue * (1 - m) + a * np.array([.98, .99, 1.05]) * m


def crystals() -> np.ndarray:
    a = load("crystals.jpg")[24:]
    colour = smooth(.06, .3, a.max(-1) - a.min(-1))
    k = ((1 - colour) * .75)[..., None]
    blue = ramp(lum(a), [(0, "#040a28"), (.3, "#152f86"), (.6, "#5b82e0"), (.85, "#c3d6ff"), (1, "#ffffff")])
    return blue * k + a * (1 - k)


def picture(a: np.ndarray, x, y, w, *, origin=None, quality=88, cls="push", over="") -> str:
    """Inline a picture at width w. origin = the point a slow push-in moves toward."""
    im = Image.fromarray((np.clip(a, 0, 1) * 255).round().astype(np.uint8))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=quality, optimize=True, progressive=True, subsampling=0)
    uri = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    h = w * im.height / im.width
    o = f' style="transform-origin:{origin[0]}px {origin[1]}px"' if origin else ""
    return f'<g class="{cls}"{o}><image href="{uri}" x="{x}" y="{y}" width="{w}" height="{h:.1f}"/>{over}</g>'


def fade(card: Card, key, x1, x2, colour, *, y1=0, y2=0) -> str:
    """Solid colour before (x1, y1), melting away by (x2, y2)."""
    card.defs.append(f'<linearGradient id="{key}" gradientUnits="userSpaceOnUse" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}">'
                     f'<stop offset="0" stop-color="{colour}"/><stop offset=".45" stop-color="{colour}" stop-opacity=".72"/>'
                     f'<stop offset="1" stop-color="{colour}" stop-opacity="0"/></linearGradient>')
    return f'<rect width="{W}" height="{card.h}" fill="url(#{key})"/>'


def typing(card: Card, x, y, phrases, *, size, prompt="", char_t=0.075, hold=1.7,
           del_t=0.028, gap=0.4) -> str:
    """A line that types and erases each phrase in turn (SMIL)."""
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

    out = [card.text(x, y, prompt.rstrip(), size=size, fill=GOLD, weight=700)] if prompt else []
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

def hero() -> None:
    c = Card("hero", 470, "Auvendra",
             "Frieren peeks out from between books on a shelf in golden light. Auvendra: video editor for hire, coder for fun. "
             "I edit videos. I also build bots, sites and scripts. Based in Lithuania, edits in DaVinci Resolve, open for hire.",
             sky=[(0, DEEP), (1, NIGHT)], border="#2b55d8")
    rng = random.Random(5)
    c.defs.append(f'<filter id="soft" x="-40%" y="-20%" width="180%" height="140%"><feGaussianBlur stdDeviation="22"/></filter><radialGradient id="dust"><stop offset="0" stop-color="#fff3cf"/><stop offset=".4" stop-color="{GOLD}" stop-opacity=".8"/><stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></radialGradient>'
                  f'<linearGradient id="beam" gradientUnits="userSpaceOnUse" x1="960" y1="0" x2="660" y2="420"><stop offset="0" stop-color="#ffe3a0" stop-opacity=".55"/><stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></linearGradient>')
    c.add(picture(library(), 300, -1, 842, origin=(690, 250), quality=90),
          f'<g filter="url(#soft)"><path class="ray" d="M1010,-20 L880,-20 L560,470 L690,470Z" fill="url(#beam)"/></g>',
          fade(c, "left", 320, 560, DEEP),
          fade(c, "floor", 0, 0, DEEP, y1=560, y2=380))
    for i in range(30):
        c.add(f'<circle class="mote" style="{delay(-i * .4)}" cx="{rng.uniform(520, 1040):.0f}" cy="{rng.uniform(120, 480):.0f}" r="{rng.choice([2, 2.5, 3, 4, 6])}" fill="url(#dust)"/>')
    x = 56
    c.add(c.text(x - 3, 134, "AUVENDRA", size=76, fill=WHITE, serif=True, spacing=2, cls="up", style=delay(.3)),
          c.text(x, 172, "VIDEO EDITOR FOR HIRE · CODER FOR FUN", size=15, fill=GOLD, weight=700, spacing=1.6, cls="up", style=delay(.5)),
          c.text(x, 234, "I edit videos.", size=21, fill=WHITE, cls="up", style=delay(.7)),
          c.text(x, 266, "I also build bots, sites, scripts.", size=21, fill=WHITE, cls="up", style=delay(.8)),
          f'<g class="up" style="{delay(1)}">'
          + typing(c, x, 322, [("animated titles", GOLD), ("captions", GOLD), ("discord bots", GOLD), ("websites", GOLD), ("game scripts", GOLD)],
                   size=20, prompt="") + "</g>")
    for i, (fx, k, v) in enumerate([(x, "BASE", "Lithuania"), (x + 128, "EDITS IN", "DaVinci Resolve"), (x + 304, "STATUS", "open for hire")]):
        g = c.text(fx, 388, k, size=12, fill=MIST, weight=700, spacing=1.5)
        if k == "STATUS":
            g += pulse(fx + 4, 408.5) + c.text(fx + 17, 413, v, size=14.5, fill=WHITE)
        else:
            g += c.text(fx, 413, v, size=14.5, fill=WHITE)
        c.add(f'<g class="up" style="{delay(1.2 + i * .1)}">{g}</g>')
    c.save()


SERVICES = ["Captions that move with the words", "Animated titles and text",
            "Light sweeps, outlines, callouts", "Edited in DaVinci Resolve"]


def edit() -> None:
    c = Card("edit", 460, "Video editor for hire",
             "Frieren rests against a tree, chin in hand. Video editor for hire: " + "; ".join(SERVICES).lower()
             + ". Below, a playhead runs along an editing timeline.",
             sky=[(0, DEEP), (1, NIGHT)], border="#2b55d8")
    c.add(picture(forest(), 226, 0, 918, origin=(720, 150), quality=90),
          fade(c, "left", 250, 560, DEEP), fade(c, "floor", 0, 0, DEEP, y1=312, y2=230),
          c.text(54, 92, "Video editor for hire", size=40, fill=WHITE, serif=True, cls="up", style=delay(.2)))
    for i, s in enumerate(SERVICES):
        y = 146 + i * 36
        c.add(f'<g class="up" style="{delay(.4 + i * .12)}"><rect x="56" y="{y - 12}" width="4" height="16" fill="{GOLD}"/>'
              + c.text(74, y + 1, s, size=17, fill=WHITE) + "</g>")

    # an editing timeline with a running playhead
    top, x0, x1, dur = 308, 92, 944, 16
    c.add(f'<rect y="{top - 10}" width="{W}" height="180" fill="{DEEP}"/><path d="M0,{top - 10} H{W}" stroke="#2b55d8"/>')
    for k in range(0, 41):
        x = x0 + (x1 - x0) * k / 40
        c.add(f'<path d="M{x:.1f},{top} v{9 if k % 5 == 0 else 5}" stroke="{SKY}" opacity=".6"/>')
    rows = [("T1", top + 18, 24, [(.04, .14, "captions"), (.2, .12, "captions"), (.36, .2, "captions"), (.62, .1, "title"), (.76, .2, "captions")]),
            ("V1", top + 48, 38, [(0, .17, "hook"), (.172, .25, "setup"), (.424, .19, "the good part"), (.616, .2, "payoff"), (.818, .182, "end")])]
    for name, y, h, clips in rows:
        c.add(c.text(56, y + h / 2 + 4.5, name, size=13, fill=MIST, weight=700))
        for a, w, label in clips:
            gold = name == "T1"
            c.add(f'<rect x="{x0 + a * (x1 - x0):.1f}" y="{y}" width="{w * (x1 - x0):.1f}" height="{h}" rx="4" fill="{GOLD if gold else ROYAL}" stroke="{"none" if gold else BLUE}"/>',
                  c.text(x0 + a * (x1 - x0) + 9, y + h / 2 + 4.5, label, size=13, fill=INK if gold else WHITE, weight=700 if gold else 400))
    rng, y = random.Random(9), top + 114
    c.add(c.text(56, y + 4.5, "A1", size=13, fill=MIST, weight=700))
    bars = []
    for k in range(170):
        x = x0 + (x1 - x0) * k / 170
        a = 3 + 14 * abs(math.sin(k / 9) * math.sin(k / 23 + 1)) * rng.uniform(.5, 1.1)
        bars.append(f"M{x:.1f},{y - a:.1f}v{2 * a:.1f}")
    c.add(f'<path d="{"".join(bars)}" stroke="{SKY}" stroke-width="2.4"/>',
          f'<g><path d="M0,{top - 4} V{top + 136}" stroke="{WHITE}" stroke-width="2"/><path d="M-7,{top - 6} h14 v8 l-7,8 l-7,-8Z" fill="{WHITE}"/>'
          f'<animateTransform attributeName="transform" type="translate" values="{x0} 0;{x1} 0" dur="{dur}s" repeatCount="indefinite"/></g>')
    c.save()


STACK = [("FOR HIRE", "Editing in DaVinci Resolve"), ("FOR FUN", "Bots, sites, scripts, apps"), ("LEARNING", "Python, SQL, APIs")]


def stack() -> None:
    c = Card("stack", 420, "What I do",
             "Frieren looks up through falling crystals. What I do. "
             + " ".join(f"{k.capitalize()}: {v}." for k, v in STACK),
             sky=[(0, DEEP), (1, NIGHT)], border="#2b55d8")
    rng = random.Random(2)
    c.add(picture(crystals(), 290, -14, 712, origin=(700, 200), quality=90),
          fade(c, "left", 300, 620, DEEP))
    for i in range(20):
        r = rng.uniform(3, 9)
        c.add(f'<g transform="translate({rng.uniform(480, 1060):.0f} {rng.uniform(-30, 160):.0f})"><path class="fall" style="{delay(-i * .55)}" '
              f'd="M0,{-r * 1.7:.1f} L{r * .7:.1f},{-r * .3:.1f} L{r * .2:.1f},{r * 1.7:.1f} L{-r * .7:.1f},{r * .2:.1f}Z" fill="{ICE}" stroke="{WHITE}" stroke-width=".8"/></g>')
    c.add(c.text(54, 104, "What I do", size=40, fill=WHITE, serif=True, cls="up", style=delay(.2)))
    for i, (k, v) in enumerate(STACK):
        y = 168 + i * 74
        c.add(f'<g class="up" style="{delay(.4 + i * .12)}">' + c.text(56, y, k, size=13, fill=GOLD, weight=700, spacing=1.6)
              + c.text(56, y + 29, v, size=20, fill=WHITE) + "</g>")
    c.save()


STEPS = [("Find", "a problem worth solving."), ("Plan", "exactly what it should do."),
         ("Build", "get a first version working."), ("Test", "use it properly. break it."),
         ("Fix", "find what's wrong, go again.")]


LOOP = 14.0  # seconds for one run through the steps
VISITS = [0, 1, 2, 3, 4, 3]  # which step the marker sits on, in order
LINES = {0: "hm?", 2: "looks fine.", 3: "it broke.", 4: "fixing it.", 5: "oh. it works."}  # visit -> speech bubble
BLINKS = [1.5, 3.2, 5.5, 5.8, 8.3, 10.9, 13.2]


def switch(windows, base=0) -> str:
    """Show an element only during [(start, end), ...] seconds of the loop."""
    kt, vals = ["0"], ["0"]
    for a, b in windows:
        if a <= 0:
            vals[0] = "1"
        else:
            kt.append(f"{a / LOOP:.4f}")
            vals.append("1")
        if b < LOOP:
            kt.append(f"{b / LOOP:.4f}")
            vals.append("0")
    return (f'<animate attributeName="opacity" calcMode="discrete" dur="{LOOP}s" repeatCount="indefinite" '
            f'keyTimes="{";".join(kt)}" values="{";".join(vals)}"/>')


def face(x, y, k, skin) -> str:
    """Blinking eyes and a talking mouth, drawn over the chibi in the picture's own 736 px coordinates."""
    dark = "#33191a"
    lids = (f'<g fill="{skin}"><path d="M204,392 L204,372 L209,360 L225,345 L233,335 L246,325 L262,321.5 L284,320 L302,322 L316,328 L329,338 L328,352 L326,396 L312,411 L262,412 L222,409Z"/>'
            '<path d="M430,331 L443,321 L460,314 L485,309.5 L505,312 L513,318 L524,327 L537,337 L547,349 L551,364 L547,380 L542,392 L520,399 L497,404 L450,406 L434,394 L431,360Z"/></g>'
            f'<g fill="none" stroke="{dark}" stroke-width="9" stroke-linecap="round"><path d="M206,384 Q262,414 322,390"/><path d="M438,388 Q494,408 547,376"/>'
            '<path d="M219,392 L209,403 M534,384 L545,394" stroke-width="6"/></g>')
    shut = "M381,470 C388,474 395,474 400,469 C395,475 388,476 381,473 C374,476 367,475 362,469 C367,474 374,474 381,470Z"
    half = "M381,457 C392,458 403,466 402,474 C400,483 391,484 381,484 C371,484 362,483 360,474 C359,466 370,458 381,457Z"
    wide = "M381,449 C397,449 413,457 410,468 C406,484 394,489 381,489 C368,489 356,484 352,468 C349,457 365,449 381,449Z"
    tall = "M381,443 C391,446 405,466 405,479 C403,491 392,491 381,491 C370,491 359,491 357,479 C357,466 371,446 381,443Z"
    step, talk, kt, vals = LOOP / len(VISITS), [], ["0"], [shut]
    for v, line in LINES.items():
        t = v * step + .12
        n = max(3, round(len(line) * .85))
        talk.append((t, t + n * .115 + .1))
        for i in range(n + 1):
            kt.append(f"{(t + i * .115) / LOOP:.4f}")
            vals.append(shut if i in (0, n) else [half, wide, half, tall, shut, wide, half, shut, tall][i % 9])
    kt.append("1")
    vals.append(shut)
    mouth = (f'<g opacity="0"><path d="M381,434 C400,436 415,460 414,480 C412,498 396,499 381,499 C366,499 350,498 348,480 C347,460 362,436 381,434Z" fill="{skin}"/>'
             f'<path d="{shut}" fill="#ea9f95" stroke="{dark}" stroke-width="5.4" stroke-linejoin="round"><animate attributeName="d" dur="{LOOP}s" repeatCount="indefinite" '
             f'keyTimes="{";".join(kt)}" values="{";".join(vals)}"/></path>{switch(talk)}</g>')
    return (f'<g transform="translate({x} {y}) scale({k:.4f})">{mouth}'
            f'<g opacity="0">{lids}{switch([(b, b + .14) for b in BLINKS])}</g></g>')


def method() -> None:
    c = Card("method", 420, "How I build",
             "How I build: " + " ".join(f"{a}, {b}" for a, b in STEPS)
             + " Beside it, a wide-eyed chibi Frieren blinks and talks it through: " + " ".join(LINES.values()),
             sky=[(0, WHITE), (1, WHITE)], border="#b5caff")
    chibi = np.clip(load("chibi.jpg") / .965, 0, 1)
    skin = "#" + "".join(f"{round(v * 255):02x}" for v in np.median(chibi[415:432, 330:430].reshape(-1, 3), axis=0))
    c.add(picture(chibi, 604, 36, 396, cls="bob", quality=90, over=face(604, 36, 396 / 736, skin)),
          fade(c, "ear", 604, 640, WHITE),
          c.text(54, 82, "How I build", size=34, fill=INK, serif=True))
    ys, n = [138 + i * 58 for i in range(5)], len(VISITS)
    c.add(f'<path d="M66,{ys[0]} V{ys[-1]}" stroke="#b5caff" stroke-width="2"/>')
    for y, (name, line) in zip(ys, STEPS):
        c.add(f'<circle cx="66" cy="{y}" r="7" fill="{WHITE}" stroke="{ROYAL}" stroke-width="2.6"/>',
              c.text(94, y + 7, name, size=23, fill=INK, serif=True), c.text(196, y + 6, line, size=16, fill=SLATE))
    kt = [t for i in range(n) for t in (i / n, (i + .75) / n)] + [1]
    vals = [f"66 {ys[k]}" for k in VISITS for _ in (0, 1)] + [f"66 {ys[0]}"]
    c.add(f'<g><circle r="12" fill="{GOLD}" opacity=".35"/><circle r="7" fill="#f2b32c"/><animateTransform attributeName="transform" type="translate" dur="{LOOP}s" repeatCount="indefinite" '
          f'keyTimes="{";".join(f"{k:.3f}" for k in kt)}" values="{";".join(vals)}"/></g>')
    for v, line in LINES.items():
        a = v * LOOP / n
        c.add(f'<g opacity="{int(line == "it broke.")}"><path d="M584,48 h150 a12,12 0 0 1 12,12 v30 a12,12 0 0 1 -12,12 h-22 l12,20 l-32,-20 h-108 a12,12 0 0 1 -12,-12 v-30 a12,12 0 0 1 12,-12Z" fill="{ROYAL}"/>'
              + c.text(659, 81, line, size=17, fill=WHITE, weight=700, anchor="middle") + switch([(a, a + LOOP / n)]) + "</g>")
    c.save()


PROJECTS = [
    dict(title="ark.em", kind="GAME SCRIPT",
         desc="My biggest project: a script for ARK with ESP, a custom HUD, a live map, "
              "throw predictions, a structure planner and bots that do the farming.",
         key="SIZE", vals=["99,000+ lines", "source is private"]),
    dict(title="Doom Discord Bot", kind="DISCORD BOT",
         desc="A Discord bot for an ARK tribe. It tracks activity, runs votes and timers, "
              "and handles invites and roles, so none of it has to be done by hand.",
         key="FOR", vals=["an ARK tribe"]),
    dict(title="Doomtribe", kind="WEBSITE",
         desc="A tribe's invite-only website: strats, clips, build templates, calculators "
              "and role sign-ups, with separate access for members, allies and admins.",
         key="LIVE", vals=["doomtribe.lol", "28 active users"], live=True),
    dict(title="Small apps", kind="DESKTOP",
         desc="Little Windows apps written in Rust: a stopwatch that uses zero CPU while "
              "paused, a recording converter, and one that turns PNG frames into video.",
         key="WRITTEN IN", vals=["Rust"]),
    dict(title="OnlyUD", section="And one business", kind="REVIEW BUSINESS",
         desc="A software review business I ran myself. I tested products for user "
              "safety, wrote detailed reviews and ratings, and told developers what to fix.",
         key="BEFORE IT CLOSED", vals=["3,000 users", "$2,500 earned"]),
]


def projects() -> None:
    top, row, gap = 104, 114, 66
    c = Card("projects", top + row * len(PROJECTS) + gap + 4, "Coder for fun",
             "Coder for fun. " + " ".join(f"{p['title']}: {p['desc']} {', '.join(p['vals'])}." for p in PROJECTS),
             sky=[(0, "#2456e6"), (1, "#0f2a8f")], border="#3d6cf0")
    c.add(c.text(54, 70, "Coder for fun", size=34, fill=WHITE, serif=True))
    shift = 0
    for i, p in enumerate(PROJECTS):
        if "section" in p:
            shift = gap
            c.add(c.text(54, top + i * row + gap - 18, p["section"], size=27, fill=WHITE, serif=True))
        t = top + i * row + shift
        lines = textwrap.wrap(p["desc"], 54)
        if len(lines) > 4:
            raise SystemExit(f"{p['title']}: write-up runs to {len(lines)} lines, a row fits 4")
        g = [f'<path d="M56,{t} H944" stroke="{SKY}" opacity=".45"/>',
             c.text(56, t + 41, p["title"], size=22, fill=WHITE, serif=True),
             c.text(56, t + 64, p["kind"], size=12, fill=MIST, weight=700, spacing=1.4)]
        g += [c.text(318, t + 38 + j * 22, ln, size=14, fill=ICE) for j, ln in enumerate(lines)]
        g.append(c.text(944, t + 36, p["key"], size=12, fill=GOLD, weight=700, spacing=1.2, anchor="end"))
        if p.get("live"):
            g.append(pulse(944 - len(p["key"]) * (12 * ADV + 1.2) - 14, t + 32))
        g += [c.text(944, t + 60 + j * 21, v, size=14.5, fill=WHITE, anchor="end") for j, v in enumerate(p["vals"])]
        c.add(f'<g class="up" style="{delay(.15 + i * .12)}">' + "".join(g) + "</g>")
    c.save()


def footer() -> None:
    c = Card("contact", 440, "Got footage? I'm open for hire.",
             "Pixel art of Frieren holding flowers in tall grass, staff behind, under a blue sky. "
             "Got footage? I'm open for hire.",
             sky=[(0, "#3a6fd0"), (1, "#163a8c")], border="#6f9df8")
    rng = random.Random(3)
    c.add(picture(load("pixel.jpg"), 0, -14, 1000, origin=(500, 330), quality=92),
          fade(c, "corner", 0, 420, "#0c2a86", y1=0, y2=230))
    for i in range(26):
        s = rng.choice([4, 4, 5, 7])
        c.add(f'<rect class="drift" style="{delay(-i * .5)}" x="{rng.uniform(320, 1240):.0f}" y="{rng.uniform(310, 500):.0f}" width="{s}" height="{s}" fill="{GOLD if i % 5 == 0 else WHITE}"/>')
    c.add(c.text(54, 84, "Got footage?", size=44, fill=WHITE, serif=True, cls="up", style=delay(.2)),
          c.text(56, 122, "I'm open for hire.", size=17, fill=WHITE, cls="up", style=delay(.4)))
    c.save()


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    hero()
    edit()
    stack()
    method()
    projects()
    footer()
