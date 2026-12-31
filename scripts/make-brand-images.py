#!/usr/bin/env python3
"""Generate the site's brand images: sidebar avatar + favicon set.

Mark: a DejaVu Sans Mono Bold "$" — the bash user prompt — with a block
cursor that BLINKS in the sidebar avatar (animated GIF; browsers never
animate favicons, so those use the static frame). The cursor is the same
width as the '$' ink and taller than it, both bottom-aligned with a gap.
The field is the dark-mode theme background (#1b1b1e): it blends into the
dark sidebar (intended) and stands out on the light theme. The theme's CSS
clips the sidebar img to a circle (.rounded-circle + overflow:hidden), so
the GIF itself is a square.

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
# Fraction of the inscribed-circle radius the group's corners may reach.
# The theme clips the sidebar img to a circle; this keeps the white ink
# (cursor corners included) safely inside that clip.
M = 0.90
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"

root = sys.argv[1] if len(sys.argv) > 1 else "."


def frame(size, cursor):
    """Opaque field square with a white '$' and a white block cursor.

    The cursor is the same width as the '$' ink and taller than it; both are
    bottom-aligned with a gap between them. The cursor slot is always
    reserved (the '$' x-position is computed from the full group width), so
    the '$' never moves between GIF frames. All geometry scales with `size`.
    """
    img = Image.new("RGBA", (size, size), DARK)
    d = ImageDraw.Draw(img)
    # Circle-safe scale: the theme clips the sidebar img to a circle, so the
    # group's corners must stay inside the inscribed circle (see M).
    # Group width/height scale linearly with the font size, so
    # solve for the size that puts the corner distance at M * size/2.
    r0 = ImageFont.truetype(MONO, size).getbbox("$")
    A = 2.9 * (r0[2] - r0[0])   # group width at fs=size (2*cw + gap, gap=0.9*cw)
    B = 1.25 * (r0[3] - r0[1])  # group height at fs=size (cursor is taller)
    f = ImageFont.truetype(MONO, int(M * size * size / (A * A + B * B) ** 0.5))
    b = d.textbbox((0, 0), "$", font=f)
    tw, th = b[2] - b[0], b[3] - b[1]

    cw = tw               # cursor same width as the '$' ink
    ch = th * 1.25        # cursor taller than the '$'
    gap = 0.9 * cw         # gap is 90% of the cursor width
    total = tw + gap + cw # same layout in both frames -> fixed '$'
    x = (size - total) / 2          # left edge of the glyph ink
    bottom = size / 2 + ch / 2      # shared baseline (bottom-aligns both)
    ytop_glyph = bottom - th        # '$' ink top
    y = ytop_glyph - b[1]           # draw origin so ink top lands on ytop_glyph

    d.text((x - b[0], y), "$", font=f, fill=WHITE)
    if cursor:
        cx = x + tw + gap
        d.rectangle([cx, bottom - ch, cx + cw, bottom], fill=WHITE)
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

# Circle-safe scale + group centering (same M and proportions as frame()).
# Group bounds in font units: x0 .. x1+gap_f+cw_f, y0 .. y0+ch_f
th_f = y1 - y0
ch_f = th_f * 1.25
cw_f = x1 - x0
gap_f = 0.9 * cw_f
Wu = 2.9 * cw_f           # cw + gap + cw
Hu = ch_f
s = 2 * M * 256 / (Wu * Wu + Hu * Hu) ** 0.5
cx = (x0 + x1 + gap_f + cw_f) / 2
cy = y0 + ch_f / 2
svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
  <rect width="512" height="512" fill="#1b1b1e"/>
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