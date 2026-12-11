# Finnish website maintenance

Finnish public pages are generated under `/fi/` from the substantive English
pages listed in `content/fi.json`. The same design, assets, public prices and
policy meaning are retained. The catalogue is a first-release translation draft
for Sami / MAAS Finland to proofread.

## Edit and regenerate

1. Update the English source page when changing product copy.
2. Update the corresponding English-to-Finnish entry in `content/fi.json`.
3. Keep shared labels in `content/launch.json` consistent with the catalogue.
4. Run `python scripts/render_launch.py` followed by
   `python scripts/check_site.py`.

These scripts use the existing BeautifulSoup and html5lib dependencies. Install
them with `python -m pip install beautifulsoup4 html5lib` if needed.

`render_launch.py` skips generated Finnish pages and invokes
`render_finnish.py` after updating the English sources. A missing or empty
translation makes the Finnish renderer fail instead of silently publishing
English copy. Repeated generation is idempotent.

Do not edit files under `fi/` directly. Update the catalogue or source page and
regenerate. Redirect-only aliases and the internal image diagnostic are excluded.

## Review export

Run `python scripts/render_finnish.py --review-output /path/to/review.json` to
export stable keys, source context and English/Finnish pairs for proofreading.
The export also includes shared consent and runtime messages.

## Links and external services

Internal content links remain within `/fi/`. English and Finnish alternates have
matching `hreflang` metadata, and the language selector preserves the current
page between English and Finnish. App entry links include `?lang=fi`.

The local consent notice, statistics controls, external-content placeholders and
load-error message are Finnish. Existing HubSpot forms and the meeting calendar
are externally hosted; their field labels and booking-language configuration
remain managed in HubSpot. This change does not alter those accounts, form IDs,
consent choices or submission destinations.

The December release notes and homepage teaser describe the Finnish first
release, badge design, instructor Showcase, Info Hub and registration address
editing. They remain
ordinary English source content with matching Finnish catalogue entries.
