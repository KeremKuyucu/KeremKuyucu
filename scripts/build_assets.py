"""Builds assets/*.svg in the kuyucu.dev "Copper" circuit-board style.

GitHub blocks webfonts inside SVG images, so all text is outlined as paths.
Edit the copy or colours here, then regenerate:

    pip install fonttools brotli
    python scripts/build_assets.py ../kuyucu.dev/app/fonts
"""
import sys
from functools import lru_cache
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

FONTS = Path(sys.argv[1] if len(sys.argv) > 1 else "../kuyucu.dev/app/fonts")
OUT = Path(__file__).resolve().parent.parent / "assets"

# (light, dark), copied from app/globals.css in kuyucu.dev
COLORS = {
    "board": ("#0e4434", "#0c3b2d"),
    "on": ("#eef7f1", "#e8f4ec"),
    "muted": ("#b2d3c4", "#a6cab9"),
    "raised": ("#165542", "#134b3a"),
    "trace": ("#34775f", "#2c6a54"),
    "live": ("#f4a670", "#f4a670"),
    "live-on": ("#3b1802", "#3b1802"),
    "surface": ("#e7ece6", "#19211c"),
    "text": ("#17201b", "#e1e8e2"),
    "primary": ("#8f4418", "#f2a873"),
    "tonal": ("#cfe3d6", "#2f463a"),
    "tonal-on": ("#0d2419", "#cfe6d7"),
}


@lru_cache(None)
def fonts(weight):
    return [
        instantiateVariableFont(
            TTFont(FONTS / f"PlusJakartaSans-{name}.woff2"), {"wght": weight}
        )
        for name in ("latin", "latin-ext")
    ]


def kern(font, left, right):
    if "GPOS" not in font:
        return 0
    gpos = font["GPOS"].table
    indices = {
        i
        for rec in gpos.FeatureList.FeatureRecord
        if rec.FeatureTag == "kern"
        for i in rec.Feature.LookupListIndex
    }
    for i in sorted(indices):
        for sub in gpos.LookupList.Lookup[i].SubTable:
            sub = getattr(sub, "ExtSubTable", sub)
            if sub.LookupType != 2 or left not in sub.Coverage.glyphs:
                continue
            if sub.Format == 1:
                pairs = sub.PairSet[sub.Coverage.glyphs.index(left)].PairValueRecord
                value = next((p.Value1 for p in pairs if p.SecondGlyph == right), None)
                if value is None:
                    continue
            else:
                c1 = sub.ClassDef1.classDefs.get(left, 0)
                c2 = sub.ClassDef2.classDefs.get(right, 0)
                value = sub.Class1Record[c1].Class2Record[c2].Value1
            return getattr(value, "XAdvance", 0) or 0
    return 0


def text(s, x, y, size, weight, color, tracking=0.0, anchor="start"):
    """Outlined text; tracking is in em. Returns (svg, width)."""
    glyphs, pen_x, prev = [], 0.0, None
    for ch in s:
        font = next((f for f in fonts(weight) if ord(ch) in f.getBestCmap()), None)
        if font is None:
            raise SystemExit(f"No glyph for {ch!r}")
        name = font.getBestCmap()[ord(ch)]
        scale = size / font["head"].unitsPerEm
        if prev and prev[0] is font:
            pen_x += kern(font, prev[1], name) * scale
        glyphs.append((font, name, pen_x, scale))
        pen_x += font["hmtx"][name][0] * scale + tracking * size
        prev = (font, name)
    width = pen_x - tracking * size
    x -= {"start": 0, "middle": width / 2, "end": width}[anchor]
    d = []
    for font, name, gx, scale in glyphs:
        gs = font.getGlyphSet()
        pen = SVGPathPen(gs, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
        gs[name].draw(TransformPen(pen, (scale, 0, 0, -scale, x + gx, y)))
        d.append(pen.getCommands())
    return f'<path fill="var(--{color})" d="{"".join(d)}"/>', width


def svg(name, w, h, label, body):
    used = [k for k in COLORS if f"var(--{k})" in body]
    light = "".join(f"--{k}:{COLORS[k][0]};" for k in used)
    dark = "".join(f"--{k}:{COLORS[k][1]};" for k in used)
    label = label.replace("&", "&amp;")
    (OUT / name).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" aria-label="{label}">\n'
        f"<style>:root{{{light}}}@media (prefers-color-scheme:dark){{:root{{{dark}}}}}</style>\n"
        f"{body}\n</svg>\n",
        encoding="utf-8",
        newline="\n",
    )


def icon(kind, x, y, color, size=20):
    """24px-grid line icons, matching the lucide set used on the site."""
    shapes = {
        "phone": '<rect x="5" y="2" width="14" height="20" rx="2"/><path d="M12 18h.01"/>',
        "monitor": '<rect x="2" y="3" width="20" height="14" rx="2"/><path d="M8 21h8M12 17v4"/>',
        "globe": '<circle cx="12" cy="12" r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20M2 12h20"/>',
        "mail": '<rect x="2" y="4" width="20" height="16" rx="2"/><path d="m22 7-10 6.5L2 7"/>',
        "coffee": '<path d="M4 8h13v8a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5zM17 9h1.5a3 3 0 0 1 0 7H17M8 2v2.5M13 2v2.5"/>',
        "heart": '<path d="M12 21C7 17 2 13.5 2 8.5A5.5 5.5 0 0 1 12 5.3 5.5 5.5 0 0 1 22 8.5C22 13.5 17 17 12 21z"/>',
    }
    return (
        f'<g transform="translate({x} {y}) scale({size / 24:.4f})" fill="none" '
        f'stroke="var(--{color})" stroke-width="2" stroke-linecap="round" '
        f'stroke-linejoin="round">{shapes[kind]}</g>'
    )


