#!/usr/bin/env python3
"""Generate the site's brand images: sidebar avatar + favicon set.

Mark: a DejaVu Sans Mono Bold "$" — the bash user prompt — with a block
cursor that BLINKS in the sidebar avatar (animated GIF; browsers never
animate favicons, so those use the static frame). The accent-blue
(#8ab4f8) field is opaque and identical in both the light and dark themes;
the theme's CSS clips the sidebar img to a circle (.rounded-circle +
overflow:hidden), so the GIF itself is a square.

Usage: python3 scripts/make-brand-images.py [repo-root]

Outputs (same paths the theme's favicons.html include / sidebar reference):
  assets/img/avatar.gif            (animated: $ + cursor, $ alone)
  assets/img/favicons/favicon.svg
  assets/img/favicons/favicon.ico          (16/32/48)
  assets/img/favicons/favicon-96x96.png
  assets/img/favicons/apple-touch-icon.png (180, opaque)
  assets/img/favicons/web-app-manifest-192x192.png
  assets/img/favicons/web-app-manifest-512x512.png
  assets/img/favicons/site.webmanifest
  favicon.ico                              (repo root, 16/32/48)
"""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ACCENT = (138, 180, 248, 255)   # #8ab4f8, Chirpy dark-mode link color
DARK = (27, 27, 30, 255)        # #1b1b1e, Chirpy dark-mode background
WHITE = (255, 255, 255, 255)    # prompt ink, like a real shell
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"

root = sys.argv[1] if len(sys.argv) > 1 else "."


def frame(size, cursor):
    """Opaque field square with a white '$' centered; optional block cursor.

    The cursor slot is always reserved (the '$' x-position is computed from
    the full group width), so the '$' never moves between GIF frames.
    All geometry scales with `size` so every rendered file is proportional.
    """
    img = Image.new("RGBA", (size, size), ACCENT)
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(MONO, int(size * 0.72))
    b = d.textbbox((0, 0), "$", font=f)
    tw, th = b[2] - b[0], b[3] - b[1]

    ch = th * 0.6           # terminal block cursor, taller than half the ink
    cw = ch * 0.72
    gap = size * 0.035
    total = tw + gap + cw   # same layout in both frames -> fixed '$'
    x = (size - total) / 2  # left edge of the glyph ink
    y = size / 2 - (b[1] + b[3]) / 2  # vertical centering of the ink

    d.text((x - b[0], y), "$", font=f, fill=WHITE)
    if cursor:
        cx = x + tw + gap
        ytop = y + th - ch  # cursor sits on the glyph's baseline
        d.rectangle([cx, ytop, cx + cw, ytop + ch], fill=WHITE)
    return img


def save(path, img, **kw):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path, optimize=True, **kw)
    print("wrote", path, img.size)


# --- sidebar avatar: the blinking cursor lives here --------------------------
gif = frame(224, cursor=True)
gif.save(os.path.join(root, "assets/img/avatar.gif"), save_all=True,
         append_images=[frame(224, cursor=False)], duration=530, loop=0)
print("wrote", os.path.join(root, "assets/img/avatar.gif"), "(224x224, 2 frames)")

# --- static favicon frames ------------------------------------------------
fav = os.path.join(root, "assets/img/favicons")
static = frame(512, cursor=True)
save(os.path.join(fav, "favicon-96x96.png"), static.resize((96, 96), Image.LANCZOS))
save(os.path.join(fav, "apple-touch-icon.png"), static.resize((180, 180), Image.LANCZOS))
save(os.path.join(fav, "web-app-manifest-192x192.png"), static.resize((192, 192), Image.LANCZOS))
save(os.path.join(fav, "web-app-manifest-512x512.png"), static)

ico = static.resize((96, 96), Image.LANCZOS)
ico.save(os.path.join(fav, "favicon.ico"), sizes=[(16, 16), (32, 32), (48, 48)])
print("wrote", os.path.join(fav, "favicon.ico"), [(16, 16), (32, 32), (48, 48)])
ico.save(os.path.join(root, "favicon.ico"), sizes=[(16, 16), (32, 32), (48, 48)])
print("wrote", os.path.join(root, "favicon.ico"), [(16, 16), (32, 32), (48, 48)])

# --- SVG favicon: exact '$' outline extracted from the font ------------------
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

font = TTFont(MONO)
glyphset = font.getGlyphSet()
upem = font["head"].unitsPerEm

pen = SVGPathPen(glyphset)
bpen = BoundsPen(glyphset)
glyphset["dollar"].draw(pen)
glyphset["dollar"].draw(bpen)
d_path = pen.getCommands()
x0, y0, x1, y1 = bpen.bounds  # font units, y-up

# map the glyph ink box onto the 512 viewBox, centered, ~62% of the canvas
target = 512 * 0.62
s = target / (y1 - y0)
cx, cy = (x0 + x1) / 2, (y0 + y1) / 2

# block cursor, same proportions as the PNG frames (ch = 0.5*ink height,
# cw = 0.72*ch, gap = 0.035*512px), expressed in font units
th_f = y1 - y0
ch_f = th_f * 0.5
cw_f = ch_f * 0.72
gap_f = (512 * 0.035) / s
svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
  <rect width="512" height="512" fill="#8ab4f8"/>
  <g transform="translate(256,256) scale({s:.4f},{-s:.4f}) translate({-cx:.2f},{-cy:.2f})">
    <path d="{d_path}" fill="#ffffff"/>
    <rect x="{x1 + gap_f:.2f}" y="{y0:.2f}" width="{cw_f:.2f}" height="{ch_f:.2f}" fill="#ffffff"/>
  </g>
</svg>
"""
with open(os.path.join(fav, "favicon.svg"), "w") as f:
    f.write(svg)
print("wrote", os.path.join(fav, "favicon.svg"))

manifest = {
    "name": "Howtos",
    "short_name": "Howtos",
    "description": "Technical notes and how-to guides",
    "icons": [
        {"src": "/howtos/assets/img/favicons/web-app-manifest-192x192.png",
         "sizes": "192x192", "type": "image/png"},
        {"src": "/howtos/assets/img/favicons/web-app-manifest-512x512.png",
         "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
    ],
    "start_url": "/howtos/",
    "theme_color": "#8ab4f8",
    "background_color": "#1b1b1e",
    "display": "standalone",
}
with open(os.path.join(fav, "site.webmanifest"), "w") as f:
    json.dump(manifest, f, indent=2)
    f.write("\n")
print("wrote", os.path.join(fav, "site.webmanifest"))