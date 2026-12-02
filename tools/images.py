#!/usr/bin/env python3
"""Pictures and the heading font, made from the app's own files in ~/repo/ERechnung.

    python3 tools/images.py

- assets/shots/N.webp, N-s.webp: the seven German App Store frames (docs/store/de-DE/iphone)
- assets/hero.webp, hero-s.webp: the phone of frame 1, cut out of its frame
- assets/icon-*.png, favicon.ico, apple-touch-icon.png: the app icon
- assets/og.png: the picture a shared link shows (1200 x 630)
- assets/fonts/noto-serif-bold.woff: Noto Serif Bold (SIL Open Font License), Latin letters only
"""
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
APP = Path.home() / "repo" / "ERechnung"
FRAMES = APP / "docs" / "store" / "de-DE" / "iphone"
ICON = APP / "ERechnung/Resources/Assets.xcassets/AppIcon.appiconset/AppIcon.png"
FONT = APP / "tools" / "fonts" / "NotoSerif-Bold.ttf"
A = ROOT / "assets"
INK, INK_DEEP, SOFT, STAMP = (34, 48, 110), (22, 31, 78), (201, 208, 240), (214, 74, 50)
NAMES = ["1_schreiben", "2_pdf", "3_uebersicht", "4_empfangen", "5_mahnung", "6_beleg", "7_daten"]


def webp(im, path, width):
    im = im.resize((width, round(im.size[1] * width / im.size[0])), Image.LANCZOS)
    im.save(path, "WEBP", quality=82, method=6)
    return im.size


def main():
    (A / "shots").mkdir(parents=True, exist_ok=True)
    (A / "fonts").mkdir(parents=True, exist_ok=True)
    for n, name in enumerate(NAMES, 1):
        im = Image.open(FRAMES / f"{name}.png").convert("RGB")
        print(n, webp(im, A / "shots" / f"{n}.webp", 660), webp(im, A / "shots" / f"{n}-s.webp", 330))
    # The phone of frame 1: its body begins under the caption and runs off the lower edge of the frame.
    f1 = Image.open(FRAMES / "1_schreiben.png").convert("RGBA")
    phone = f1.crop((100, 484, 1220, 2868))
    mask = Image.new("L", phone.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, phone.size[0], phone.size[1] + 200], 150, fill=255)
    phone.putalpha(mask)
    for name, width in (("hero.webp", 720), ("hero-s.webp", 400)):
        im = phone.resize((width, round(phone.size[1] * width / phone.size[0])), Image.LANCZOS)
        im.save(A / name, "WEBP", quality=84, method=6)
        print(name, im.size)
    icon = Image.open(ICON).convert("RGB")
    for name, size in (("icon-512.png", 512), ("icon-192.png", 192), ("icon-96.png", 96), ("apple-touch-icon.png", 180), ("favicon-32.png", 32)):
        icon.resize((size, size), Image.LANCZOS).save(A / name, optimize=True)
    icon.resize((48, 48), Image.LANCZOS).save(ROOT / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    # og.png: the icon, the name and one line, in the look of the store header
    from PIL import ImageFont
    w, h = 1200, 630
    grad = Image.new("RGB", (1, 2)); grad.putpixel((0, 0), INK); grad.putpixel((0, 1), INK_DEEP)
    og = grad.resize((w, h), Image.BILINEAR)
    ic = icon.resize((230, 230), Image.LANCZOS)
    m = Image.new("L", ic.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, 230, 230], 52, fill=255)
    og.paste(ic, (90, 200), m)
    d = ImageDraw.Draw(og)
    d.text((370, 190), "E-Rechnung", font=ImageFont.truetype(str(FONT), 104), fill="white")
    d.rounded_rectangle([376, 328, 476, 337], 4, fill=STAMP)
    med = ImageFont.truetype(str(APP / "tools/fonts/Roboto-Medium.ttf"), 40)
    reg = ImageFont.truetype(str(APP / "tools/fonts/Roboto-Regular.ttf"), 40)
    d.text((372, 362), "ZUGFeRD und XRechnung", font=med, fill=SOFT)
    d.text((372, 414), "schreiben und prüfen am iPhone", font=reg, fill=SOFT)
    og.save(A / "og.png", optimize=True)
    # the heading font, Latin letters and the signs the pages use
    from fontTools import subset
    opts = subset.Options(); opts.flavor = "woff"; opts.layout_features = ["kern", "liga"]
    font = subset.load_font(str(FONT), opts)
    sub = subset.Subsetter(opts)
    sub.populate(unicodes=list(range(0x20, 0x7F)) + [ord(c) for c in "ÄÖÜäöüß€§–—„“”‚‘’·…»«éèà×÷ ‑"])
    sub.subset(font)
    subset.save_font(font, str(A / "fonts" / "noto-serif-bold.woff"), opts)
    print("font", (A / "fonts" / "noto-serif-bold.woff").stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
