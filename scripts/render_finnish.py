"""Generate Finnish public pages from the Finnish draft catalogue and English pages.

Run directly or via render_launch.py. English copy without a Finnish catalogue
entry fails the render so new source content cannot silently ship in English.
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
CATALOGUE = json.loads((ROOT / "content/fi.json").read_text())
CONFIG = json.loads((ROOT / "content/launch.json").read_text())
PAGES = CATALOGUE["sourcePages"]
import demo_request
TRANSLATIONS = dict(zip(demo_request.COPY["en"], demo_request.COPY["fi"]))
TRANSLATIONS.update(CATALOGUE["translations"])
COPY_KEYS = ["skip", "privacy", "cookies", "cookieSettings", "consentTitle",
             "consent", "policy", "decline", "allow"]
TEXT_ATTRIBUTES = ["alt", "title", "aria-label", "placeholder"]
META_SELECTOR = ('meta[name="description"], meta[name="twitter:description"], '
                 'meta[property="og:description"], meta[name="twitter:title"], '
                 'meta[property="og:title"]')


def page_url(source: str, finnish: bool = False) -> str:
    path = ("fi/" if finnish else "") + source
    if path.endswith("index.html"):
        path = path[:-len("index.html")]
    return "/" + path


def equivalent(url: str, source: str) -> str:
    """Keep local links on Finnish pages and make relative assets root-relative."""
    parsed = urlsplit(urljoin(ORIGIN + "/" + source, url))
    if parsed.scheme in ("http", "https") and parsed.netloc == "camp-planner.dk" and parsed.path in ("", "/"):
        query = dict(parse_qsl(parsed.query, keep_blank_values=True))
        query["lang"] = "fi"
        return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, urlencode(query), parsed.fragment))
    if parsed.scheme not in ("http", "https") or parsed.netloc != "camp-planner.online":
        return url
    key = parsed.path.lstrip("/")
    if not key or key.endswith("/"):
        key += "index.html"
    if key not in PAGES and key + ".html" in PAGES:
        key += ".html"
    path = page_url(key, True) if key in PAGES else parsed.path
    return urlunsplit(("", "", path, parsed.query, parsed.fragment))


def set_alternates(soup, source):
    for language, target in [("en", page_url(source)), ("fi", page_url(source, True))]:
        found = soup.select_one(f'link[rel="alternate"][hreflang="{language}"]')
        if found is None:
            found = soup.new_tag("link", attrs={"rel": "alternate", "hreflang": language})
            soup.head.append(found)
        found["href"] = ORIGIN + target


def render(review_output: Path | None = None):
    review = {}
    missing = set()
    rendered = []

    def translate(value, source, context):
        original = str(value)
        text = original.strip()
        if not text:
            return original
        if text not in TRANSLATIONS:
            missing.add((source, context, text))
            return original
        translated = TRANSLATIONS[text]
        if not translated.strip():
            missing.add((source, context, text))
            return original
        key = "website." + hashlib.sha1(text.encode()).hexdigest()[:12]
        if key not in review:
            review[key] = {"key": key, "module": "website", "context": context,
                           "en": text, "fi": translated, "source": source}
        elif source not in review[key]["source"].split(", "):
            review[key]["source"] += ", " + source
        left = original[:len(original) - len(original.lstrip())]
        right = original[len(original.rstrip()):]
        return left + translated + right

    for source in PAGES:
        path = ROOT / source
        original = path.read_text()
        soup = BeautifulSoup(original.strip(), "html5lib")
        if soup.html.get("lang") != "en":
            raise ValueError(f"Finnish source must be English: {source}")
        # English source receives a discoverable alternate, without changing its copy.
        source_soup = BeautifulSoup(original.strip(), "html5lib")
        set_alternates(source_soup, source)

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
        soup.html["lang"] = "fi"
        for node in soup.select('a[href]'):
            if node.find_parent(class_="cp047-lang-switch"):
                continue
            node["href"] = equivalent(node["href"], source)
        for node in soup.select('[src], [poster], link[href]'):
            for attribute in ("src", "poster", "href"):
                if node.get(attribute):
                    node[attribute] = equivalent(node[attribute], source)
        # Preserve language choices; EN and Suomi stay on the corresponding page.
        for switch in soup.select('.cp047-lang-switch'):
            for link in switch.select('a[href]'):
                label = link.get_text(strip=True)
                link["class"] = ["active"] if label in ("FI", "Suomi") else []
                link.attrs.pop("aria-current", None)
                if label in ("FI", "Suomi"):
                    link.string = "Suomi"
                    link["href"] = page_url(source, True)
                    link["hreflang"] = "fi"
                    link["aria-current"] = "page"
                elif label == "EN":
                    link["href"] = page_url(source)
                    link["hreflang"] = "en"
        if not soup.select_one('.cp047-lang-switch'):
            nav = soup.new_tag("nav", attrs={"class": "cp047-lang-switch", "aria-label": "Kieli"})
            for code, label, url in [("en", "EN", page_url(source)), ("fi", "Suomi", page_url(source, True))]:
                link = soup.new_tag("a", href=url, hreflang=code)
                link.string = label
                if code == "fi":
                    link["class"] = ["active"]
                    link["aria-current"] = "page"
                nav.append(link)
                nav.append(" ")
            soup.main.insert(0, nav)

        canonical = soup.select_one('link[rel="canonical"]')
        if canonical is None:
            canonical = soup.new_tag("link", rel="canonical")
            soup.head.append(canonical)
        canonical["href"] = ORIGIN + page_url(source, True)
        for meta in soup.select('meta[property="og:url"]'):
            meta["content"] = canonical["href"]
        set_alternates(soup, source)
        for node in soup.select('script[type="application/ld+json"]'):
            data = json.loads(node.string or "{}")
            if data.get("description"):
                data["description"] = translate(data["description"], source, "structured data description")
            if data.get("url") == ORIGIN + "/":
                data["url"] = canonical["href"]
            data["inLanguage"] = "fi"
            node.string = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        copy = soup.select_one("#cp-site-copy")
        if copy is None:
            copy = soup.new_tag("script", attrs={"id": "cp-site-copy", "type": "application/json"})
            soup.head.append(copy)
        runtime = {key: CONFIG["locales"]["fi"][key] for key in COPY_KEYS}
        runtime.update(CATALOGUE["runtime"])
        runtime["policyPath"] = "/fi/legal/cookie-policy.html"
        runtime["privacyPath"] = "/fi/legal/privacy-policy.html"
        copy.string = json.dumps(runtime, ensure_ascii=False)
        rendered.append((ROOT / "fi" / source, str(soup) + "\n"))
        rendered.append((path, str(source_soup) + "\n"))

    if missing:
        detail = "\n".join(f"{source} ({context}): {text}" for source, context, text in sorted(missing))
        raise ValueError("Missing Finnish translations:\n" + detail)
    for destination, content in rendered:
        destination.parent.mkdir(parents=True, exist_ok=True)
        if not destination.exists() or destination.read_text() != content:
            destination.write_text(content)
    if review_output:
        # Shared consent/runtime messages are reviewable alongside page copy.
        for text, translated in TRANSLATIONS.items():
            key = "website." + hashlib.sha1(text.encode()).hexdigest()[:12]
            if key not in review and text in CATALOGUE.get("runtimeSource", []):
                review[key] = {"key": key, "module": "website", "context": "Shared consent and runtime",
                               "en": text, "fi": translated, "source": "script.js / content/launch.json"}
        review_output.parent.mkdir(parents=True, exist_ok=True)
        review_output.write_text(json.dumps(list(review.values()), ensure_ascii=False, indent=2) + "\n")
    print(f"Rendered {len(PAGES)} Finnish pages; {len(review)} catalogue entries.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review-output", type=Path)
    render(parser.parse_args().review_output)
