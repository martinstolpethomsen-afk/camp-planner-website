"""Validate complete Nordic draft catalogues and generated public-page contracts."""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = json.loads((ROOT / "content/fi.json").read_text())
errors = []
checked = 0


def provider_contract(soup):
    result = []
    for node in soup.select('[data-form-id], [data-cp-consent], [data-src]'):
        attrs = {key: value for key, value in node.attrs.items()
                 if key in ("data-form-id", "data-portal-id", "data-region", "data-cp-consent", "data-src", "type")}
        result.append(attrs)
    return result


for language, tag in [("sv", "sv-SE"), ("nb", "nb-NO")]:
    catalogue = json.loads((ROOT / "content" / f"{language}.json").read_text())
    translations = catalogue["translations"]
    if list(translations) != list(REFERENCE["translations"]):
        errors.append(f"{language}: source keys differ")
    if any(not isinstance(value, str) or not value.strip() for value in translations.values()):
        errors.append(f"{language}: empty translation")
    if catalogue.get("reviewStatus") != "draft-unreviewed":
        errors.append(f"{language}: review state must be explicit")
    if catalogue.get("languageTag") != tag or catalogue.get("locale") != language:
        errors.append(f"{language}: locale metadata differs")
    if catalogue["sourcePages"] != REFERENCE["sourcePages"]:
        errors.append(f"{language}: page list differs")
    for source in catalogue["sourcePages"]:
        checked += 1
        path = ROOT / language / source
        soup = BeautifulSoup(path.read_text(), "html5lib")
        original = BeautifulSoup((ROOT / source).read_text(), "html5lib")
        label = f"{language}/{source}"
        if soup.html.get("lang") != tag:
            errors.append(f"{label}: wrong document language")
        expected = f"https://camp-planner.online/{language}/" + (source[:-10] if source.endswith("index.html") else source)
        canonical = soup.select_one('link[rel="canonical"]')
        if canonical is None or canonical.get("href") != expected:
            errors.append(f"{label}: wrong canonical")
        if provider_contract(soup) != provider_contract(original):
            errors.append(f"{label}: external provider or consent contract changed")
        original_numbers = re.findall(r"\d+", original.get_text(" ", strip=True))
        translated_numbers = re.findall(r"\d+", soup.get_text(" ", strip=True))
        if original_numbers != translated_numbers:
            errors.append(f"{label}: numeric content changed")
        for node in soup.select('a[href]'):
            parsed = urlsplit(node["href"])
            if parsed.netloc in ("camp-planner.dk", "www.camp-planner.dk") and parsed.path in ("", "/"):
                if parse_qs(parsed.query).get("lang") != [language]:
                    errors.append(f"{label}: app link loses selected language")
        runtime = json.loads(soup.select_one("#cp-site-copy").string)
        if runtime.get("policyPath") != f"/{language}/legal/cookie-policy.html":
            errors.append(f"{label}: consent policy link loses language")
        if runtime.get("privacyPath") != f"/{language}/legal/privacy-policy.html":
            errors.append(f"{label}: privacy link loses language")
        if runtime.get("externalLoadError") != translations["The external service could not be loaded. Please try again or contact hello@camp-planner.online."]:
            errors.append(f"{label}: external service failure text is not localized")

review_path = ROOT / "docs/review/nordic-website-draft.json"
if review_path.exists():
    rows = json.loads(review_path.read_text())
    if len(rows) != len(REFERENCE["translations"]) or len({row["key"] for row in rows}) != len(rows):
        errors.append("Review export has missing or duplicate rows")
    for row in rows:
        if row.get("status") != "To review" or not row.get("sv") or not row.get("nb"):
            errors.append(f"Review row is incomplete or wrongly approved: {row.get('key')}")

print(json.dumps({"catalogue_entries_per_language": len(REFERENCE["translations"]),
                  "pages_checked": checked, "errors": errors}, ensure_ascii=False, indent=2))
raise SystemExit(bool(errors))
