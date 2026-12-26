#!/usr/bin/env python3
"""NEXUS V5 Foundation 02 — RSS collector with freshness and source preservation.

Compatible with the existing news.json frontend schema. Adds originalTitle and
originalDescription so translation never destroys the publisher's wording.
Optional media URLs are kept only when explicitly supplied by a feed.
"""

import html
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.request import Request, urlopen
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit, urlparse

try:
    import argostranslate.translate as argos_translate
except ImportError:
    argos_translate = None

from opus_translator import load_opus

CACHE_FILE = "translations_cache.json"
OUTPUT_FILE = "news.json"
MAX_ARTICLES_PER_FEED = 6
MAX_ITEMS_SCANNED_PER_FEED = 30
MAX_ARTICLE_AGE_DAYS = 14
MAX_FUTURE_DATE_HOURS = 24
MAX_TOTAL_ARTICLES = 300
MAX_DESCRIPTION_LENGTH = 450
MAX_CACHE_SIZE = 5000
REQUEST_TIMEOUT = 12
CACHE_TRADUCTIONS = {}
ENGINE_KEY = "__moteur__"
TRACKING_KEYS = {"fbclid", "gclid", "mc_cid", "mc_eid", "ref", "source"}

SOURCES_ANGLAISES = {
    "BBC News", "The Guardian", "Al Jazeera", "Deutsche Welle",
    "The New York Times", "NPR", "Sky News", "TechCrunch", "The Verge",
    "WIRED", "Ars Technica", "Engadget", "MIT Technology Review", "Nature",
    "ScienceDaily", "New Scientist", "Science", "Scientific American", "CNBC",
    "Financial Times", "Wall Street Journal", "The Economist", "Mongabay",
    "Carbon Brief", "Grist", "NASA", "Defense News", "Breaking Defense",
    "The War Zone", "Naval News", "Air & Space Forces Magazine", "RUSI", "ESA",
    "Space.com", "SpaceNews", "Universe Today", "Astronomy Now"
}