def rounded(x, y, w, h, r):
    return (
        f"M{x + r} {y}h{w - 2 * r}a{r} {r} 0 0 1 {r} {r}v{h - 2 * r}a{r} {r} 0 0 1-{r} {r}"
        f"h-{w - 2 * r}a{r} {r} 0 0 1-{r}-{r}v-{h - 2 * r}a{r} {r} 0 0 1 {r}-{r}z"
    )


def hero():
    w, h = 900, 392
    holes = [(cx, cy) for cx in (28, w - 28) for cy in (28, h - 28)]
    cut = "".join(f"M{cx - 6} {cy}a6 6 0 1 0 12 0a6 6 0 1 0-12 0z" for cx, cy in holes)
    out = [f'<path fill="var(--board)" fill-rule="evenodd" d="{rounded(0, 0, w, h, 32)}{cut}"/>']
    out += [
        f'<circle cx="{cx}" cy="{cy}" r="8" fill="none" stroke="var(--live)" stroke-width="4.5"/>'
        for cx, cy in holes
    ]

    out.append(text("Kerem", 51, 138, 100, 800, "on", -0.055)[0])
    out.append(text("Kuyucu", 51, 228, 100, 800, "on", -0.055)[0])

    # One chip, three buses, three outputs. Rows are 72px apart.
    x0, x1, mid = 556, 700, 150
    a, b = 606, 658
    buses = []
    for sign in (-1, 1):
        for off in (-9, 0, 9):
            y0, y1 = mid + sign * 24 + off, mid + sign * 72 + off
            shift = -sign * off * 0.4
            buses.append(f"M{x0} {y0}H{a - shift:g}L{b - shift:g} {y1}H{x1}")
    buses += [f"M{x0} {mid + o}H{x1}" for o in (-7, 0, 7)]
    out.append(f'<path fill="none" stroke="var(--trace)" stroke-width="2" stroke-linejoin="round" d="{"".join(buses)}"/>')
    out.append(f'<path fill="none" stroke="var(--live)" stroke-width="4" stroke-linejoin="round" d="{buses[1]}"/>')

    out.append(f'<rect x="452" y="{mid - 56}" width="104" height="112" rx="14" fill="var(--on)"/>')
    out.append(f'<circle cx="466" cy="{mid - 42}" r="4" fill="var(--board)"/>')
    out.append(text("KK", 504, mid + 12, 35, 800, "board", -0.06, "middle")[0])

    pads = [("Mobile", "phone"), ("Desktop", "monitor"), ("Web", "globe")]
    for i, (label, kind) in enumerate(pads):
        cy = mid + (i - 1) * 72
        live = i == 0
        fg = "live-on" if live else "on"
        out.append(
            f'<rect x="{x1}" y="{cy - 26}" width="144" height="52" rx="{26 if live else 14}" '
            f'fill="var(--{"live" if live else "raised"})"/>'
        )
        out.append(icon(kind, x1 + 20, cy - 10, fg))
        out.append(text(label, x1 + 50, cy + 6, 17, 600, fg)[0])

    role = "Electrical & Electronics Engineering Student · Software Developer"
    out.append(text(role, 56, 288, 22, 600, "live", -0.01)[0])
    for i, line in enumerate((
        "Bilecik Şeyh Edebali University. I ship software for mobile, Windows and the web.",
        "Started in embedded systems. Deneyap graduate, TÜBİTAK 2204-A regional 3rd place.",
    )):
        out.append(text(line, 56, 322 + i * 27, 18, 400, "muted")[0])
    svg("hero.svg", w, h, f"Kerem Kuyucu, {role}", "\n".join(out))


def stack():
    groups = [
        ("Mobile", "Flutter, Dart"),
        ("Desktop", "C++20, Win32 API"),
        ("Web", "Next.js, TypeScript, Node.js"),
        ("Backend", "PostgreSQL, Supabase, Firebase"),
        ("Embedded", "C, ESP32, Arduino"),
        ("Hosting", "Vercel, Cloudflare"),
    ]
    w, h = 900, 208
    out = [f'<rect width="{w}" height="{h}" rx="32" fill="var(--surface)"/>']
    for i, (title, items) in enumerate(groups):
        x, y = (56, 380, 632)[i % 3], 62 + (i // 3) * 82
        out.append(text(title, x, y, 18, 700, "primary")[0])
        out.append(text(items, x, y + 28, 17, 500, "text")[0])
    svg("tech-stack.svg", w, h, "Tech stack. " + ". ".join(f"{t}: {s}" for t, s in groups), "\n".join(out))


def button(name, label, aria, kind, bg, fg):
    path, tw = text(label, 46, 25, 14, 700, fg)
    w = round(46 + tw + 20)
    body = f'<rect width="{w}" height="40" rx="20" fill="var(--{bg})"/>\n{icon(kind, 19, 11, fg, 18)}\n{path}'
    svg(name, w, 40, aria, body)


hero()
stack()
button("btn-portfolio.svg", "kuyucu.dev", "Portfolio: kuyucu.dev", "globe", "live", "live-on")
button("btn-email.svg", "contact@kuyucu.dev", "Email: contact@kuyucu.dev", "mail", "board", "on")
button("btn-coffee.svg", "Buy Me a Coffee", "Buy Me a Coffee", "coffee", "tonal", "tonal-on")
button("btn-sponsors.svg", "GitHub Sponsors", "GitHub Sponsors", "heart", "tonal", "tonal-on")
