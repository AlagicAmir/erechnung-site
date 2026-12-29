#!/usr/bin/env python3
"""Builds the site: python3 tools/build.py

Pages come from src/pages/*.html (a head of "key: value" lines, a line "---", then the body) and src/legal/*.html.
The start page is written here. Output goes to the repo root, which is what GitHub Pages serves.
Facts shared by all pages are in tools/config.py; tools/check.py reads the result.
"""
import hashlib, html, json, re, shutil, sys, urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"


def ver(asset):
    """A short hash of an asset, added to its link so a changed file is fetched again and not taken from a cache."""
    return hashlib.sha256((ROOT / "assets" / asset).read_bytes()).hexdigest()[:10]
BUILT = []          # (path, title, description, in sitemap)


def esc(s): return html.escape(s, quote=True)


# ---------- store links

def store_url(position):
    """App Store link with its campaign code: App Store Connect → Acquisition → Campaigns shows web_<position>."""
    return f"https://apps.apple.com/de/app/id{C.APP_ID}?pt={C.PROVIDER}&ct=web_{position}&mt=8"


def play_url(position):
    ref = f"utm_source%3D{C.DOMAIN}%26utm_medium%3Dweb%26utm_campaign%3Dweb_{position}"
    return f"https://play.google.com/store/apps/details?id={C.PLAY_PACKAGE}&hl=de&referrer={ref}"


APPLE = ('<svg width="28" height="28" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M17.05 12.54c-.03-2.7 2.2-4 2.3-4.06-1.25-1.83-3.2-2.08-3.9-2.11-1.66-.17-3.24.98-4.08.98-.84 0-2.14-.96-3.52-.93-1.81.03-3.48 1.05-4.41 2.67-1.88 3.26-.48 8.09 1.35 10.74.9 1.3 1.96 2.75 3.36 2.7 1.35-.05 1.86-.87 3.49-.87 1.63 0 2.09.87 3.52.84 1.45-.03 2.37-1.32 3.26-2.62 1.03-1.5 1.45-2.96 1.48-3.03-.03-.02-2.84-1.09-2.87-4.33zM14.36 4.6c.74-.9 1.24-2.15 1.1-3.4-1.07.04-2.36.71-3.13 1.61-.69.8-1.29 2.07-1.13 3.3 1.19.09 2.41-.61 3.16-1.51z"/></svg>')
PLAY = ('<svg width="26" height="26" viewBox="0 0 24 24" aria-hidden="true"><path fill="#34a853" d="M3.6 1.8 13.5 12 3.6 22.2c-.4-.3-.6-.7-.6-1.3V3.100c0-.6.2-1 .6-1.300z"/><path fill="#fbbc04" d="m17 8.500 3.600 2.100c1 .6 1 2.200 0 2.800L17 15.500 13.500 12z"/><path fill="#ea4335" d="M13.500 12 17 15.500 5.300 22.300c-.6.300-1.200.300-1.700-.100z"/><path fill="#4285f4" d="M3.600 1.800c.5-.4 1.100-.4 1.700-.1L17 8.500 13.500 12z"/></svg>')


def stores(position, small=False, play=True):
    """The store buttons of one place on a page: App Store, and Google Play once the Android app is public."""
    cls = "store-btn small" if small else "store-btn"
    out = [f'<a class="{cls}" href="{esc(store_url(position))}" data-position="{position}">{APPLE}'
           f'<span class="sb-text"><span class="sb-small">Laden im</span><span class="sb-big">App Store</span></span></a>']
    if C.PLAY_RELEASED and play:
        out.append(f'<a class="{cls}" href="{esc(play_url(position))}" data-position="{position}_play">{PLAY}'
                   f'<span class="sb-text"><span class="sb-small">Jetzt bei</span><span class="sb-big">Google Play</span></span></a>')
    return f'<div class="stores">{"".join(out)}</div>'


def header_button():
    """"App laden" in the header: the App Store, and on an Android phone Google Play (assets/site.js swaps the link)."""
    play = f' data-play="{esc(play_url("header"))}"' if C.PLAY_RELEASED else ""
    return f'<a class="get-app" href="{esc(store_url("header"))}" data-position="header"{play}>App laden</a>'


def note():
    platforms = APPLE_DEVICES + (" und Android" if C.PLAY_RELEASED else "")
    if not C.MAC_RELEASED: platforms = "iPhone, iPad und Android" if C.PLAY_RELEASED else "iPhone und iPad"
    return f'<p class="hero-note">Für {platforms}. E-Rechnungen prüfen Sie ohne Grenze, die erste Rechnung schreiben Sie kostenlos.</p>'


def words(n): return {1: "eine", 2: "zwei", 3: "drei", 4: "vier", 5: "fünf"}.get(n, str(n))


# How the pages name the devices, before and after the Android and the Mac release.
APPLE_DEVICES = "iPhone, iPad, Mac" if C.MAC_RELEASED else "iPhone und iPad"   # "iPhone, iPad, Mac" is followed by "und …" or stands in a list
APPLE_ALL = "iPhone, iPad und Mac" if C.MAC_RELEASED else "iPhone und iPad"
if C.MAC_RELEASED:
    DEVICES = "iPhone, iPad, Mac und Android-Handy" if C.PLAY_RELEASED else "iPhone, iPad und Mac"
    PHONES = "iPhone, Mac und Android" if C.PLAY_RELEASED else "iPhone und Mac"
else:
    DEVICES = "iPhone, iPad und Android-Handy" if C.PLAY_RELEASED else "iPhone und iPad"
    PHONES = "iPhone und Android" if C.PLAY_RELEASED else "iPhone"
HERO_WHERE = ("Am Handy und am Mac." if C.MAC_RELEASED else "Direkt am Handy.") if C.PLAY_RELEASED else ("Am iPhone und am Mac." if C.MAC_RELEASED else "Direkt am iPhone.")


