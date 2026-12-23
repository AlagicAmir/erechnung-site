#!/usr/bin/env python3
"""Pictures and the heading font, made from the app's own files in ~/repo/ERechnung.

    python3 tools/images.py

- assets/shots/N.webp, N-s.webp: the seven German App Store frames (docs/store/de-DE/iphone)
- assets/hero.webp, hero2.webp (+ -s): the screens of frames 3 and 2, cut out of their frames
- assets/mac.webp, mac-s.webp: the German Mac App Store frame "2_schreiben" (docs/store/mac/de-DE); `images.py mac` makes only these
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


def mac():
    im = Image.open(APP / "docs" / "store" / "mac" / "de-DE" / "2_schreiben.png").convert("RGB")
    print("mac", webp(im, A / "mac.webp", 1600), webp(im, A / "mac-s.webp", 800))


def main():
    import sys
    if sys.argv[1:] == ["mac"]:
        return mac()
    mac()
    (A / "shots").mkdir(parents=True, exist_ok=True)
    (A / "fonts").mkdir(parents=True, exist_ok=True)
    for n, name in enumerate(NAMES, 1):
        im = Image.open(FRAMES / f"{name}.png").convert("RGB")
        print(n, webp(im, A / "shots" / f"{n}.webp", 660), webp(im, A / "shots" / f"{n}-s.webp", 330))
    # The bare screens of frames 3 (overview, it ends with the tab bar) and 2 (the PDF) for the hero; the page draws the phone around them (.device in site.css).
    # In a 1320 x 2868 frame tools/store_frames.py puts the screen at x 122-1198, y 506-2844 (880 x 1.2222 wide,
    # under a 14 x 1.2222 bezel), with 40 x 1.2222 rounded corners. Cut exactly that and round it again a little
    # wider, drawn at 4x, so no bezel pixel is left at the corners.
    for frame, stem in (("3_uebersicht", "hero"), ("2_pdf", "hero2")):
        screen = Image.open(FRAMES / f"{frame}.png").convert("RGBA").crop((122, 506, 1198, 2844))
        big = Image.new("L", (screen.size[0] * 4, screen.size[1] * 4), 0)
        ImageDraw.Draw(big).rounded_rectangle([0, 0, big.size[0] - 1, big.size[1] - 1], 54 * 4, fill=255)
        screen.putalpha(big.resize(screen.size, Image.LANCZOS))
        for suffix, width in (("", 720), ("-s", 400)):
            im = screen.resize((width, round(screen.size[1] * width / screen.size[0])), Image.LANCZOS)
            im.save(A / f"{stem}{suffix}.webp", "WEBP", quality=86, method=6)
            print(f"{stem}{suffix}.webp", im.size)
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
    d.text((370, 190), "Nettum", font=ImageFont.truetype(str(FONT), 104), fill="white")
    d.rounded_rectangle([376, 328, 476, 337], 4, fill=STAMP)
    med = ImageFont.truetype(str(APP / "tools/fonts/Roboto-Medium.ttf"), 40)
    reg = ImageFont.truetype(str(APP / "tools/fonts/Roboto-Regular.ttf"), 40)
    d.text((372, 362), "E-Rechnung: ZUGFeRD und XRechnung", font=med, fill=SOFT)
    d.text((372, 414), "schreiben und prüfen, am Handy und am Mac", font=reg, fill=SOFT)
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
