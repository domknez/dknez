#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow>=11,<13"]
# ///
"""Regenerate assets/og.png (1200x630 social preview card).

    uv run tools/make-og.py path/to/portrait.png

uv reads the dependencies above and builds a throwaway environment for them,
so nothing is installed on the host.
"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

SRC = Path(sys.argv[1] if len(sys.argv) > 1 else "assets/portrait.jpg")
OUT = Path(__file__).resolve().parent.parent / "assets" / "og.png"

W, H = 1200, 630
BG = (142, 31, 47)                    # bordeaux
OX = (43, 8, 17); WINE = (98, 17, 31)  # oxblood badge, bordeaux and wine mark
FG = (255, 255, 255); FG2 = (251, 231, 234); FG3 = (232, 188, 196); LINE = (181, 82, 95)

FONTS = Path(__file__).resolve().parent / "fonts"
disp = ImageFont.truetype(str(FONTS / "Urbanist-800.ttf"), 72)
disp_s = ImageFont.truetype(str(FONTS / "Urbanist-600.ttf"), 32)
body = ImageFont.truetype(str(FONTS / "Urbanist-400.ttf"), 27)
mono = ImageFont.truetype(str(FONTS / "JetBrainsMono-400.ttf"), 18)

S = 2  # draw at 2x, then downsample for smooth edges
img = Image.new("RGB", (W * S, H * S), BG)
d = ImageDraw.Draw(img)


def fold(x, y, size, front, back):
    k = size / 200
    pts = lambda ps: [(x + px * k, y + py * k) for px, py in ps]
    d.polygon(pts([(24, 24), (64, 64), (64, 136), (24, 176)]), fill=back)
    d.polygon(pts([(24, 24), (176, 24), (160, 64), (64, 64)]), fill=front)
    d.polygon(pts([(24, 176), (64, 136), (160, 136), (176, 176)]), fill=front)


# portrait card on the right, with a soft shadow
PW, PH = 340, 510
PX, PY = W - PW - 72, (H - PH) // 2
shadow = Image.new("L", (W * S, H * S), 0)
ImageDraw.Draw(shadow).rounded_rectangle([PX * S, (PY + 24) * S, (PX + PW) * S, (PY + PH + 24) * S], 24 * S, fill=110)
shadow = shadow.filter(ImageFilter.GaussianBlur(28 * S))
img.paste(Image.new("RGB", img.size, OX), (0, 0), shadow)

shot = Image.open(SRC).convert("RGB")
sc = max(PW * S / shot.width, PH * S / shot.height)
shot = shot.resize((round(shot.width * sc), round(shot.height * sc)), Image.LANCZOS)
oy = int((shot.height - PH * S) * 0.2)
shot = shot.crop(((shot.width - PW * S) // 2, oy, (shot.width - PW * S) // 2 + PW * S, oy + PH * S))
mask = Image.new("L", (PW * S, PH * S), 0)
ImageDraw.Draw(mask).rounded_rectangle([0, 0, PW * S - 1, PH * S - 1], 24 * S, fill=255)
img.paste(shot, (PX * S, PY * S), mask)

# mark badge overlapping the photo's lower-left corner
B = 104
BX, BY = PX - 36, PY + PH - B - 44
d.rounded_rectangle([BX * S, BY * S, (BX + B) * S, (BY + B) * S], 24 * S, fill=OX)
fold((BX + 16) * S, (BY + 16) * S, (B - 32) * S, BG, WINE)

img = img.resize((W, H), Image.LANCZOS)
d = ImageDraw.Draw(img)
x, y = 72, 96
d.rounded_rectangle([x, y, x + 196, y + 40], 20, outline=LINE, width=1)
d.ellipse([x + 16, y + 16, x + 24, y + 24], fill=FG)
d.text((x + 36, y + 9), "ZAGREB, HR", font=mono, fill=FG2)
d.text((x, y + 70), "Domagoj Knez", font=disp, fill=FG)
d.text((x, y + 162), "Full-stack software engineer", font=disp_s, fill=FG3)
ly = y + 234
for ln in ["Thirteen years across telecom, e-commerce,",
           "payments, insurance, SaaS and industrial AI."]:
    d.text((x, ly), ln, font=body, fill=FG2); ly += 38
cx, cy = x, ly + 28
for c in ["Python", "Django", "TypeScript", "React", "AWS"]:
    tw = d.textlength(c, font=mono)
    d.rounded_rectangle([cx, cy, cx + tw + 26, cy + 34], 17, outline=LINE, width=1)
    d.text((cx + 13, cy + 7), c, font=mono, fill=FG2)
    cx += tw + 36
d.text((x, H - 66), "knez.dev  \u00b7  coretech", font=mono, fill=FG3)

img.save(OUT, optimize=True)
print("wrote", OUT)