def mac_section():
    """The home page's part about the Mac app, once it is public."""
    if not C.MAC_RELEASED:
        return ""
    points = "".join(f"<li>{CHECK}{t}</li>" for t in [
        "Die fertige Seite steht neben dem Formular, während Sie schreiben",
        "Eine empfangene E-Rechnung ziehen Sie als Datei ins Fenster",
        "Einen ganzen Ordner mit E-Rechnungen prüfen Sie in einem Durchgang",
        "Kunden und Rechnungen übernehmen Sie aus Excel oder CSV",
        "Mit iCloud-Sync sind Ihre Rechnungen am Mac, iPhone und iPad dieselben"])
    return f"""<section class="section"><div class="wrap">
<p class="eyebrow">Neu: am Mac</p>
<h2>Am Schreibtisch schreiben, unterwegs weiterarbeiten</h2>
<p class="section-intro">Nettum gibt es als eigene App für den Mac, im Mac App Store. Ein Kauf im App Store gilt für iPhone, iPad und Mac.</p>
<div class="mac-grid">
<img class="mac-shot" src="/assets/mac-s.webp?v={ver('mac-s.webp')}" srcset="/assets/mac-s.webp?v={ver('mac-s.webp')} 800w, /assets/mac.webp?v={ver('mac.webp')} 1600w" sizes="(min-width: 900px) 620px, 92vw" width="800" height="500" loading="lazy" alt="E-Rechnung am Mac: links das Formular der Rechnung, rechts die fertige Seite">
<ul class="ticks">{points}</ul>
</div>
{stores("mac", play=False)}
</div></section>
"""


def android_note():
    """Under the feature cards: the cards describe the iPhone app; say plainly what Android has today."""
    if not C.PLAY_RELEASED:
        return ""
    return ('<p class="platform-note"><strong>Auf Android:</strong> Rechnungen und Angebote schreiben, '
            'empfangene E-Rechnungen öffnen und prüfen, GiroCode, Zahlungserinnerung und Mahnung, '
            'Stornorechnung und DATEV-Export. ' + ('Einige Funktionen gibt es auf Android bisher nicht, ' if C.MAC_RELEASED else 'Einige Funktionen gibt es bisher nur am iPhone und iPad, ') +
            
            'darunter Belegfotos, Serienrechnungen, Skonto, iCloud-Sync und die verschlüsselte Sicherung.</p>')


def cta(position, title="Schreiben Sie Ihre erste E-Rechnung heute", text=None):
    text = text or "Kunde, Positionen, fertig: Die App prüft die Pflichtangaben und erstellt ZUGFeRD oder XRechnung nach EN 16931."
    return (f'<aside class="cta"><h2>{title}</h2><p>{text}</p>{stores(position)}{note()}</aside>')


def korlogg_box():
    """{{korlogg}} in a guide: Amir's other app, for readers who also drive for work."""
    return (f'<aside class="sister"><img src="/assets/korlogg-192.png" width="64" height="64" loading="lazy" alt="">'
            f'<div><h3>Auch beruflich mit dem Auto unterwegs?</h3>'
            f'<p>Unsere App Körlogg Fahrtenbuch zeichnet Ihre Fahrten automatisch auf, mit Datum, Adressen, Kilometern und Zweck. Am Jahresende liegen Rechnungen und Fahrtenbuch bereit.</p>'
            f'<a class="more" href="{esc(C.KORLOGG)}">Zum Körlogg Fahrtenbuch →</a></div></aside>')


def korlogg_section():
    """The home page's part about Körlogg, for the self-employed who drive for work. Facts as on korlogg.com/de."""
    points = "".join(f"<li>{CHECK}<span>{t}</span></li>" for t in [
        "Fahrten werden automatisch erfasst, Sie müssen nichts starten oder stoppen",
        "Dienstlich oder privat: ein Wisch pro Fahrt",
        "Datum, Adressen, Kilometerstände, Zweck und Geschäftspartner, wie es das Finanzamt verlangt",
        "Fahrtenbuch als PDF oder Excel für Ihre Steuerberatung"])
    return f"""<section class="section"><div class="wrap narrow">
<p class="eyebrow">Vom selben Entwickler</p>
<h2>Mit dem Auto zum Kunden? Das Fahrtenbuch führt sich selbst</h2>
<p class="section-intro">Wer Rechnungen schreibt, fährt oft auch zum Kunden. Mit dem eigenen Auto zählt jeder dienstliche Kilometer 0,30 €, und beim Firmenwagen kann ein Fahrtenbuch günstiger sein als die 1-%-Regelung.</p>
<div class="sister"><img src="/assets/korlogg-192.png" width="64" height="64" loading="lazy" alt="">
<div><h3>Körlogg Fahrtenbuch</h3>
<ul class="ticks">{points}</ul>
<p>Für iPhone, iPad und Android. Ohne Konto, wie Nettum.</p>
<a class="more" href="{esc(C.KORLOGG)}">Zum Körlogg Fahrtenbuch →</a></div></div>
</div></section>
"""


# ---------- pages

def read_page(path):
    head, body = path.read_text(encoding="utf-8").split("\n---\n", 1)
    meta, faq, key, skip = {}, [], None, False
    for line in head.splitlines():
        # "Q[mac]: " is a question that is shown once the Mac app is public (its "A: " line follows it).
        if line.startswith("Q[mac]: "):
            skip = not C.MAC_RELEASED
            if not skip: faq.append([line[8:].strip(), ""])
        elif line.startswith("Q: "): skip = False; faq.append([line[3:].strip(), ""])
        elif line.startswith("A: "):
            if not skip: faq[-1][1] = line[3:].strip()
        elif ": " in line:
            key, value = line.split(": ", 1)
            meta[key.strip()] = value.strip()
    meta["faq"] = faq
    meta["body"] = body
    return meta


PAGES = [read_page(p) for p in sorted((SRC / "pages").glob("*.html"))]
PAGES.sort(key=lambda p: int(p.get("order", 99)))
BY_SLUG = {p["slug"]: p for p in PAGES}
NAV = [p for p in PAGES if p.get("nav")]

