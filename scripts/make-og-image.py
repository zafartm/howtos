#!/usr/bin/env python3
"""Generate the site-wide OG/social card for the howtos blog.

Usage: python3 scripts/make-og-image.py [output.png]
       (default output: assets/img/og-default.png)

Square 1200x1200 on purpose: Slack center-crops unfurled OG images to a
square, so a 1.91:1 card gets its left/right edges sliced (that clipped the
text). A square source survives Slack untouched, and platforms that force a
1.91:1 card crop only the top/bottom — the text stack is therefore kept
inside the middle safe band (vertically centered) and the whole composition
is horizontally centered, so every crop shape keeps the text intact.

Design mirrors Chirpy's dark mode: background #1b1b1e, accent = the dark
theme's link color #8ab4f8, typography = Lato (the site's webfont).
"""
import sys

from PIL import Image, ImageDraw, ImageFont, ImageFilter

W = H = 1200

BG_TOP = (32, 32, 38)      # subtle vertical gradient, top
BG_BOT = (22, 22, 26)      # ...bottom
BG = (27, 27, 30)          # #1b1b1e fallback / sidebar
ACCENT = (138, 180, 248)   # #8ab4f8 (Chirpy dark-mode link color)
TEXT = (242, 244, 248)     # near-white title
MUTED = (139, 139, 148)    # muted grey for the URL line

LATO = "/usr/share/fonts/truetype/lato"
f_title = ImageFont.truetype(f"{LATO}/Lato-Black.ttf", 170)
f_tag = ImageFont.truetype(f"{LATO}/Lato-Medium.ttf", 52)
f_url = ImageFont.truetype(f"{LATO}/Lato-Regular.ttf", 34)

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
    return bbox


def text_w(text, font):
    b = draw.textbbox((0, 0), text, font=font)
    return b[2] - b[0]


def text_h(text, font):
    b = draw.textbbox((0, 0), text, font=font)
    return b[3] - b[1]


# --- layout: horizontally centered group (bar + left-aligned stack) ---------
BAR_W = 16
BAR_GAP = 56           # bar right edge -> text left edge
GAP_TAG = 40           # title -> tagline
GAP_URL = 60           # tagline -> url

group_w = BAR_W + BAR_GAP + max(text_w(TITLE, f_title),
                                text_w(TAGLINE, f_tag),
                                text_w(URL, f_url))
x_bar = (W - group_w) / 2
x_text = x_bar + BAR_W + BAR_GAP

block_h = text_h(TITLE, f_title) + GAP_TAG + text_h(TAGLINE, f_tag) + GAP_URL + text_h(URL, f_url)
y = (H - block_h) / 2          # vertically centered -> inside the middle band
bar_top = y

draw_top(TITLE, x_text, y, f_title, TEXT)
y += text_h(TITLE, f_title) + GAP_TAG

draw_top(TAGLINE, x_text, y, f_tag, ACCENT)
y += text_h(TAGLINE, f_tag) + GAP_URL

draw_top(URL, x_text, y, f_url, MUTED)

# accent bar spanning title + tagline
bar_bot = bar_top + text_h(TITLE, f_title) + GAP_TAG + text_h(TAGLINE, f_tag)
draw.rounded_rectangle([x_bar, bar_top, x_bar + BAR_W, bar_bot],
                       radius=BAR_W // 2, fill=ACCENT)

out = sys.argv[1] if len(sys.argv) > 1 else "assets/img/og-default.png"
img.save(out, optimize=True)
print(f"saved {out} {img.size}")