FEEDS = [
    # France
    ("France", "France 24", "https://www.france24.com/fr/france/rss"),
    ("France", "RFI", "https://www.rfi.fr/fr/rss"),
    ("France", "franceinfo", "https://www.francetvinfo.fr/titres.rss"),
    ("France", "Le Monde", "https://www.lemonde.fr/rss/une.xml"),
    ("France", "Libération", "https://www.liberation.fr/arc/outboundfeeds/rss-all/?outputType=xml"),
    ("France", "Le Figaro", "https://www.lefigaro.fr/rss/figaro_actualites.xml"),
    # Monde
    ("Monde", "BBC News", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    ("Monde", "The Guardian", "https://www.theguardian.com/world/rss"),
    ("Monde", "Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml"),
    ("Monde", "Deutsche Welle", "https://rss.dw.com/xml/rss-en-all"),
    ("Monde", "The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/World.xml"),
    ("Monde", "NPR", "https://feeds.npr.org/1001/rss.xml"),
    ("Monde", "Sky News", "https://feeds.skynews.com/feeds/rss/world.xml"),
    # Technologie
    ("Technologie", "BBC News", "https://feeds.bbci.co.uk/news/technology/rss.xml"),
    ("Technologie", "The Guardian", "https://www.theguardian.com/technology/rss"),
    ("Technologie", "TechCrunch", "https://techcrunch.com/feed/"),
    ("Technologie", "The Verge", "https://www.theverge.com/rss/index.xml"),
    ("Technologie", "WIRED", "https://www.wired.com/feed/rss"),
    ("Technologie", "Ars Technica", "https://feeds.arstechnica.com/arstechnica/index"),
    ("Technologie", "Engadget", "https://www.engadget.com/rss.xml"),
    ("Technologie", "MIT Technology Review", "https://www.technologyreview.com/feed/"),
    # Sciences
    ("Sciences", "BBC News", "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml"),
    ("Sciences", "The Guardian", "https://www.theguardian.com/science/rss"),
    ("Sciences", "Nature", "https://www.nature.com/nature.rss"),
    ("Sciences", "ScienceDaily", "https://www.sciencedaily.com/rss/all.xml"),
    ("Sciences", "New Scientist", "https://www.newscientist.com/section/news/feed/"),
    ("Sciences", "Science", "https://www.science.org/rss/news_current.xml"),
    ("Sciences", "Scientific American", "https://www.scientificamerican.com/platform/syndication/rss/"),
    # Economie
    ("Économie", "BBC News", "https://feeds.bbci.co.uk/news/business/rss.xml"),
    ("Économie", "The Guardian", "https://www.theguardian.com/business/rss"),
    ("Économie", "CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html"),
    ("Économie", "Financial Times", "https://www.ft.com/rss/home"),
    ("Économie", "Wall Street Journal", "https://feeds.a.dj.com/rss/RSSMarketsMain.xml"),
    ("Économie", "NPR", "https://feeds.npr.org/1006/rss.xml"),
    ("Économie", "The Economist", "https://www.economist.com/finance-and-economics/rss.xml"),
    # Environnement
    ("Environnement", "The Guardian", "https://www.theguardian.com/environment/rss"),
    ("Environnement", "BBC News", "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml"),
    ("Environnement", "Mongabay", "https://news.mongabay.com/feed/"),
    ("Environnement", "Carbon Brief", "https://www.carbonbrief.org/feed/"),
    ("Environnement", "Grist", "https://grist.org/feed/"),
    ("Environnement", "ScienceDaily", "https://www.sciencedaily.com/rss/top/environment.xml"),
    ("Environnement", "NASA", "https://www.nasa.gov/feed/"),
    # Défense (sources éditoriales d'actualité)
    ("Défense", "Defense News", "https://www.defensenews.com/arc/outboundfeeds/rss/?outputType=xml"),
    ("Défense", "Breaking Defense", "https://breakingdefense.com/feed/"),
    ("Défense", "The War Zone", "https://www.twz.com/feed"),
    ("Défense", "Naval News", "https://www.navalnews.com/feed/"),
    ("Défense", "Air & Space Forces Magazine", "https://www.airandspaceforces.com/feed/"),
    ("Défense", "RUSI", "https://www.rusi.org/rss.xml"),
    # Exploration et espace
    ("Exploration", "NASA", "https://www.nasa.gov/feed/"),
    ("Exploration", "ESA", "https://www.esa.int/rssfeed/TopNews"),
    ("Exploration", "Space.com", "https://www.space.com/feeds/all"),
    ("Exploration", "SpaceNews", "https://spacenews.com/feed/"),
    ("Exploration", "Universe Today", "https://www.universetoday.com/feed/"),
    ("Exploration", "Astronomy Now", "https://astronomynow.com/feed/"),
    ("Exploration", "New Scientist", "https://www.newscientist.com/section/space/feed/")
]


def clean_text(value):
    if not value:
        return ""
    value = html.unescape(str(value))
    value = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def parse_date(value):
    if not value:
        return None
    raw = str(value).strip()
    try:
        parsed = parsedate_to_datetime(raw)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except (TypeError, ValueError, OverflowError):
        pass
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except (TypeError, ValueError, OverflowError):
        return None


def date_sort_value(value):
    parsed = parse_date(value)
    return parsed.timestamp() if parsed else 0


def is_recent_article(article, now=None):
    """Reject undated, stale and implausibly future-dated entries."""
    now = now or datetime.now(timezone.utc)
    parsed = parse_date(article.get("date"))
    if parsed is None:
        return False, "date absente ou illisible"
    if parsed < now - timedelta(days=MAX_ARTICLE_AGE_DAYS):
        return False, "article trop ancien"
    if parsed > now + timedelta(hours=MAX_FUTURE_DATE_HOURS):
        return False, "date située anormalement dans le futur"
    return True, ""


def canonical_link(value):
    raw = html.unescape(str(value or "").strip())
    try:
        parts = urlsplit(raw)
        if parts.scheme.lower() not in ("http", "https") or not parts.netloc:
            return raw
        host = parts.netloc.lower()
        if host.startswith("www."):
            host = host[4:]
        query = [(key, val) for key, val in parse_qsl(parts.query, keep_blank_values=True)
                 if not key.lower().startswith("utm_") and key.lower() not in TRACKING_KEYS]
        path = re.sub(r"/{2,}", "/", parts.path or "/")
        return urlunsplit((parts.scheme.lower(), host, path, urlencode(query, doseq=True), ""))
    except Exception:
        return raw


def safe_media_url(value):
    if not value:
        return ""
    value = html.unescape(str(value).strip())
    if value.startswith("//"):
        value = "https:" + value
    parsed = urlparse(value)
    return value if parsed.scheme in ("http", "https") and parsed.netloc else ""


def local_name(tag):
    return str(tag).rsplit("}", 1)[-1].lower()


def first_img_in_html(*values):
    for value in values:
        if not value:
            continue
        raw = html.unescape(str(value))
        match = re.search(r"<img\b[^>]*?\b(?:src|data-src)\s*=\s*['\"]([^'\"]+)['\"]", raw, re.I)
        if match:
            url = safe_media_url(match.group(1))
            if url:
                return url
    return ""


def find_feed_media(item, descriptions):
    image_url = first_img_in_html(*descriptions)
    audio_url = video_url = generic_url = ""
    largest_width, largest_url = 0, ""
    for node in item.iter():
        tag = local_name(node.tag)
        attrs = {str(key).lower(): value for key, value in node.attrib.items()}
        mime = str(attrs.get("type", "")).lower()
        medium = str(attrs.get("medium", "")).lower()
        rel = str(attrs.get("rel", "")).lower()
        candidate = safe_media_url(attrs.get("url") or attrs.get("href") or attrs.get("src") or node.text)
        if not candidate:
            continue
        path = urlparse(candidate).path.lower()
        is_image = tag in ("thumbnail", "image") or medium == "image" or mime.startswith("image/") or path.endswith((".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif"))
        is_audio = medium == "audio" or mime.startswith("audio/") or path.endswith((".mp3", ".m4a", ".aac", ".ogg", ".wav", ".opus"))
        is_video = medium == "video" or mime.startswith("video/") or path.endswith((".mp4", ".webm", ".m4v", ".mov"))
        if tag == "link" and rel != "enclosure":
            continue
        width = str(attrs.get("width", ""))
        if is_image and width.isdigit() and int(width) > largest_width:
            largest_width, largest_url = int(width), candidate
        if not image_url and is_image:
            image_url = candidate
        elif not audio_url and is_audio:
            audio_url = candidate
        elif not video_url and is_video:
            video_url = candidate
        elif not generic_url and rel == "enclosure":
            generic_url = candidate
    # Quand le flux propose plusieurs tailles, garder la plus grande : la photo s'affiche en pleine largeur.
    if largest_width >= 300:
        image_url = largest_url
    return image_url, audio_url, video_url, generic_url


def image_exists(url):
    try:
        request = Request(url, method="HEAD", headers={"User-Agent": "NEXUS/1.0"})
        with urlopen(request, timeout=8) as response:
            return response.headers.get_content_type().startswith("image/")
    except Exception:
        return False


def larger_image(url, exists=image_exists):
    """La BBC publie des vignettes de 240 px : prendre la version 800 px seulement si elle répond."""
    if "ichef.bbci.co.uk/ace/standard/240/" not in url:
        return url
    candidate = url.replace("/ace/standard/240/", "/ace/standard/800/", 1)
    return candidate if exists(candidate) else url


def load_translation_cache():
    global CACHE_TRADUCTIONS
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as file:
            CACHE_TRADUCTIONS = json.load(file)
        if not isinstance(CACHE_TRADUCTIONS, dict):
            CACHE_TRADUCTIONS = {}
    except (FileNotFoundError, json.JSONDecodeError):
        CACHE_TRADUCTIONS = {}
    print(f"Cache chargé : {len(CACHE_TRADUCTIONS)} traductions.")


def load_translator():
    opus = load_opus()
    if opus is not None:
        # Les anciennes traductions Argos sont refaites une fois avec le nouveau modèle.
        if CACHE_TRADUCTIONS.get(ENGINE_KEY) != "opus":
            CACHE_TRADUCTIONS.clear()
            CACHE_TRADUCTIONS[ENGINE_KEY] = "opus"
        print("Traduction anglais-français : OPUS-MT.")
        return opus
    if argos_translate is None:
        print("ATTENTION TRADUCTION : Argos Translate absent, collecte sans traduction.")
        return None
    try:
        languages = argos_translate.get_installed_languages()
        english = next((lang for lang in languages if lang.code == "en"), None)
        french = next((lang for lang in languages if lang.code == "fr"), None)
        if not english or not french:
            print("ATTENTION TRADUCTION : langues en/fr non installées.")
            return None
        translator = english.get_translation(french)
        probe = "The latest developments are being closely monitored."
        translated_probe = clean_text(translator.translate(probe))
        if not translated_probe or translated_probe.casefold() == probe.casefold():
            print("ATTENTION TRADUCTION : test du modèle non concluant.")
            return None
        print(f"Traduction anglais-français opérationnelle : {translated_probe}")
        return translator
    except Exception as error:
        print(f"ATTENTION TRADUCTION : {error}")
        return None


def fix_translation(original, translated):
    """Corrige des fautes connues du modèle, seulement quand le texte d'origine le prouve."""
    if "£" in original and "€" not in original and "euro" not in original.lower():
        translated = re.sub(r"d['’]euros\b", "de livres", translated)
        translated = re.sub(r"\beuros\b", "livres", translated)
    translated = re.sub(r"\bEl Nio\b", "El Niño", translated)
    translated = re.sub(r"\bLa Nia\b", "La Niña", translated)
    if re.search(r"\bcrush(es)?\b", original, re.IGNORECASE):
        translated = re.sub(r"\bécrasements\b", "bousculades", translated)
        for wrong, right in (("Le crush", "La bousculade"), ("le crush", "la bousculade"), ("Un crush", "Une bousculade"),
                             ("un crush", "une bousculade"), ("du crush", "de la bousculade"), ("au crush", "à la bousculade")):
            translated = re.sub(rf"\b{wrong}\b", right, translated)
    return translated


def translate_text(text, source, translator, max_length=None):
    text = clean_text(text)
    if not text or source not in SOURCES_ANGLAISES or translator is None:
        return text
    # Descriptions can be bounded to control memory/CPU; titles are never cut.
    if max_length and len(text) > max_length:
        text = text[:max_length].rsplit(" ", 1)[0]
    cached = CACHE_TRADUCTIONS.get(text)
    if cached and clean_text(cached).casefold() != text.casefold():
        return fix_translation(text, cached)
    try:
        translated = translator.translate(text)
        if translated:
            translated = clean_text(translated)
            CACHE_TRADUCTIONS[text] = translated
            return fix_translation(text, translated)
    except Exception as error:
        print(f"ERREUR TRADUCTION ({source}) : {error}")
    return text


def item_text(item, candidates):
    for candidate in candidates:
        value = item.findtext(candidate)
        if value and str(value).strip():
            return str(value).strip()
    return ""


def extract_item_link(item):
    direct = item_text(item, ("link", "{*}link"))
    if direct:
        return safe_media_url(direct)
    for node in item.iter():
        if local_name(node.tag) == "link":
            attrs = {str(key).lower(): value for key, value in node.attrib.items()}
            if attrs.get("rel", "alternate") in ("alternate", ""):
                candidate = safe_media_url(attrs.get("href") or node.text)
                if candidate:
                    return candidate
    return ""


def fetch_feed(feed):
    category, source, url = feed
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "NEXUS-News/5.0 (+RSS reader)"})
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            xml = response.read()
        root = ET.fromstring(xml)
        items = root.findall(".//item") or root.findall(".//{*}entry")
        results = []
        for item in items[:MAX_ITEMS_SCANNED_PER_FEED]:
            title = item_text(item, ("title", "{*}title"))
            link = extract_item_link(item)
            date = item_text(item, ("pubDate", "{*}published", "{*}updated", "{*}date"))
            description = item_text(item, ("description", "{*}summary", "{*}description"))
            encoded = item_text(item, ("{*}encoded", "{*}content"))
            if not title or not link:
                continue
            image_url, audio_url, video_url, generic_url = find_feed_media(item, (description, encoded))
            article = {
                "title": clean_text(title), "link": link, "date": date,
                "description": clean_text(description or encoded),
                "source": source, "category": category
            }
            if image_url:
                article["imageUrl"] = larger_image(image_url)
            if audio_url:
                article["audioUrl"] = audio_url
            if video_url:
                article["videoUrl"] = video_url
            if generic_url:
                article["mediaUrl"] = generic_url
            results.append(article)
        return feed, results, None
    except Exception as error:
        return feed, [], str(error)