SOURCES = {
    "bmf": f'Bundesministerium der Finanzen: <a href="{C.BMF_FAQ}" rel="noopener">Fragen und Antworten zur Einführung der obligatorischen E-Rechnung</a>, Stand {C.BMF_FAQ_DATE}',
    "ustg": '§ 14 und § 27 Abs. 38 Umsatzsteuergesetz, § 33 und § 34a Umsatzsteuer-Durchführungsverordnung: <a href="https://www.gesetze-im-internet.de/ustg_1980/__14.html" rel="noopener">gesetze-im-internet.de</a>',
    "bund": f'E-Rechnung an die Bundesverwaltung: <a href="{C.E_RECHNUNG_BUND}" rel="noopener">e-rechnung-bund.de</a>',
    "kosit": f'Standard XRechnung der Koordinierungsstelle für IT-Standards (KoSIT): <a href="{C.XEINKAUF}" rel="noopener">xeinkauf.de</a>',
    "bgb": '§ 286 und § 288 Bürgerliches Gesetzbuch (Verzug, Verzugszinsen, Pauschale), § 195 und § 199 (Verjährung): <a href="https://www.gesetze-im-internet.de/bgb/__288.html" rel="noopener">gesetze-im-internet.de</a>',
    "estg": '§ 6 Abs. 1 Nr. 4 Einkommensteuergesetz (private Nutzung eines betrieblichen Fahrzeugs, Fahrtenbuch): <a href="https://www.gesetze-im-internet.de/estg/__6.html" rel="noopener">gesetze-im-internet.de</a>',
    "epc": 'European Payments Council: <a href="https://www.europeanpaymentscouncil.eu/document-library/guidance-documents/quick-response-code-guidelines-enable-data-capture-initiation" rel="noopener">Quick Response Code: Guidelines to Enable Data Capture for the Initiation of a SEPA Credit Transfer</a>',
    "ferd26": 'Forum elektronische Rechnung Deutschland: <a href="https://www.ferd-net.de/aktuelles-veranstaltungen/aktuelles/news/zugferd-26-neues-release-bringt-die-e-rechnung-weiter-voran" rel="noopener">ZUGFeRD 2.6: Neues Release</a>, Meldung vom 8. Dezember 2026',
    "ferd": 'ZUGFeRD des Forums elektronische Rechnung Deutschland: <a href="https://www.ferd-net.de/" rel="noopener">ferd-net.de</a>',
}


def feedback(page):
    """The box under a guide and on the help page: what is missing, by e-mail. The subject names the page."""
    subject = urllib.parse.quote(f"Nettum: Rückmeldung zu „{page}“")
    return (f'<aside class="feedback"><strong>Fehlt Ihnen etwas?</strong>'
            f'<p>Eine Frage, die diese Seite offen lässt, oder eine Funktion, die Sie sich in der App wünschen: Schreiben Sie uns zwei Zeilen. Wir lesen jede Nachricht.</p>'
            f'<p><a class="feedback-link" href="mailto:{C.SUPPORT}?subject={subject}">Rückmeldung per E-Mail senden</a></p></aside>')


def fill(text, slug):
    """{{name}} in a page body: store buttons, the call to action, a screenshot, values from config."""
    def one(m):
        name, _, arg = m.group(1).partition(":")
        if name == "cta": return cta(f"{slug}_{arg or 'mid'}")
        if name == "stores": return stores(f"{slug}_{arg or 'top'}")
        if name == "shot":
            n, _, alt = arg.partition("|")
            return (f'<img class="shot-inline" src="/assets/shots/{n}-s.webp" srcset="/assets/shots/{n}-s.webp 330w, /assets/shots/{n}.webp 660w" '
                    f'sizes="250px" width="330" height="717" loading="lazy" alt="{esc(alt)}">')
        if name == "link":
            p = BY_SLUG[arg]
            return f'<a href="/{arg}/">{p["short"]}</a>'
        if name == "korlogg": return korlogg_box()
        if name == "free": return words(C.FREE_INVOICES)
        if name == "devices": return DEVICES
        value = getattr(C, name.upper(), None)
        if value is None: raise SystemExit(f"{slug}: unknown placeholder {{{{{m.group(1)}}}}}")
        return str(value)
    return re.sub(r"\{\{([^}]+)\}\}", one, text)


def plain(text):
    """A page body as plain text for llms-full.txt: headings and list items keep their marks, boxes of buttons go."""
    text = re.sub(r"<aside.*?</aside>|<img[^>]*>|<svg.*?</svg>", "", text, flags=re.S)
    text = re.sub(r"<h2[^>]*>(.*?)</h2>", r"\n### \1\n", text, flags=re.S)
    text = re.sub(r"<li[^>]*>", "\n- ", text)
    text = re.sub(r"</(td|th)>\s*<(td|th)[^>]*>", " | ", text)
    text = re.sub(r'<a href="(https?://[^"]+)"[^>]*>(.*?)</a>', r"\2 (\1)", text, flags=re.S)
    text = re.sub(r"</(p|tr|ul|ol|div|table)>", "\n", text)
    text = html.unescape(re.sub(r"<[^>]+>", "", text))
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+", " ", text)).strip()


def faq_block(faq):
    items = "".join(f"<details><summary>{q}</summary><p>{a}</p></details>" for q, a in faq)
    return f'<div class="faq">{items}</div>'


def faq_jsonld(faq):
    text = lambda s: html.unescape(re.sub(r"<[^>]+>", "", s))
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": text(q), "acceptedAnswer": {"@type": "Answer", "text": text(a)}} for q, a in faq]}


def app_jsonld():
    systems = ("iOS, iPadOS, macOS" if C.MAC_RELEASED else "iOS, iPadOS") + (", Android" if C.PLAY_RELEASED else "")
    return {"@context": "https://schema.org", "@type": "SoftwareApplication", "name": C.NAME,
            "alternateName": [C.APP_NAME, C.OLD_APP_NAME],
            "operatingSystem": systems, "applicationCategory": "BusinessApplication", "inLanguage": "de",
            "description": f"E-Rechnungen als ZUGFeRD oder XRechnung nach EN 16931 schreiben und empfangene E-Rechnungen prüfen, direkt am {DEVICES}. Ohne Konto.",
            "url": C.SITE + "/", "image": C.SITE + "/assets/icon-512.png",
            "installUrl": f"https://apps.apple.com/de/app/id{C.APP_ID}",
            "sameAs": [f"https://apps.apple.com/de/app/id{C.APP_ID}", *([f"https://play.google.com/store/apps/details?id={C.PLAY_PACKAGE}"] if C.PLAY_RELEASED else []), *C.PROFILES],
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
            "author": {"@type": "Person", "name": C.OWNER}}


