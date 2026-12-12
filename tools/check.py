#!/usr/bin/env python3
"""Reads the built site and says what is wrong: python3 tools/check.py   (add --live before the site goes public)

Always: every internal link and picture exists, one h1 per page, titles and descriptions of a length Google shows,
every store link carries a campaign code, no word the public texts must not carry.
With --live also: the Impressum has its postal address (tools/config.py STREET and CITY).
"""
import re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C

ROOT = Path(__file__).resolve().parent.parent
LEGAL = {"datenschutz", "nutzungsbedingungen", "impressum"}
# Not in the selling pages (legal texts live on the legal pages only); nothing an authority would have to grant.
BANNED = ["keine steuerberatung", "keine rechtsberatung", "ohne gewähr", "nicht verbunden mit", "kein ersatz für",
          "zertifiziert", "vom finanzamt anerkannt", "finanzamt anerkannt", "amtlich", "gobd-konform", "garantiert",
          "garantie", "rechtssicher", "geprüft vom", "testsieger", "nr. 1", "lorem"]

problems = []
# Google's verification file is not a page.
pages = sorted(p for p in ROOT.rglob("*.html") if "src" not in p.parts and "tools" not in p.parts and not p.name.startswith("google"))
for page in pages:
    name = "/" + str(page.parent.relative_to(ROOT)).replace(".", "") if page.name == "index.html" else "/" + page.name
    t = page.read_text(encoding="utf-8")
    if len(re.findall(r"<h1[ >]", t)) != 1: problems.append(f"{name}: not exactly one h1")
    title = re.search(r"<title>(.*?)</title>", t).group(1)
    desc = re.search(r'<meta name="description" content="(.*?)"', t).group(1)
    if page.name != "404.html" and page.parent.name not in LEGAL | {"hilfe"}:
        if not 30 <= len(title) <= 70: problems.append(f"{name}: title is {len(title)} characters")
        if not 110 <= len(desc) <= 165: problems.append(f"{name}: description is {len(desc)} characters")
    for link in re.findall(r'(?:href|src)="(/[^"#?]*)', t) + [u for s in re.findall(r'srcset="([^"]+)"', t) for u in re.findall(r"(/[^\s?]+)", s)]:
        target = ROOT / link.strip("/")
        if not (target.is_file() or (target / "index.html").is_file() or link == "/"):
            problems.append(f"{name}: {link} does not exist")
    for link in re.findall(r'href="(https://apps\.apple\.com[^"]*)"', t):
        if "ct=web_" not in link or f"pt={C.PROVIDER}" not in link: problems.append(f"{name}: App Store link without campaign code")
    if not C.PLAY_RELEASED and "play.google.com" in t: problems.append(f"{name}: Google Play link while PLAY_RELEASED is False")
    if "{{" in t: problems.append(f"{name}: unfilled placeholder")
    if page.parent.name not in LEGAL:
        text = re.sub(r"<[^>]+>", " ", t).lower()
        for word in BANNED:
            if word in text: problems.append(f"{name}: says “{word}”")

if "--live" in sys.argv:
    if not (C.STREET and C.CITY): problems.append("Impressum: no postal address (STREET, CITY in tools/config.py); a German site must not go public without it")
    if (ROOT / "CNAME").read_text().strip() != C.DOMAIN: problems.append("CNAME differs from DOMAIN")

print(f"{len(pages)} pages read")
for p in problems: print("FAIL", p)
print("OK" if not problems else f"{len(problems)} problems")
sys.exit(1 if problems else 0)
