# Nettum: the website

German site for the app Nettum (called E-Rechnung until version 1.5, December 2026; iPhone, iPad, Mac and Android), served at nettum.de. Static pages, served by GitHub
Pages from the repo root.

- `python3 tools/build.py` writes every page from `src/` and `tools/config.py`.
- `python3 tools/check.py` reads the result: links, titles, campaign codes, words the public texts must not carry.
  `--live` also wants the Impressum's postal address. Run it before the site goes public.
- `python3 tools/images.py` makes the pictures from the store frames in `~/repo/ERechnung/docs/store/de-DE/iphone`.

`tools/config.py` holds what all pages share: the domain, the prices, the date of the texts ("Stand"), the
Impressum address, and `PLAY_RELEASED`. Set that to `True` when the Android app is public: every page then shows
the Google Play button beside the App Store button, and "App laden" in the header goes to Google Play on an
Android phone.

`MAC_RELEASED` does the same for the Mac app: set it to `True` when the Mac version is public in the Mac App Store.
Every page then names the Mac, the home page shows it (picture from `python3 tools/images.py mac`), the help page
answers the questions marked `Q[mac]:` in `src/legal/hilfe.html`, and `llms.txt` and the structured data say macOS.

Every App Store link carries a campaign code `web_<page>_<place>`; App Store Connect → Acquisition → Campaigns
shows the downloads of each.

The dates and rules on the guide pages come from the Federal Ministry of Finance's FAQ on the e-invoice (the link
and its date are in `tools/config.py`). When that page changes, read it again and move `UPDATED`.

The privacy and terms pages carry the text of `korklar-legal/erechnung/` (the pages the app links to). Change both
together.

Every page loads TelemetryDeck's web script (`TELEMETRY_APP_ID` in `tools/config.py`): anonymous page views, no
cookies. The privacy page's section "Diese Website" describes it; change both together.

Search engines: `robots.txt` invites the assistants' crawlers by name. IndexNow (`tools/indexnow.py`, key in
`tools/config.py`, key file in the root) tells Bing which pages are new or changed: run `--since <sha>` after a push
that changed pages, once GitHub Pages has deployed them; `--all` sends every page. The build needs Python 3.12 or
later (`~/.pyenv/versions/3.13.0/bin/python3`).
Google Search Console has the site as the property `https://e-rechnung-mobil.de/` (set up 2026-12-12), verified by
`google06c1fde682a20279.html` in the root: keep that file, or Google withdraws the verification.

The site moved from e-rechnung-mobil.de to nettum.de with the app's new name (December 2026). The old domain and
nettum.app each have a small forwarding repository, written by `python3 tools/redirects.py <old-domain> <folder>`:
every known path sends visitors and search engines to the same page on nettum.de. Run it again after a new page
is added. `llms.txt` lists the app and the guides for assistants; `llms-full.txt` carries every guide as plain text.
A guide can carry its own dates in its head (`published`, `modified`, `stand`); without them `UPDATED` applies.