def site_jsonld():
    """Who publishes the site: on the home page, so search engines and assistants tie the name Nettum to the app and its channels."""
    return [{"@context": "https://schema.org", "@type": "WebSite", "name": C.NAME, "alternateName": C.APP_NAME, "url": C.SITE + "/", "inLanguage": "de"},
            {"@context": "https://schema.org", "@type": "Organization", "name": C.NAME, "url": C.SITE + "/", "logo": C.SITE + "/assets/icon-512.png",
             "founder": {"@type": "Person", "name": C.OWNER}, "email": C.SUPPORT, "sameAs": C.PROFILES}]


def layout(path, title, desc, main, jsonld=(), current=None, noindex=False):
    url = C.SITE + path
    nav = "".join(f'<a href="/{p["slug"]}/"{" aria-current=\"page\"" if p["slug"] == current else ""}>{p["nav"]}</a>' for p in NAV)
    guides = "".join(f'<li><a href="/{p["slug"]}/">{p["short"]}</a></li>' for p in PAGES)
    ld = "".join(f'<script type="application/ld+json">{json.dumps(j, ensure_ascii=False)}</script>\n' for j in jsonld)
    robots = '<meta name="robots" content="noindex">\n' if noindex else ""
    stats = f'<script async src="https://cdn.telemetrydeck.com/websdk/telemetrydeck.min.js" data-app-id="{C.TELEMETRY_APP_ID}"></script>\n' if C.TELEMETRY_APP_ID else ""
    return f"""<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
{robots}<link rel="canonical" href="{url}">
<meta name="apple-itunes-app" content="app-id={C.APP_ID}">
<meta property="og:type" content="website">
<meta property="og:locale" content="de_DE">
<meta property="og:site_name" content="{C.NAME}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{C.SITE}/assets/og.png">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#22306e">
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="icon" type="image/png" sizes="32x32" href="/assets/favicon-32.png">
<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">
<link rel="manifest" href="/site.webmanifest">
<link rel="preload" href="/assets/fonts/noto-serif-bold.woff" as="font" type="font/woff" crossorigin>
<link rel="stylesheet" href="/assets/site.css?v={ver("site.css")}">
{ld}{stats}</head>
<body>
<a class="skip" href="#inhalt">Zum Inhalt</a>
<header class="site-header"><div class="wrap bar">
<a class="brand" href="/"><img src="/assets/icon-96.png" width="34" height="34" alt=""><span>{C.NAME}</span></a>
<nav class="nav" aria-label="Seiten">{nav}</nav>
{header_button()}
</div></header>
<main id="inhalt">
{main}
</main>
<footer class="site-footer"><div class="wrap">
<div class="foot-grid">
<div><div class="foot-brand"><img src="/assets/icon-96.png" width="34" height="34" alt="">{C.NAME}</div>
<p class="muted">E-Rechnungen schreiben und prüfen, direkt am {DEVICES}. ZUGFeRD und XRechnung nach EN 16931.</p>
{stores("footer", small=True)}</div>
<div><h3>Ratgeber</h3><ul>{guides}</ul></div>
<div><h3>{C.NAME}</h3><ul>
<li><a href="/hilfe/">Hilfe und Kontakt</a></li>
<li><a href="/datenschutz/">Datenschutz</a></li>
<li><a href="/nutzungsbedingungen/">Nutzungsbedingungen</a></li>
<li><a href="/impressum/">Impressum</a></li>
</ul></div>
</div>
<p class="copy">© 2026 {C.OWNER}. Gemacht in Schweden.</p>
</div></footer>
<script src="/assets/site.js?v={ver("site.js")}" defer></script>
</body>
</html>
"""


def glue(text):
    """Non-breaking spaces where a line must not break: "§ 14", "19 %", "39,99 €", "Abs. 1", "1. Januar"."""
    text = re.sub(r"§ (?=\d)", "§\u00a0", text)
    text = re.sub(r"(?<=\d) (?=[%€])", "\u00a0", text)
    text = text.replace("EN 16931", "EN\u00a016931")
    text = re.sub(r"(Abs\.|Nr\.) (?=\d)", "\\1\u00a0", text)
    return re.sub(r"(?<=\b\d\.) (?=(?:Januar|Juni|Dezember|November) )", "\u00a0", text)


def write(path, text, title="", desc="", sitemap=True, modified=None):
    out = ROOT / path.strip("/") / "index.html" if path != "/404.html" else ROOT / "404.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(glue(text), encoding="utf-8")
    BUILT.append((path, title, desc, sitemap, modified or C.UPDATED))


CHECK = '<svg width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 10.500l4 4 8-9"/></svg>'


def icon(paths):
    return f'<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{paths}</svg>'


# One line icon per feature card, in the order of build_home's features.
ICONS = [
    icon('<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="M9 13h6M9 17h4"/>'),
    icon('<circle cx="12" cy="12" r="9"/><path d="M15.5 8.6a4 4 0 1 0 0 6.8"/><path d="M7.5 11h6M7.5 13.5h6"/>'),
    icon('<path d="M3 13h5l1.5 3h5L16 13h5"/><path d="M5.5 6h13L21 13v5a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-5z"/>'),
    icon('<path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.5"/>'),
    icon('<path d="M4 20V11M10 20V5M16 20v-6M2 20h20"/>'),
    icon('<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>'),
]