def source_status(feed, results, error):
    """État d'un flux à la dernière collecte, affiché dans l'application."""
    category, source, _ = feed
    return {"source": source, "category": category, "ok": not error, "items": len(results)}


def save_translation_cache():
    global CACHE_TRADUCTIONS
    engine = CACHE_TRADUCTIONS.pop(ENGINE_KEY, None)
    if len(CACHE_TRADUCTIONS) > MAX_CACHE_SIZE:
        CACHE_TRADUCTIONS = dict(list(CACHE_TRADUCTIONS.items())[-MAX_CACHE_SIZE:])
    if engine:
        CACHE_TRADUCTIONS[ENGINE_KEY] = engine
    with open(CACHE_FILE, "w", encoding="utf-8") as file:
        json.dump(CACHE_TRADUCTIONS, file, ensure_ascii=False)
    print(f"Cache enregistré : {len(CACHE_TRADUCTIONS)} traductions.")


def main():
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=MAX_ARTICLE_AGE_DAYS)
    load_translation_cache()
    translator = load_translator()
    articles = []
    seen = set()
    translated_titles = translated_descriptions = 0
    rejected_old = rejected_date = rejected_future = 0
    statuses = []
    print(f"Démarrage NEXUS V5.0 — fenêtre de fraîcheur : {MAX_ARTICLE_AGE_DAYS} jours.")

    with ThreadPoolExecutor(max_workers=12) as executor:
        futures = [executor.submit(fetch_feed, feed) for feed in FEEDS]
        for future in as_completed(futures):
            feed, results, error = future.result()
            category, source, _ = feed
            statuses.append(source_status(feed, results, error))
            if error:
                print(f"Flux indisponible : {source} — {error}")
                continue
            eligible = []
            for article in results:
                parsed = parse_date(article.get("date"))
                if parsed is None:
                    rejected_date += 1
                    continue
                if parsed < cutoff:
                    rejected_old += 1
                    continue
                if parsed > now + timedelta(hours=MAX_FUTURE_DATE_HOURS):
                    rejected_future += 1
                    continue
                eligible.append(article)
            eligible.sort(key=lambda item: date_sort_value(item.get("date", "")), reverse=True)

            added = 0
            for article in eligible[:MAX_ARTICLES_PER_FEED]:
                identity = canonical_link(article["link"])
                if identity and identity in seen:
                    continue
                if identity:
                    seen.add(identity)
                original_title = article["title"]
                original_description = article["description"]
                article["originalTitle"] = original_title
                article["originalDescription"] = original_description
                article["title"] = translate_text(original_title, source, translator)
                article["description"] = translate_text(original_description, source, translator, MAX_DESCRIPTION_LENGTH)
                translated_titles += int(article["title"] != original_title)
                translated_descriptions += int(article["description"] != original_description and bool(original_description))
                articles.append(article)
                added += 1
            print(f"OK : {source} — {category} ({added} articles récents)")

    articles.sort(key=lambda article: date_sort_value(article.get("date", "")), reverse=True)
    articles = articles[:MAX_TOTAL_ARTICLES]
    if not articles:
        raise SystemExit(
            "Aucun article récent et valide n'a été récupéré. "
            "Le fichier news.json existant est conservé : vérifier les flux RSS."
        )
    payload = {
        "schema_version": 2,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "count": len(articles),
        "collection_window_days": MAX_ARTICLE_AGE_DAYS,
        "sources_status": sorted(statuses, key=lambda item: (item["source"], item["category"])),
        "articles": articles
    }
    output_temp = OUTPUT_FILE + ".tmp"
    with open(output_temp, "w", encoding="utf-8") as file:
        json.dump(payload, file, ensure_ascii=False, indent=2)
    import os
    os.replace(output_temp, OUTPUT_FILE)
    save_translation_cache()
    print("--------------------------------")
    print(f"NEXUS : {len(articles)} articles récents publiés.")
    print(f"Articles rejetés (anciens) : {rejected_old}")
    print(f"Articles rejetés (date absente/illisible) : {rejected_date}")
    print(f"Articles rejetés (date future incohérente) : {rejected_future}")
    print(f"Articles avec image : {sum(bool(article.get('imageUrl')) for article in articles)}")
    print(f"Articles avec audio : {sum(bool(article.get('audioUrl')) for article in articles)}")
    print(f"Articles avec vidéo : {sum(bool(article.get('videoUrl')) for article in articles)}")
    print(f"Titres traduits : {translated_titles}")
    print(f"Descriptions traduites : {translated_descriptions}")
    if translator is None:
        print("ATTENTION : collecte effectuée sans traduction. Vérifier Argos/PyTorch dans le workflow.")
    print("Actualisation terminée.")


if __name__ == "__main__":
    main()
