"""Prepare Swedish and Norwegian Bokmål pages from the current English website.

Generated pages and catalogues are review drafts. This command does not publish
anything, modify English/Finnish pages, or configure external HubSpot services.
Run after render_launch.py so the English source is current.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

from bs4 import BeautifulSoup, Comment

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://camp-planner.online"
LANGUAGES = {"sv": ("sv-SE", "Svenska"), "nb": ("nb-NO", "Norsk bokmål")}
COPY_KEYS = ["skip", "privacy", "cookies", "cookieSettings", "consentTitle",
             "consent", "policy", "decline", "allow"]
TEXT_ATTRIBUTES = ["alt", "title", "aria-label", "placeholder"]
META_SELECTOR = ('meta[name="description"], meta[name="twitter:description"], '
                 'meta[property="og:description"], meta[name="twitter:title"], '
                 'meta[property="og:title"]')


def page_url(source: str, language: str = "en") -> str:
    path = (language + "/" if language != "en" else "") + source
    if path.endswith("index.html"):
        path = path[:-len("index.html")]
    return "/" + path


def equivalent(url: str, source: str, language: str, pages: list[str]) -> str:
    parsed = urlsplit(urljoin(ORIGIN + "/" + source, url))
    if parsed.scheme in ("http", "https") and parsed.netloc in ("camp-planner.dk", "www.camp-planner.dk") and parsed.path in ("", "/"):
        query = dict(parse_qsl(parsed.query, keep_blank_values=True))
        query["lang"] = language
        return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, urlencode(query), parsed.fragment))
    if parsed.scheme not in ("http", "https") or parsed.netloc != "camp-planner.online":
        return url
    key = parsed.path.lstrip("/")
    if not key or key.endswith("/"):
        key += "index.html"
    if key not in pages and key + ".html" in pages:
        key += ".html"
    path = page_url(key, language) if key in pages else parsed.path
    return urlunsplit(("", "", path, parsed.query, parsed.fragment))


def set_alternates(soup, source):
    for language in ("en", "fi", "sv", "nb"):
        tag = LANGUAGES.get(language, (language,))[0]
        found = soup.select_one(f'link[rel="alternate"][hreflang="{tag}"]')
        if found is None:
            found = soup.new_tag("link", attrs={"rel": "alternate", "hreflang": tag})
            soup.head.append(found)
        found["href"] = ORIGIN + page_url(source, language)


def render(languages=None, review_output: Path | None = None):
    languages = languages or list(LANGUAGES)
    config = json.loads((ROOT / "content/launch.json").read_text())
    reference = json.loads((ROOT / "content/fi.json").read_text())
    review = {}
    missing = set()
    rendered = []

    for language in languages:
        catalogue = json.loads((ROOT / "content" / f"{language}.json").read_text())
        translations = catalogue["translations"]
        if list(translations) != list(reference["translations"]):
            raise ValueError(f"{language}: source keys differ from current Finnish/English catalogue")
        if catalogue["sourcePages"] != reference["sourcePages"]:
            raise ValueError(f"{language}: source page list differs")
        if catalogue.get("locale") != language or catalogue.get("languageTag") != LANGUAGES[language][0]:
            raise ValueError(f"{language}: inconsistent locale metadata")
        pages = catalogue["sourcePages"]

        def translate(value, source, context):
            original = str(value)
            text = original.strip()
            if not text:
                return original
            translated = translations.get(text, "")
            if not translated.strip():
                missing.add((language, source, context, text))
                return original
            key = "website." + hashlib.sha1(text.encode()).hexdigest()[:12]
            row = review.setdefault(key, {"key": key, "module": "website", "context": context,
                                          "en": text, "source": source, "status": "To review"})
            row[language] = translated
            if source not in row["source"].split(", "):
                row["source"] += ", " + source
            left = original[:len(original) - len(original.lstrip())]
            right = original[len(original.rstrip()):]
            return left + translated + right

        for source in pages:
            original = (ROOT / source).read_text()
            soup = BeautifulSoup(original.strip(), "html5lib")
            if soup.html.get("lang") != "en":
                raise ValueError(f"Source must be English: {source}")
            for node in list(soup.find_all(string=True)):
                if isinstance(node, Comment) or node.parent.name in ("script", "style", "[document]"):
                    continue
                node.replace_with(translate(node, source, node.parent.name))
            for node in soup.find_all(True):
                for attribute in TEXT_ATTRIBUTES:
                    if node.get(attribute):
                        node[attribute] = translate(node[attribute], source, f"{node.name} @{attribute}")
            for node in soup.select(META_SELECTOR):
                node["content"] = translate(node.get("content", ""), source,
                                            "meta @" + (node.get("name") or node.get("property")))
            soup.html["lang"] = LANGUAGES[language][0]
            for node in soup.select('a[href]'):
                if node.find_parent(class_="cp047-lang-switch"):
                    continue
                node["href"] = equivalent(node["href"], source, language, pages)
            for node in soup.select('[src], [poster], link[href]'):
                for attribute in ("src", "poster", "href"):
                    if node.get(attribute):
                        node[attribute] = equivalent(node[attribute], source, language, pages)
            switches = soup.select('.cp047-lang-switch')
            if not switches:
                nav = soup.new_tag("nav", attrs={"class": "cp047-lang-switch"})
                soup.main.insert(0, nav)
                switches = [nav]
            for switch in switches:
                switch.clear()
                switch["aria-label"] = translations["Language"]
                for code, label in [("en", "EN"), ("da", "DA"), ("de", "DE"),
                                    ("sv", "Svenska"), ("nb", "Norsk bokmål"), ("fi", "Suomi")]:
                    target = source if code in ("en", "fi", "sv", "nb") else ("about-us.html" if source == "about-us.html" else "index.html")
                    link = soup.new_tag("a", href=page_url(target, code), hreflang=LANGUAGES.get(code, (code,))[0])
                    link.string = label
                    if code == language:
                        link["class"] = ["active"]
                        link["aria-current"] = "page"
                    switch.append(link)
                    switch.append(" ")

            canonical = soup.select_one('link[rel="canonical"]')
            if canonical is None:
                canonical = soup.new_tag("link", rel="canonical")
                soup.head.append(canonical)
            canonical["href"] = ORIGIN + page_url(source, language)
            for meta in soup.select('meta[property="og:url"]'):
                meta["content"] = canonical["href"]
            set_alternates(soup, source)
            for node in soup.select('script[type="application/ld+json"]'):
                data = json.loads(node.string or "{}")
                if data.get("description"):
                    data["description"] = translate(data["description"], source, "structured data description")
                if data.get("url") == ORIGIN + "/":
                    data["url"] = canonical["href"]
                data["inLanguage"] = LANGUAGES[language][0]
                node.string = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
            copy = soup.select_one("#cp-site-copy")
            if copy is None:
                copy = soup.new_tag("script", attrs={"id": "cp-site-copy", "type": "application/json"})
                soup.head.append(copy)
            runtime = {key: translate(config["locales"]["en"][key], "content/launch.json", "Shared runtime") for key in COPY_KEYS}
            runtime.update(catalogue["runtime"])
            runtime["policyPath"] = f"/{language}/legal/cookie-policy.html"
            runtime["privacyPath"] = f"/{language}/legal/privacy-policy.html"
            copy.string = json.dumps(runtime, ensure_ascii=False)
            rendered.append((ROOT / language / source, str(soup) + "\n"))

        # Include every draft key, including historical or otherwise unused copy,
        # so review/import never silently drops a translation.
        for text, translated in translations.items():
            key = "website." + hashlib.sha1(text.encode()).hexdigest()[:12]
            row = review.setdefault(key, {"key": key, "module": "website", "context": "Catalogue; not currently rendered",
                                          "en": text, "source": f"content/{language}.json", "status": "To review"})
            row[language] = translated

    if missing:
        detail = "\n".join(f"{language}/{source} ({context}): {text}" for language, source, context, text in sorted(missing))
        raise ValueError("Missing Nordic translations:\n" + detail)
    for destination, content in rendered:
        destination.parent.mkdir(parents=True, exist_ok=True)
        if not destination.exists() or destination.read_text() != content:
            destination.write_text(content)
    if review_output:
        review_output.parent.mkdir(parents=True, exist_ok=True)
        review_output.write_text(json.dumps(list(review.values()), ensure_ascii=False, indent=2) + "\n")
    print(f"Rendered {len(rendered)} Nordic draft pages; {len(review)} review rows; languages: {', '.join(languages)}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--language", action="append", choices=list(LANGUAGES))
    parser.add_argument("--review-output", type=Path)
    args = parser.parse_args()
    render(args.language, args.review_output)