def dates_block():
    return f"""<ul class="dates">
<li><span class="date-d">Seit 1. Januar 2025</span><span class="date-t">Jedes Unternehmen in Deutschland muss E-Rechnungen empfangen können.</span></li>
<li class="now"><span class="stamp">Zum Jahreswechsel</span><span class="date-d">Ab 1. Januar 2027</span><span class="date-t">Unternehmen mit mehr als 800.000 € Vorjahresumsatz stellen ihre Rechnungen an andere Unternehmen als E-Rechnung aus.</span></li>
<li><span class="date-d">Ab 1. Januar 2028</span><span class="date-t">Alle Unternehmen stellen ihre Rechnungen an andere Unternehmen als E-Rechnung aus.</span></li>
</ul>"""


HOME_FAQ = [
    ("Welche Formate schreibt die App?",
     "ZUGFeRD 2.6 (ein PDF mit den Rechnungsdaten als XML darin) und XRechnung 3.0, als CII oder UBL, nach der europäischen Norm EN 16931. Das Format wählen Sie in jeder Rechnung; für Rechnungen an Behörden tragen Sie die Leitweg-ID des Empfängers ein."),
    ("Brauche ich ein Konto?",
     f"Nein. Es gibt kein Konto und keine Anmeldung. Rechnungen, Kunden und Belege bleiben auf Ihrem Gerät; am {APPLE_ALL} liegen sie mit iCloud-Sync zusätzlich in Ihrer eigenen iCloud."),
    ("Was kostet die App?",
     f"Empfangene E-Rechnungen öffnen und prüfen Sie ohne Grenze, und die erste Rechnung schreiben Sie kostenlos. Nettum Pro für Rechnungen ohne Limit kostet {C.PRICE_MONTH} im Monat, {C.PRICE_YEAR} im Jahr oder einmalig {C.PRICE_ONCE}."),
    ("Wie öffne ich eine E-Rechnung, die ich bekommen habe?",
     "Tippen Sie in Mail oder Dateien auf die PDF- oder XML-Datei und wählen Sie Nettum. Die App zeigt die Rechnung lesbar an, prüft sie und übernimmt sie mit einem Tipp als Ausgabe."),
    ("Kann ich Rechnungen aus Excel übernehmen?",
     "Ja. Wählen Sie in der App eine Excel-Tabelle (.xlsx) oder CSV-Datei: Jede Rechnung darin wird ein Entwurf, den Sie prüfen und festschreiben. Kunden und Artikel übernehmen Sie genauso. <a href=\"/e-rechnung-erstellen/\">So geht es →</a>"),
    ("Wie bekommt meine Steuerberatung die Rechnungen?",
     "Unter Mehr › Steuerberater &amp; DATEV teilen Sie für ein Jahr das Steuerberater-Paket mit allen festgeschriebenen Rechnungen als PDF und XML und den DATEV-Buchungsstapel für SKR03 oder SKR04."),
    ("Bin ich als Kleinunternehmer von der E-Rechnung betroffen?",
     "Empfangen müssen Sie E-Rechnungen seit dem 1. Januar 2025 können. Ausstellen müssen Kleinunternehmer sie nicht; mit der App schreiben Sie Ihre Rechnungen mit dem Hinweis nach § 19 UStG und öffnen die E-Rechnungen Ihrer Lieferanten."),
]


