#!/usr/bin/env python3
"""Writes the forwarding site of an old domain: python3 tools/redirects.py <old-domain> <folder>

GitHub Pages serves one domain per repository. An old domain (tools/config.py OLD_DOMAINS) gets a small repository
of its own whose pages send every visitor, and every search engine, to the same page on the new domain:
a canonical link and an immediate refresh on each known path, and a 404 page that forwards any other path.
Push the folder to its own repository and set the old domain as that repository's custom domain.
"""
import re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C

ROOT = Path(__file__).resolve().parent.parent


def page(target):
    return (f'<!doctype html>\n<html lang="de"><head><meta charset="utf-8">\n<title>{C.NAME}</title>\n'
            f'<link rel="canonical" href="{target}">\n<meta http-equiv="refresh" content="0; url={target}">\n'
            f'<meta name="robots" content="noindex, follow">\n'
            f'<script>location.replace("{target}" + location.search + location.hash)</script>\n'
            f'</head><body><p>Diese Seite ist umgezogen: <a href="{target}">{target}</a></p></body></html>\n')


def main():
    old, out = sys.argv[1], Path(sys.argv[2])
    if old not in C.OLD_DOMAINS: raise SystemExit(f"{old} is not in OLD_DOMAINS")
    out.mkdir(parents=True, exist_ok=True)
    paths = re.findall(r"<loc>" + re.escape(C.SITE) + r"(/[^<]*)</loc>", (ROOT / "sitemap.xml").read_text())
    for path in paths:
        target = out / path.strip("/") / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(page(C.SITE + path), encoding="utf-8")
    (out / "404.html").write_text(
        f'<!doctype html>\n<html lang="de"><head><meta charset="utf-8">\n<title>{C.NAME}</title>\n<meta name="robots" content="noindex">\n'
        f'<script>location.replace("{C.SITE}" + location.pathname + location.search + location.hash)</script>\n'
        f'</head><body><p>Diese Seite ist umgezogen: <a href="{C.SITE}/">{C.SITE}/</a></p></body></html>\n', encoding="utf-8")
    (out / "CNAME").write_text(old + "\n")
    (out / ".nojekyll").write_text("")
    (out / "robots.txt").write_text("User-agent: *\nAllow: /\n")
    (out / "README.md").write_text(f"Forwards {old} to {C.SITE}. Written by erechnung-site/tools/redirects.py; do not edit by hand.\n")
    print(f"{len(paths)} forwarding pages for {old} in {out}")


if __name__ == "__main__":
    main()
