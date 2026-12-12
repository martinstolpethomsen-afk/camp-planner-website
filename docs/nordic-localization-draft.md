# Swedish and Norwegian Bokmål website preparation

Status: **draft translations, not language-approved and not published by this task**.

Base website commit: `795fb4cde7952a190f10e1481e83d7cd1f561140`.
The source is the current 841-entry English/Finnish catalogue and its 24 English
source pages. It includes the latest About us and launch-copy changes.

## Prepared scope

- `content/sv.json`: 841 Swedish translations; language tag `sv-SE`.
- `content/nb.json`: 841 Norwegian Bokmål translations; language tag `nb-NO`.
- All 24 pages per language, including legal, consent/runtime, error, booking,
  product, sports, About us and release-note pages.
- English source keys, product names, public prices, numbers, links and provider
  form/consent contracts are preserved. No Danish word-substitution scheme is used.
- Generated pages keep internal content links in their own language and pass
  `lang=sv` or `lang=nb` to the app. Existing `/no/` pages remain unchanged.
- The old `/nb/` landing redirect becomes the complete Bokmål landing page in
  this candidate. No existing URL is deleted. Existing Swedish pages gain the
  complete current English page structure, including the latest About us content.
- `docs/review/nordic-website-draft.json` contains 841 stable-key rows with English,
  Swedish, Bokmål, source context and **To review** status.

## Build and verification

Install the existing `scripts/requirements.txt` dependencies, then run:

```bash
python scripts/render_launch.py
python scripts/render_nordic.py --review-output docs/review/nordic-website-draft.json
python scripts/check_nordic.py
python scripts/check_site.py
```

The shared renderer skips generated Finnish/Swedish/Bokmål pages and regenerates
them after the English sources. The Nordic renderer fails on missing source
keys, blank translations or new untranslated page copy. Repeated generation is
idempotent. Local generation is not a deployment.

## Before publication

Review Swedish and Bokmål wording with fluent readers, including the legal
translations. The source legal text is translated without changing its claims.
Existing English and Finnish content is retained; prepared Swedish/Bokmål pages
carry the historical Finnish December release notes without claiming the new
languages have been released.

The existing global navigation and sitemap are not switched to advertise the
new Bokmål pages by this preparation. Publication should coordinate the public
language navigation and reciprocal alternates/sitemap with the app release.
The generated Nordic pages already link to their corresponding language pages.

HubSpot field labels and the meeting calendar are externally managed and remain
unverified in Swedish/Bokmål. Local surrounding consent and load-error text is
translated. No HubSpot account settings, forms, submissions, prices or production
deployments are changed here.