def build_home():
    features = [
        ("Rechnung schreiben", ["Kunde, Positionen, fertig: Summen und Umsatzsteuer rechnet die App",
                                "Die App zeigt beim Schreiben, welche Pflichtangabe nach § 14 UStG noch fehlt",
                                "19 %, 7 %, Kleinunternehmer nach § 19 UStG, Reverse-Charge nach § 13b UStG",
                                "Angebote, Quittungen, Serienrechnungen, Rabatt und Skonto",
                                "Rechnungen, Kunden und Artikel aus Excel oder CSV übernehmen"]),
        ("Bezahlt werden", ["GiroCode auf der Rechnung: Ihr Kunde scannt ihn in der Banking-App",
                            "Offene und überfällige Rechnungen auf einen Blick",
                            "Zahlungserinnerung und Mahnung als fertiges PDF, mit Verzugszinsen und der 40-€-Pauschale"]),
        ("Empfangen und prüfen", ["ZUGFeRD, XRechnung, CII und UBL öffnen, direkt aus Mail oder Dateien",
                                  "Die App zeigt die Rechnung lesbar an und prüft sie nach EN 16931, XRechnung 3.0 und § 14 UStG",
                                  "Mit einem Tipp als Ausgabe übernommen"]),
        ("Belege", ["Beleg fotografieren: Betrag, Datum, Steuersatz und Lieferant liest die App auf dem Gerät",
                    "Einnahmen und Ausgaben an einem Ort"]),
        ("Für Ihre Buchhaltung", ["Fertige Rechnungen werden festgeschrieben, Korrekturen laufen über die Stornorechnung",
                                  "Monate und Quartale abschließen, jede Änderung im Protokoll mit Prüfsumme",
                                  "DATEV-Buchungsstapel (SKR03 oder SKR04) und ein Paket für Ihre Steuerberatung"]),
        ("Ihre Daten gehören Ihnen", ["Kein Konto, keine Anmeldung",
                                      "Rechnungen, Kunden und Belege bleiben auf Ihrem Gerät",
                                      "App-Sperre mit Face ID oder Fingerabdruck",
                                      *(["Am iPhone, iPad und Mac: iCloud-Sync in Ihrer eigenen iCloud", "Am iPhone und iPad: verschlüsselte Sicherung"] if C.MAC_RELEASED
                                        else ["Am iPhone und iPad: iCloud-Sync in Ihrer eigenen iCloud und verschlüsselte Sicherung"])]),
    ]
    cards = "".join(f'<li class="card feature"><span class="icon">{ICONS[i]}</span><h3>{t}</h3><ul>{"".join(f"<li>{x}</li>" for x in items)}</ul></li>'
                    for i, (t, items) in enumerate(features))
    alts = ["E-Rechnung schreiben am iPhone: Kunde und Positionen, die Prüfung zeigt „Alle Pflichtangaben erfüllt“",
            "Die fertige Rechnung als ZUGFeRD-PDF nach EN 16931", "Übersicht: offene, überfällige und bezahlte Rechnungen",
            "Eine empfangene E-Rechnung, geöffnet und geprüft", "Zahlungserinnerung und Mahnung mit einem Tipp",
            "Beleg fotografieren, die App liest Betrag und Datum", "Kein Konto: Ihre Daten bleiben bei Ihnen"]
    gallery = "".join(f'<img src="/assets/shots/{n}-s.webp" srcset="/assets/shots/{n}-s.webp 330w, /assets/shots/{n}.webp 660w" sizes="250px" '
                      f'width="330" height="717" loading="lazy" alt="{esc(a)}">' for n, a in enumerate(alts, 1))
    guides = "".join(f'<li class="card link-card"><a href="/{p["slug"]}/"><h3>{p["short"]}</h3><p>{p["teaser"]}</p><span class="go">{p.get("go", "Lesen")} →</span></a></li>' for p in PAGES)
    trust = "".join(f"<li>{CHECK}<span>{t}</span></li>" for t in
                    ["ZUGFeRD 2.6 und XRechnung 3.0", "Prüfung nach EN 16931 und § 14 UStG", "Kein Konto, keine Anmeldung", "Ihre Daten bleiben auf Ihrem Gerät"])
    main = f"""<section class="hero">
<div class="wrap hero-grid">
<div class="hero-copy">
<p class="pill"><span class="pulse"></span>E-Rechnungspflicht: ab 1. Januar 2027</p>
<h1>E-Rechnungen schreiben und prüfen. <span class="hl">{HERO_WHERE}</span></h1>
<p class="lede">Die App Nettum schreibt ZUGFeRD und XRechnung nach EN 16931: ein PDF, das Ihr Kunde lesen kann, mit den Rechnungsdaten als XML darin. Gemacht für die E-Rechnungspflicht in Deutschland.</p>
{stores("hero")}
{note()}
<ul class="trust">{trust}</ul>
</div>
<div class="hero-visual">
<div class="device back" aria-hidden="true"><img src="/assets/hero2-s.webp?v={ver('hero2-s.webp')}" srcset="/assets/hero2-s.webp?v={ver('hero2-s.webp')} 400w, /assets/hero2.webp?v={ver('hero2.webp')} 720w" sizes="(min-width: 900px) 290px, 52vw" width="400" height="869" alt="" loading="lazy"></div>
<div class="device front"><img src="/assets/hero-s.webp?v={ver('hero-s.webp')}" srcset="/assets/hero-s.webp?v={ver('hero-s.webp')} 400w, /assets/hero.webp?v={ver('hero.webp')} 720w" sizes="(min-width: 900px) 320px, 62vw" width="400" height="869" alt="Die App Nettum: die Übersicht mit offenen und überfälligen Rechnungen, Neue Rechnung und E-Rechnung prüfen" fetchpriority="high"></div>
<div class="chip chip-a" aria-hidden="true">{CHECK}Alle Pflichtangaben erfüllt</div>
<div class="chip chip-b" aria-hidden="true"><b>XML</b>ZUGFeRD · XRechnung</div>
</div>
</div>
</section>

<section class="section"><div class="wrap">
<p class="eyebrow">Die Termine</p>
<h2>Die E-Rechnungspflicht: drei Termine</h2>
<p class="section-intro">Eine E-Rechnung ist eine Rechnung in einem strukturierten Format nach EN 16931, zum Beispiel ZUGFeRD oder XRechnung. Ein PDF per E-Mail ist keine E-Rechnung.</p>
{dates_block()}
<p><a class="more" href="/e-rechnungspflicht/">Wer muss ab wann E-Rechnungen ausstellen? →</a></p>
</div></section>

<section class="section alt"><div class="wrap">
<p class="eyebrow">Funktionen</p>
<h2>Alles für Ihre Rechnungen, in einer App</h2>
<p class="section-intro">Für Selbständige, Freiberufler, Handwerker und Kleinunternehmer, die ihre Rechnungen selbst schreiben.</p>
<ul class="cards features">{cards}</ul>
{android_note()}
</div></section>

{mac_section()}
<section class="section showcase"><div class="wrap center">
<p class="eyebrow">Einblick</p>
<h2>So sieht es aus</h2>
<div class="gallery">{gallery}</div>
{stores("gallery")}
</div></section>

<section class="section alt"><div class="wrap">
<p class="eyebrow">Preise</p>
<h2>Kostenlos beginnen, Pro, wenn Sie mehr schreiben</h2>
<ul class="plans">
<li class="plan"><h3>Kostenlos</h3><p class="plan-sub">Zum Ausprobieren und für alle, die vor allem E-Rechnungen empfangen.</p><ul class="ticks">
<li>{CHECK}Empfangene E-Rechnungen öffnen und prüfen, ohne Grenze</li>
<li>{CHECK}Die erste Rechnung schreiben</li>
<li>{CHECK}Kein Konto, keine Anmeldung</li></ul></li>
<li class="plan pro"><span class="badge">Pro</span><h3>Nettum Pro</h3><p class="plan-sub">Für alle, die ihre Rechnungen regelmäßig selbst schreiben.</p>
<div class="prices">
<div class="price"><b>{C.PRICE_YEAR}</b><span>im Jahr, im App Store 7 Tage kostenlos testen</span></div>
<div class="price"><b>{C.PRICE_MONTH}</b><span>im Monat</span></div>
<div class="price"><b>{C.PRICE_ONCE}</b><span>einmalig, für immer</span></div>
</div>
<ul class="ticks"><li>{CHECK}Rechnungen, Angebote und Mahnungen ohne Limit</li>
<li>{CHECK}{"Gleiche Preise im App Store und bei Google Play; ein Kauf gilt im Store, in dem Sie ihn tätigen" if C.PLAY_RELEASED else f"Ein Kauf für {APPLE_ALL}"}</li>
{f"<li>{CHECK}Ein Kauf im App Store gilt für iPhone, iPad und Mac</li>" if C.MAC_RELEASED and C.PLAY_RELEASED else ""}</ul></li>
</ul>
</div></section>

<section class="section"><div class="wrap">
<p class="eyebrow">Ratgeber</p>
<h2>Ratgeber zur E-Rechnung</h2>
<p class="section-intro">Kurze Antworten auf die Fragen, die sich vor der ersten E-Rechnung stellen.</p>
<ul class="cards">{guides}</ul>
</div></section>

<section class="section alt"><div class="wrap narrow">
<p class="eyebrow">FAQ</p>
<h2>Häufige Fragen</h2>
{faq_block(HOME_FAQ)}
</div></section>

{korlogg_section()}
<section class="end"><div class="wrap">
<h2>Schreiben Sie Ihre erste E-Rechnung heute</h2>
<p>Laden Sie die App, richten Sie Ihr Unternehmen einmal ein, und die erste Rechnung ist in wenigen Minuten beim Kunden.</p>
{stores("end")}
{note()}
</div></section>"""
    title = "Nettum: E-Rechnung App für ZUGFeRD und XRechnung"
    desc = f"Nettum: E-Rechnungen als ZUGFeRD oder XRechnung nach EN 16931 schreiben, empfangene E-Rechnungen öffnen und prüfen. Am {PHONES}. Ohne Konto."
    write("/", layout("/", title, desc, main, jsonld=[app_jsonld(), *site_jsonld(), faq_jsonld(HOME_FAQ)]), title, desc, modified=C.SITE_CHANGED)


