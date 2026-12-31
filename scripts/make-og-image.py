#!/usr/bin/env python3
"""Generate the site-wide OG/social card (1200x630) for the howtos blog.

Usage: python3 scripts/make-og-image.py [output.png]
       (default output: assets/img/og-default.png)

Design mirrors Chirpy's dark mode: background #1b1b1e, accent = the dark
theme's link color #8ab4f8, typography = Lato (the site's webfont).
"""
import sys

from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1200, 630

BG_TOP = (32, 32, 38)      # subtle vertical gradient, top
BG_BOT = (22, 22, 26)      # ...bottom
BG = (27, 27, 30)          # #1b1b1e fallback / sidebar
ACCENT = (138, 180, 248)   # #8ab4f8 (Chirpy dark-mode link color)
TEXT = (242, 244, 248)     # near-white title
MUTED = (139, 139, 148)    # muted grey for the URL line

LATO = "/usr/share/fonts/truetype/lato"
f_title = ImageFont.truetype(f"{LATO}/Lato-Black.ttf", 150)
f_tag = ImageFont.truetype(f"{LATO}/Lato-Medium.ttf", 46)
f_url = ImageFont.truetype(f"{LATO}/Lato-Regular.ttf", 30)

TITLE = "Howtos"
TAGLINE = "Technical notes and how-to guides"
URL = "zafartm.github.io/howtos"

img = Image.new("RGB", (W, H), BG)

# --- subtle vertical gradient background -----------------------------------
grad = Image.new("RGB", (1, H))
gp = grad.load()
for y in range(H):
    t = y / (H - 1)
    gp[0, y] = tuple(
        int(BG_TOP[i] + (BG_BOT[i] - BG_TOP[i]) * t) for i in range(3)
    )
img = Image.composite(grad.resize((W, H)), img, Image.new("L", (W, H), 255))

# --- soft accent glow, top-right ------------------------------------------
glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
gd = ImageDraw.Draw(glow)
gd.ellipse([W - 560, -330, W + 240, 330], fill=ACCENT + (26,))
glow = glow.filter(ImageFilter.GaussianBlur(90))
img = Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB")

draw = ImageDraw.Draw(img)


def draw_top(text, x, y_top, font, fill):
    """Draw text so its visual top edge sits at y_top."""
    bbox = draw.textbbox((0, 0), text, font=font)
    draw.text((x, y_top - bbox[1]), text, font=font, fill=fill)


def text_h(text, font):
    b = draw.textbbox((0, 0), text, font=font)
    return b[3] - b[1]


# --- layout: left-aligned text block, vertically centered ---------------------
X_TEXT = 176          # text left edge (right of the accent bar)
X_BAR = 112           # accent bar left edge
BAR_W = 14

GAP_TAG = 34           # title -> tagline
GAP_URL = 52           # tagline -> url

block_h = text_h(TITLE, f_title) + GAP_TAG + text_h(TAGLINE, f_tag) + GAP_URL + text_h(URL, f_url)
y = (H - block_h) // 2
bar_top = y

draw_top(TITLE, X_TEXT, y, f_title, TEXT)
y += text_h(TITLE, f_title) + GAP_TAG

draw_top(TAGLINE, X_TEXT, y, f_tag, ACCENT)
y += text_h(TAGLINE, f_tag) + GAP_URL

draw_top(URL, X_TEXT, y, f_url, MUTED)

# accent bar spanning title + tagline
bar_bot = bar_top + text_h(TITLE, f_title) + GAP_TAG + text_h(TAGLINE, f_tag)
draw.rounded_rectangle([X_BAR, bar_top, X_BAR + BAR_W, bar_bot],
                       radius=BAR_W // 2, fill=ACCENT)

out = sys.argv[1] if len(sys.argv) > 1 else "assets/img/og-default.png"
img.save(out, optimize=True)
print(f"saved {out} {img.size}")
