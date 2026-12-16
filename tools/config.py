"""Facts the whole site shares. Change them here, then run tools/build.py."""

DOMAIN = "e-rechnung-mobil.de"          # the name the site is served under (CNAME, canonical links, sitemap)
SITE = f"https://{DOMAIN}"
NAME = "E-Rechnung"
APP_NAME = "E-Rechnung: ZUGFeRD XRechnung"
APP_ID = "6841010857"                   # App Store
PROVIDER = "127865703"                  # pt= of the campaign links (App Store Connect → Acquisition → Campaigns)
PLAY_PACKAGE = "se.mobix.erechnung"
PLAY_RELEASED = True                    # True once the Android app is public on Google Play: badges and the
                                        # Android switch of the "App laden" button appear on every page
MAC_RELEASED = True                     # True once the Mac app is public in the Mac App Store: every page names the Mac,
                                        # the home page shows it, the help page answers the Mac questions
SUPPORT = "support@korlogg.com"
KORLOGG = "https://korlogg.com/de/?utm_source=e-rechnung-mobil.de&utm_medium=web"   # Amir's Fahrtenbuch app. The link's text says "Körlogg Fahrtenbuch", never the name alone.
TELEMETRY_APP_ID = "3F191D30-49E1-4EC6-95F5-F768E1D0D72A"   # TelemetryDeck app "e-rechnung-mobil.de" (org Avelan): anonymous page
                                        # views, no cookies. None: the script is left out. The privacy page describes it.
UPDATED = "2026-12-02"                  # "Stand" on the answer pages
UPDATED_DE = "2. Dezember 2026"

# Prices in the German App Store (base Germany; set in App Store Connect on 2026-11-30).
PRICE_MONTH = "4,99 €"
PRICE_YEAR = "39,99 €"
PRICE_ONCE = "99,99 €"
FREE_INVOICES = 1

# Impressum (§ 5 DDG). The site must not go live while STREET is None: tools/check.py fails on it.
OWNER = "Amir Alagic"
OWNER_FORM = "Einzelunternehmen (enskild firma)"
STREET = "Rudeboksvägen 21"                         # street and number
CITY = "226 55 Lund"                           # postcode and town
COUNTRY = "Schweden"
VAT_ID = None                           # USt-IdNr., if there is one

BMF_FAQ = "https://www.bundesfinanzministerium.de/Content/DE/FAQ/e-rechnung.html"
BMF_FAQ_DATE = "30. November 2026"
E_RECHNUNG_BUND = "https://www.e-rechnung-bund.de/"
XEINKAUF = "https://xeinkauf.de/"
INDEXNOW_KEY = "d734bec3d28d36a031c83e44c24d834d"   # IndexNow (Bing, and through it ChatGPT's search): the key file /<key>.txt is written by build.py