def build_pages():
    for p in PAGES:
        slug = p["slug"]
        body = fill(p["body"], slug)
        faq = [(q, fill(a, slug)) for q, a in p["faq"]]
        tool = p.get("kind") == "tool"   # a page that is a tool (the viewer): its own script, and it tells search engines so
        related = "".join(f'<li><a href="/{q["slug"]}/">{q["short"]}</a></li>' for q in PAGES if q is not p)
        sources = "".join(f"<li>{SOURCES[k.strip()]}</li>" for k in p.get("sources", "").split(",") if k.strip())
        main = f"""<article class="article"><div class="wrap narrow">
<p class="crumbs"><a href="/">{C.NAME}</a> › {"Werkzeug" if tool else "Ratgeber"}</p>
<h1>{p["h1"]}</h1>
<span class="rule"></span>
<p class="updated">Stand: {p.get("stand", C.UPDATED_DE)}</p>
{body}
{f'<h2>Häufige Fragen</h2>{faq_block(faq)}' if faq else ''}
{cta(slug + "_end", "E-Rechnung: die App für Ihre Rechnungen", "ZUGFeRD und XRechnung schreiben, empfangene E-Rechnungen prüfen, GiroCode, Mahnung und DATEV-Export. Ohne Konto, ohne Anmeldung.")}
{f'<div class="sources"><strong>Quellen</strong><ul>{sources}</ul></div>' if sources else ''}
{feedback(html.unescape(p["short"]))}
<h2>Weiterlesen</h2>
<ul class="related">{related}</ul>
</div></article>"""
        if p.get("script"): main += f'\n<script src="/assets/{p["script"]}?v={ver(p["script"])}" defer></script>'
        ld = [{"@context": "https://schema.org", "@type": "Article", "headline": html.unescape(p["h1"]), "inLanguage": "de",
               "datePublished": p.get("published", C.UPDATED), "dateModified": p.get("modified", C.UPDATED),
               "author": {"@type": "Person", "name": C.OWNER}, "publisher": {"@type": "Organization", "name": C.NAME},
               "mainEntityOfPage": f"{C.SITE}/{slug}/", "image": C.SITE + "/assets/og.png"},
              {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                  {"@type": "ListItem", "position": 1, "name": C.NAME, "item": C.SITE + "/"},
                  {"@type": "ListItem", "position": 2, "name": html.unescape(p["short"]), "item": f"{C.SITE}/{slug}/"}]}]
        if tool:
            ld[0] = {"@context": "https://schema.org", "@type": "WebApplication", "name": html.unescape(p["short"]), "url": f"{C.SITE}/{slug}/",
                     "description": html.unescape(p["desc"]), "inLanguage": "de", "applicationCategory": "BusinessApplication",
                     "operatingSystem": "Windows, macOS, Linux, iOS, Android", "browserRequirements": "Requires JavaScript",
                     "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
                     "publisher": {"@type": "Organization", "name": C.NAME}, "image": C.SITE + "/assets/og.png"}
        if faq: ld.append(faq_jsonld(faq))
        write(f"/{slug}/", layout(f"/{slug}/", p["title"], p["desc"], main, jsonld=ld, current=slug), p["title"], p["desc"], modified=p.get("modified"))


def build_legal():
    for path in sorted((SRC / "legal").glob("*.html")):
        p = read_page(path)
        slug = p["slug"]
        if slug == "impressum":
            address = "<br>".join(x for x in [C.OWNER, C.OWNER_FORM, C.STREET, C.CITY, C.COUNTRY] if x)
            vat = f"<p>Umsatzsteuer-Identifikationsnummer: {C.VAT_ID}</p>" if C.VAT_ID else ""
            p["body"] = p["body"].replace("{{address}}", address).replace("{{vat}}", vat)
        body = fill(p["body"], slug)
        main = f"""<article class="article legal"><div class="wrap narrow">
<p class="crumbs"><a href="/">{C.NAME}</a></p>
<h1>{p["h1"]}</h1>
<span class="rule"></span>
{body}
{faq_block(p["faq"]) if p["faq"] else ''}
{feedback("Hilfe") if slug == "hilfe" else ''}
</div></article>"""
        ld = [faq_jsonld(p["faq"])] if p["faq"] else []
        write(f"/{slug}/", layout(f"/{slug}/", p["title"], p["desc"], main, jsonld=ld), p["title"], p["desc"])


