#!/usr/bin/env python3
"""NEXUS Foundation 02 — deterministic, local-first event grouping.

Uses only the Python standard library. It does not call an AI API and does not
modify source articles. Output is intended for NEXUS's static frontend.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 2
DEFAULT_WINDOW_HOURS = 96
DEFAULT_THRESHOLD = 0.31
MAX_CANDIDATE_PAIRS = 500

STOPWORDS = set((
    "a an and are as at be been being but by can could did do does for from had has have he her hers him his how i if in into is it its may might more most must my no not of on or our out over she should so than that the their theirs them then there these they this those through to too under up us was we were what when where which who will with would you your"
    " le la les l de du des un une et en à au aux pour par sur dans avec sans que qui quoi dont ce cette ces son sa ses leur leurs est sont être avoir a ont été se il elle ils elles nous vous on plus moins comme après avant selon alors mais ou où fait faire tout tous toute toutes pas depuis entre vers aussi bien encore très chaque plusieurs cette celui celle ceux celles donc car ni si ne je tu mon ma mes tes ton ta notre votre leurs eux lui on y d'une d'un s'est c'est qu'il qu'elle"
    " aujourd'hui hier demain matin soir lundi mardi mercredi jeudi vendredi samedi dimanche janvier février mars avril mai juin juillet août septembre octobre novembre décembre"
).split())

TOKEN_RE = re.compile(r"[a-z0-9]{2,}")
TRACKING_KEYS = {"fbclid", "gclid", "mc_cid", "mc_eid", "ref", "source"}


def clean_text(value: Any) -> str:
    if value is None:
        return ""
    text = unicodedata.normalize("NFKC", str(value))
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def fold_text(value: Any) -> str:
    text = clean_text(value).casefold()
    text = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in text if not unicodedata.combining(ch))


def tokens(value: Any) -> set[str]:
    return {t for t in TOKEN_RE.findall(fold_text(value)) if t not in STOPWORDS and len(t) > 2}


def parse_date(value: Any) -> datetime | None:
    if not value:
        return None
    raw = str(value).strip()
    try:
        dt = parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except (TypeError, ValueError, OverflowError):
        pass
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except (TypeError, ValueError, OverflowError):
        return None


def canonical_link(value: Any) -> str:
    """Normalize common tracking noise for identity checks, not for display."""
    from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
    raw = clean_text(value)
    if not raw:
        return ""
    try:
        parts = urlsplit(raw)
        if parts.scheme.lower() not in {"http", "https"} or not parts.netloc:
            return raw
        host = parts.netloc.lower()
        if host.startswith("www."):
            host = host[4:]
        query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
                 if not k.lower().startswith("utm_") and k.lower() not in TRACKING_KEYS]
        path = re.sub(r"/{2,}", "/", parts.path or "/")
        return urlunsplit((parts.scheme.lower(), host, path, urlencode(query, doseq=True), ""))
    except Exception:
        return raw


def article_text(article: dict[str, Any], key: str, original_key: str) -> str:
    # Compare/display translated French text when it exists; keep the publisher's
    # original separately in the raw article for audit and source fidelity.
    translated = clean_text(article.get(key))
    return translated or clean_text(article.get(original_key))


def prepare_articles(raw_articles: list[dict[str, Any]]) -> list[dict[str, Any]]:
    prepared: list[dict[str, Any]] = []
    seen: set[str] = set()
    for article in raw_articles:
        if not isinstance(article, dict):
            continue
        title = article_text(article, "title", "originalTitle")
        link = clean_text(article.get("link"))
        identity = canonical_link(link)
        if not title or not link or (identity and identity in seen):
            continue
        if identity:
            seen.add(identity)
        date = parse_date(article.get("date"))
        prepared.append({
            "raw": article,
            "title": title,
            "description": article_text(article, "description", "originalDescription"),
            "source": clean_text(article.get("source")) or "Source inconnue",
            "category": clean_text(article.get("category")) or "Autres",
            "link": link,
            "identity": identity,
            "date": date,
            "title_tokens": tokens(title),
            "description_tokens": tokens(article_text(article, "description", "originalDescription")),
        })
    prepared.sort(key=lambda x: x["date"] or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    return prepared


def weighted_jaccard(a: set[str], b: set[str], idf: dict[str, float]) -> float:
    if not a or not b:
        return 0.0
    union = a | b
    denom = sum(idf.get(t, 1.0) for t in union)
    if not denom:
        return 0.0
    numer = sum(idf.get(t, 1.0) for t in a & b)
    return numer / denom


def jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def overlap_coefficient(a: set[str], b: set[str]) -> float:
    return len(a & b) / min(len(a), len(b)) if a and b else 0.0


def build_idf(articles: list[dict[str, Any]]) -> dict[str, float]:
    df: Counter[str] = Counter()
    for item in articles:
        all_terms = item["title_tokens"] | item["description_tokens"]
        df.update(all_terms)
    total = max(1, len(articles))
    return {term: math.log(1 + (total + 1) / (count + 1)) + 1.0 for term, count in df.items()}


def score_pair(a: dict[str, Any], b: dict[str, Any], idf: dict[str, float],
               window_hours: int = DEFAULT_WINDOW_HOURS) -> dict[str, Any] | None:
    if a["identity"] and a["identity"] == b["identity"]:
        return None
    # A dossier is a cross-media comparison, not a way to merge one outlet's
    # separate feed sections (which can duplicate or cover related topics).
    if a["source"].casefold() == b["source"].casefold():
        return None
    da, db = a["date"], b["date"]
    delta_hours = abs((da - db).total_seconds()) / 3600 if da and db else None
    if delta_hours is not None and delta_hours > window_hours:
        return None

    ta, tb = a["title_tokens"], b["title_tokens"]
    ca = ta | a["description_tokens"]
    cb = tb | b["description_tokens"]
    shared_title = ta & tb
    shared_all = ca & cb
    if not shared_title and len(shared_all) < 3:
        return None

    title_j = jaccard(ta, tb)
    title_cover = overlap_coefficient(ta, tb)
    desc_j = jaccard(a["description_tokens"], b["description_tokens"])
    weighted = weighted_jaccard(ca, cb, idf)
    # Rare shared words carry more signal than common terms such as "France".
    rare_shared = [t for t in shared_all if idf.get(t, 1.0) >= 1.55]
    rare_signal = min(1.0, len(rare_shared) / 4.0)

    score = (0.32 * title_j + 0.18 * title_cover + 0.14 * desc_j
             + 0.24 * weighted + 0.12 * rare_signal)
    if a["category"] != b["category"]:
        score *= 0.92
    if delta_hours is not None and delta_hours > 48:
        score *= 0.92

    # Candidate floor avoids joining articles on one common word only.
    if score < 0.20 or (len(shared_title) == 0 and len(rare_shared) < 3):
        return None
    return {
        "score": round(min(1.0, score), 4),
        "title_jaccard": round(title_j, 4),
        "title_overlap": round(title_cover, 4),
        "description_jaccard": round(desc_j, 4),
        "shared_terms": sorted(shared_all, key=lambda t: idf.get(t, 1.0), reverse=True)[:12],
        "shared_title_terms": sorted(shared_title),
        "delta_hours": round(delta_hours, 1) if delta_hours is not None else None,
    }


def dynamic_threshold(pair: dict[str, Any], base: float = DEFAULT_THRESHOLD) -> float:
    delta = pair.get("delta_hours")
    threshold = base
    if delta is not None and delta > 48:
        threshold += 0.04
    if delta is not None and delta > 72:
        threshold += 0.04
    return threshold


def cluster_articles(articles: list[dict[str, Any]], threshold: float = DEFAULT_THRESHOLD,
                     window_hours: int = DEFAULT_WINDOW_HOURS) -> tuple[list[list[int]], list[dict[str, Any]]]:
    """Greedy, cohesion-aware clustering; avoids blind transitive union-find merges."""
    idf = build_idf(articles)
    clusters: list[list[int]] = []
    pair_rows: list[dict[str, Any]] = []

    for idx, article in enumerate(articles):
        best_cluster = -1
        best_score = 0.0
        for cluster_idx, cluster in enumerate(clusters):
            comparisons = []
            for member_idx in cluster:
                pair = score_pair(article, articles[member_idx], idf, window_hours)
                if pair:
                    comparisons.append(pair)
            if not comparisons:
                continue
            comparisons.sort(key=lambda p: p["score"], reverse=True)
            best = comparisons[0]
            required = dynamic_threshold(best, threshold)
            # Require one convincing match and reasonable support from a second
            # member for larger clusters. One weak bridge cannot merge dossiers.
            if best["score"] < required:
                continue
            if len(cluster) >= 2 and len(comparisons) >= 2:
                if comparisons[1]["score"] < max(0.18, required - 0.14):
                    continue
            if best["score"] > best_score:
                best_score, best_cluster = best["score"], cluster_idx
                for comparison in comparisons[:3]:
                    pair_rows.append({"article_index": idx, "matched_index": cluster[0], **comparison})

        if best_cluster >= 0:
            clusters[best_cluster].append(idx)
        else:
            clusters.append([idx])

    # Keep only useful, multi-article clusters and sort members by date.
    result = []
    for cluster in clusters:
        if len(cluster) >= 2:
            result.append(cluster)
    result.sort(key=lambda group: (len({articles[i]["source"] for i in group}), len(group),
                                   articles[group[0]]["date"] or datetime.min.replace(tzinfo=timezone.utc)), reverse=True)
    return result, pair_rows


def make_event(group: list[int], articles: list[dict[str, Any]], idf: dict[str, float]) -> dict[str, Any]:
    members = [articles[i] for i in group]
    members.sort(key=lambda x: x["date"] or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    title = members[0]["title"]
    sources = sorted({item["source"] for item in members}, key=str.casefold)
    shared = set.intersection(*(item["title_tokens"] | item["description_tokens"] for item in members)) if members else set()
    # For evolving coverage, common words across every member can be empty.
    if not shared:
        counts = Counter(t for item in members for t in (item["title_tokens"] | item["description_tokens"]))
        shared = {t for t, n in counts.items() if n >= 2}
    url_seed = "|".join(sorted(item["identity"] or item["link"] for item in members))
    signature = "|".join((title, members[0]["category"], url_seed))
    event_id = hashlib.sha1(signature.encode("utf-8")).hexdigest()[:12]
    raw_articles = [item["raw"] for item in members]
    newest = members[0]["date"]
    oldest = min((item["date"] for item in members if item["date"]), default=None)
    return {
        "id": event_id,
        "title": title,
        "category": members[0]["category"],
        "article_count": len(members),
        "source_count": len(sources),
        "sources": sources,
        "first_seen": oldest.isoformat() if oldest else None,
        "last_updated": newest.isoformat() if newest else None,
        "keywords": sorted(shared, key=lambda t: idf.get(t, 1.0), reverse=True)[:8],
        "articles": raw_articles,
    }


def analyze_payload(payload: dict[str, Any], threshold: float = DEFAULT_THRESHOLD,
                    window_hours: int = DEFAULT_WINDOW_HOURS) -> tuple[dict[str, Any], dict[str, Any]]:
    raw_articles = payload.get("articles", []) if isinstance(payload, dict) else []
    if not isinstance(raw_articles, list):
        raise ValueError("Le champ 'articles' de news.json doit être une liste.")
    articles = prepare_articles(raw_articles)
    clusters, pair_rows = cluster_articles(articles, threshold, window_hours)
    idf = build_idf(articles)
    events = [make_event(group, articles, idf) for group in clusters]
    events.sort(key=lambda e: (e["source_count"], e["article_count"], e.get("last_updated") or ""), reverse=True)

    grouped_indexes = {idx for group in clusters for idx in group}
    report = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "input_article_count": len(raw_articles),
        "valid_unique_article_count": len(articles),
        "duplicate_or_invalid_article_count": len(raw_articles) - len(articles),
        "event_count": len(events),
        "grouped_article_count": len(grouped_indexes),
        "unmatched_article_count": len(articles) - len(grouped_indexes),
        "source_count": len({item["source"] for item in articles}),
        "threshold": threshold,
        "window_hours": window_hours,
        "events": [{k: e[k] for k in ("id", "title", "article_count", "source_count", "sources", "keywords")} for e in events],
        "review_candidates": pair_rows[:MAX_CANDIDATE_PAIRS],
        "notes": [
            "Les regroupements sont des propositions heuristiques, pas des faits vérifiés.",
            "Les articles originaux sont conservés dans events.json pour permettre l'ouverture des sources.",
            "Le score sert au tri technique et ne doit pas être présenté comme une probabilité statistique."
        ],
    }
    events_payload = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": report["generated_at"],
        "article_count": len(articles),
        "event_count": len(events),
        "unmatched_article_count": report["unmatched_article_count"],
        "events": events,
    }
    return events_payload, report


def main() -> int:
    parser = argparse.ArgumentParser(description="Construit les dossiers d'événements NEXUS.")
    parser.add_argument("--input", default="news.json")
    parser.add_argument("--output", default="events.json")
    parser.add_argument("--report", default="events_report.json")
    parser.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD)
    parser.add_argument("--window-hours", type=int, default=DEFAULT_WINDOW_HOURS)
    args = parser.parse_args()

    try:
        with Path(args.input).open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
        events, report = analyze_payload(payload, args.threshold, args.window_hours)
        Path(args.output).write_text(json.dumps(events, ensure_ascii=False, indent=2), encoding="utf-8")
        Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({k: report[k] for k in (
            "input_article_count", "valid_unique_article_count", "event_count",
            "grouped_article_count", "unmatched_article_count", "source_count"
        )}, ensure_ascii=False, indent=2))
        return 0
    except (OSError, json.JSONDecodeError, ValueError) as error:
        print(f"ERREUR NEXUS Intelligence : {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