def build_rest():
    main = """<article class="article"><div class="wrap narrow center">
<h1>Diese Seite gibt es nicht</h1><span class="rule"></span>
<p>Zur <a href="/">Startseite</a> oder zum Ratgeber <a href="/e-rechnungspflicht/">E-Rechnungspflicht: ab wann, für wen?</a></p>
</div></article>"""
    write("/404.html", layout("/404.html", "Seite nicht gefunden – Nettum", "Diese Seite gibt es nicht.", main, noindex=True), sitemap=False)
    (ROOT / "CNAME").write_text(C.DOMAIN + "\n")
    (ROOT / ".nojekyll").write_text("")
    # The assistants' crawlers are named one by one: some only come where they are invited by name.
    hidden = "Allow: /\nDisallow: /src/\nDisallow: /tools/\n"
    bots = "".join(f"User-agent: {b}\n" for b in (
        "GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot", "Claude-User", "Google-Extended",
        "PerplexityBot", "Perplexity-User", "Applebot-Extended", "xAI-Bot"))
    (ROOT / "robots.txt").write_text(f"User-agent: *\n{hidden}\n{bots}{hidden}\nSitemap: {C.SITE}/sitemap.xml\n")
    # IndexNow's key file: proves that tools/indexnow.py speaks for this site.
    (ROOT / f"{C.INDEXNOW_KEY}.txt").write_text(C.INDEXNOW_KEY)
    urls = "".join(f"<url><loc>{C.SITE}{path}</loc><lastmod>{mod}</lastmod></url>\n" for path, _, _, sm, mod in BUILT if sm)
    (ROOT / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n')
    (ROOT / "site.webmanifest").write_text(json.dumps({
        "name": C.APP_NAME, "short_name": C.NAME, "lang": "de", "start_url": "/", "display": "browser",
        "background_color": "#f1f2f6", "theme_color": "#22306e",
        "icons": [{"src": "/assets/icon-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "/assets/icon-512.png", "sizes": "512x512", "type": "image/png"}]}, ensure_ascii=False, indent=1))
    # llms.txt: what the site and the app are, for the assistants that read it
    platforms = f"{APPLE_ALL} (App Store)" + (" und Android (Google Play)" if C.PLAY_RELEASED else "")
    lines = [f"# {C.NAME}", "",
             f"> Nettum (bis Dezember 2026 im App Store und bei Google Play „E-Rechnung: ZUGFeRD XRechnung“) ist eine App für {platforms}, mit der Selbständige, Freiberufler, Handwerker und Kleinunternehmer in Deutschland "
             "E-Rechnungen als ZUGFeRD 2.6 oder XRechnung 3.0 nach EN 16931 schreiben und empfangene E-Rechnungen öffnen und prüfen. "
             "Ohne Konto; die Daten bleiben auf dem Gerät.", "",
             "## Die App", "",
             f"- App Store: https://apps.apple.com/de/app/id{C.APP_ID}",
             *([f"- Google Play: https://play.google.com/store/apps/details?id={C.PLAY_PACKAGE}"] if C.PLAY_RELEASED else []),
             f"- Kostenlos: empfangene E-Rechnungen ohne Grenze prüfen, die erste Rechnung schreiben",
             f"- Nettum Pro: {C.PRICE_MONTH} im Monat, {C.PRICE_YEAR} im Jahr (7 Tage kostenlos testen) oder {C.PRICE_ONCE} einmalig",
             "- Formate: ZUGFeRD 2.6 / Factur-X 1.10 (PDF/A-3 mit XML), XRechnung 3.0 als CII oder UBL; liest auch ZUGFeRD ab 2.0",
             "- Sicherung: verschlüsselte Sicherungsdatei mit eigenem Passwort; am iPhone, iPad und Android-Handy auf Wunsch automatisch in einen gewählten Ordner; die Rechnungen eines Monats als PDF und XML in einen Ordner speichern",
             "- GiroCode, Mahnung mit Verzugszinsen, Angebot, Quittung, Leitweg-ID, DATEV-Buchungsstapel (SKR03, SKR04), Belegfoto",
             *(["- Am Mac (macOS 14 oder neuer): die fertige Seite neben dem Formular, E-Rechnungen als Datei ins Fenster ziehen, "
                "einen Ordner mit E-Rechnungen in einem Durchgang prüfen, Kunden und Rechnungen aus Excel oder CSV übernehmen, "
                "iCloud-Sync mit iPhone und iPad; ein Kauf im App Store gilt für iPhone, iPad und Mac"] if C.MAC_RELEASED else []),
             f"- Website: {C.SITE}/ (bis Dezember 2026: https://e-rechnung-mobil.de/)",
             *[f"- Kanal: {u}" for u in C.PROFILES],
             f"- Anbieter: {C.OWNER}, Einzelunternehmen in Schweden; vom selben Entwickler: Körlogg Fahrtenbuch (https://korlogg.com/de/)",
             f"- Kontakt: {C.SUPPORT}", "",
             "## Ratgeber", ""]
    lines += [f"- [{html.unescape(p['short'])}]({C.SITE}/{p['slug']}/): {html.unescape(p['desc'])}" for p in PAGES]
    lines += ["", "## Mehr", "", f"- [Alle Ratgeber als ein Text]({C.SITE}/llms-full.txt)", f"- [Hilfe und Kontakt]({C.SITE}/hilfe/)", "", f"Stand: {C.SITE_CHANGED_DE}", ""]
    (ROOT / "llms.txt").write_text("\n".join(lines), encoding="utf-8")
    # llms-full.txt: every guide as plain text in one file, for assistants that read a whole site at once
    full = lines[:lines.index("## Ratgeber")]
    for p in PAGES:
        full += [f"## {html.unescape(p['h1'])}", "", f"Quelle: {C.SITE}/{p['slug']}/ · Stand: {p.get('stand', C.UPDATED_DE)}", "", plain(fill(p["body"], p["slug"])), ""]
        for q, a in p["faq"]:
            full += [f"### {plain(q)}", "", plain(fill(a, p["slug"])), ""]
    (ROOT / "llms-full.txt").write_text(glue("\n".join(full)), encoding="utf-8")


def main():
    for old in list(ROOT.iterdir()):
        if old.is_dir() and (old / "index.html").exists() and old.name not in ("src", "tools", "assets"):
            shutil.rmtree(old)
    build_home(); build_pages(); build_legal(); build_rest()
    print(f"{len(BUILT)} pages for {C.SITE}; Google Play {'on' if C.PLAY_RELEASED else 'off'}")


if __name__ == "__main__":
    main()
