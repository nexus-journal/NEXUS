#!/usr/bin/env python3
"""NEXUS V5.2 — conservative, source-based cross-media event grouping.

Uses only Python's standard library. The engine is deterministic, local-first,
and preserves the original feed records for audit and source opening.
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

SCHEMA_VERSION = 3
DEFAULT_WINDOW_HOURS = 96
DEFAULT_THRESHOLD = 0.265
MAX_CANDIDATE_PAIRS = 500
MERGE_SLACK = 0.025
MERGE_DENSITY = 0.20

STOPWORDS = set((
    "a an and are as at be been being but by can could did do does for from had has have he her hers him his how i if in into is it its may might more most must my no not of on or our out over she should so than that the their theirs them then there these they this those through to too under up us was we were what when where which who will with would you your"
    " le la les l de du des un une et en à au aux pour par sur dans avec sans que qui quoi dont ce cette ces son sa ses leur leurs est sont être avoir a ont été se il elle ils elles nous vous on plus moins comme après avant selon alors mais ou où fait faire tout tous toute toutes pas depuis entre vers aussi bien encore très chaque plusieurs cette celui celle ceux celles donc car ni si ne je tu mon ma mes tes ton ta notre votre leurs eux lui on y d'une d'un s'est c'est qu'il qu'elle"
    " aujourd'hui hier demain matin soir lundi mardi mercredi jeudi vendredi samedi dimanche janvier février mars avril mai juin juillet août septembre octobre novembre décembre"
    " image images photo photos vidéo videos videos galerie galeries album albums diaporama pictures picture gallery galleries photos year en direct live liveblog direct revue review roundup recap récapitulatif récap bilan semaine week"
).split())

TOKEN_RE = re.compile(r"[a-z0-9]{2,}")
TRACKING_KEYS = {"fbclid", "gclid", "mc_cid", "mc_eid", "ref", "source"}
YEAR_RE = re.compile(r"^(?:19|20)\d{2}$")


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


# Variantes d'un même nom ramenées à une forme unique (après suppression des accents).
ALIASES = {
    **dict.fromkeys("ukrainien ukrainienne ukrainiens ukrainiennes ukrainian".split(), "ukraine"),
    **dict.fromkeys("russe russes russian".split(), "russie"),
    **dict.fromkeys("pakistanais pakistanaise pakistani".split(), "pakistan"),
    **dict.fromkeys("iranien iranienne iraniens iranian".split(), "iran"),
    **dict.fromkeys("syrien syrienne syriens syrian".split(), "syrie"),
    **dict.fromkeys("chinois chinoise chinese".split(), "chine"),
    "ceasefire": "treve",
}
# Mots trop généraux pour prouver à eux seuls que deux articles parlent du même fait.
WEAK_ANCHORS = set("noel christmas annee annees monde pays jour jours nouveau nouvelle nouveaux etats unis premier premiere apres avant".split())


def normalize_term(term: str) -> str:
    term = ALIASES.get(term, term)
    if len(term) > 4 and term.endswith("s") and not term.endswith("ss"):
        term = term[:-1]
    return ALIASES.get(term, term)


def tokens(value: Any) -> set[str]:
    text = fold_text(value).replace("cessez-le-feu", "treve").replace("cease-fire", "treve")
    return {
        normalize_term(term) for term in TOKEN_RE.findall(text)
        if term not in STOPWORDS and len(term) > 2 and not YEAR_RE.fullmatch(term)
    }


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
    """Normalize common tracking noise for identity checks, not display."""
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
        description = article_text(article, "description", "originalDescription")
        prepared.append({
            "raw": article,
            "title": title,
            "description": description,
            "source": clean_text(article.get("source")) or "Source inconnue",
            "category": clean_text(article.get("category")) or "Autres",
            "link": link,
            "identity": identity,
            "date": date,
            "title_tokens": tokens(title),
            "description_tokens": tokens(description),
            "original_title_tokens": tokens(article.get("originalTitle")),
            "original_description_tokens": tokens(article.get("originalDescription")),
        })
    prepared.sort(key=lambda x: x["date"] or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    return prepared


def weighted_jaccard(a: set[str], b: set[str], idf: dict[str, float]) -> float:
    if not a or not b:
        return 0.0
    union = a | b
    denom = sum(idf.get(t, 1.0) for t in union)
    return sum(idf.get(t, 1.0) for t in a & b) / denom if denom else 0.0


def jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def overlap_coefficient(a: set[str], b: set[str]) -> float:
    return len(a & b) / min(len(a), len(b)) if a and b else 0.0


def build_idf(articles: list[dict[str, Any]]) -> dict[str, float]:
    df: Counter[str] = Counter()
    for item in articles:
        df.update(item["title_tokens"] | item["description_tokens"]
                  | item.get("original_title_tokens", set()) | item.get("original_description_tokens", set()))
    total = max(1, len(articles))
    return {term: math.log(1 + (total + 1) / (count + 1)) + 1.0 for term, count in df.items()}


def _anchor_terms(terms: set[str]) -> set[str]:
    # Years and broad media-format terms have already been removed by tokens().
    # Three-letter acronyms such as AfD and ESA remain useful identifiers.
    return {term for term in terms
            if term not in WEAK_ANCHORS and (len(term) >= 4 or term in {"afd", "esa", "om", "onu", "uefa", "dji"})}


def score_pair(a: dict[str, Any], b: dict[str, Any], idf: dict[str, float],
               window_hours: int = DEFAULT_WINDOW_HOURS) -> dict[str, Any] | None:
    """Best of two readings: translated text, and the feeds' original wording.

    Two English articles often match better before translation than after it.
    """
    best = _score_texts(a, b, idf, window_hours)
    if a.get("original_title_tokens") and b.get("original_title_tokens"):
        original = [{**item, "title_tokens": item["original_title_tokens"],
                     "description_tokens": item["original_description_tokens"]} for item in (a, b)]
        other = _score_texts(original[0], original[1], idf, window_hours)
        if other and (not best or other["score"] > best["score"]):
            best = other
    return best


def _score_texts(a: dict[str, Any], b: dict[str, Any], idf: dict[str, float],
                 window_hours: int) -> dict[str, Any] | None:
    if a["identity"] and a["identity"] == b["identity"]:
        return None
    if a["source"].casefold() == b["source"].casefold():
        return None

    da, db = a["date"], b["date"]
    delta_hours = abs((da - db).total_seconds()) / 3600 if da and db else None
    if delta_hours is not None and delta_hours > window_hours:
        return None

    ta, tb = a["title_tokens"], b["title_tokens"]
    da_tokens, db_tokens = a["description_tokens"], b["description_tokens"]
    ca, cb = ta | da_tokens, tb | db_tokens
    shared_title = ta & tb
    shared_all = ca & cb
    shared_title_anchors = _anchor_terms(shared_title)
    shared_description_anchors = _anchor_terms(da_tokens & db_tokens)

    # Do not let a year, generic photo roundup, or one broad topic word create
    # a cross-media dossier by itself. Require a recognisable shared anchor.
    title_evidence = bool(shared_title_anchors) and (
        len(shared_title) >= 2 or overlap_coefficient(ta, tb) >= 0.45
        or jaccard(da_tokens, db_tokens) >= 0.16
    )
    description_evidence = len(shared_description_anchors) >= 2 and jaccard(da_tokens, db_tokens) >= 0.18
    if not title_evidence and not description_evidence:
        return None

    title_j = jaccard(ta, tb)
    title_cover = overlap_coefficient(ta, tb)
    desc_j = jaccard(da_tokens, db_tokens)
    weighted = weighted_jaccard(ca, cb, idf)
    rare_shared = [term for term in shared_all if idf.get(term, 1.0) >= 1.55]
    rare_signal = min(1.0, len(rare_shared) / 4.0)

    score = (0.35 * title_j + 0.17 * title_cover + 0.18 * desc_j
             + 0.20 * weighted + 0.10 * rare_signal)
    if a["category"] != b["category"]:
        score *= 0.90
    if delta_hours is not None and delta_hours > 48:
        score *= 0.94

    if score < 0.24:
        return None
    return {
        "score": round(min(1.0, score), 4),
        "title_jaccard": round(title_j, 4),
        "title_overlap": round(title_cover, 4),
        "description_jaccard": round(desc_j, 4),
        "shared_terms": sorted(shared_all, key=lambda t: idf.get(t, 1.0), reverse=True)[:12],
        "shared_title_terms": sorted(shared_title),
        "anchor_terms": sorted(shared_title_anchors | shared_description_anchors),
        "delta_hours": round(delta_hours, 1) if delta_hours is not None else None,
    }


def dynamic_threshold(pair: dict[str, Any], base: float = DEFAULT_THRESHOLD) -> float:
    delta = pair.get("delta_hours")
    threshold = base
    if delta is not None and delta > 48:
        threshold += 0.035
    if delta is not None and delta > 72:
        threshold += 0.035
    return threshold


def cluster_articles(articles: list[dict[str, Any]], threshold: float = DEFAULT_THRESHOLD,
                     window_hours: int = DEFAULT_WINDOW_HOURS) -> tuple[list[list[int]], list[dict[str, Any]]]:
    """Greedy clustering with anchor checks and support against weak bridge matches."""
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
                    comparisons.append((member_idx, pair))
            if not comparisons:
                continue
            comparisons.sort(key=lambda row: row[1]["score"], reverse=True)
            best = comparisons[0][1]
            required = dynamic_threshold(best, threshold)
            if best["score"] < required:
                continue
            # For groups of 3+, a new article must have more than one reasonable
            # connection; one weak bridge cannot fuse two unrelated stories.
            if len(cluster) >= 2:
                support = [row[1]["score"] for row in comparisons if row[1]["score"] >= max(0.22, required - 0.10)]
                if len(support) < 2:
                    continue
            if best["score"] > best_score:
                best_score, best_cluster = best["score"], cluster_idx
                for member_idx, comparison in comparisons[:3]:
                    pair_rows.append({"article_index": idx, "matched_index": member_idx, **comparison})

        if best_cluster >= 0:
            clusters[best_cluster].append(idx)
        else:
            clusters.append([idx])

    clusters = merge_clusters(clusters, articles, idf, window_hours, threshold)
    result = [cluster for cluster in clusters if len(cluster) >= 2]
    result.sort(key=lambda group: (
        len({articles[i]["source"] for i in group}), len(group),
        articles[group[0]]["date"] or datetime.min.replace(tzinfo=timezone.utc)
    ), reverse=True)
    return result, pair_rows


def merge_clusters(clusters: list[list[int]], articles: list[dict[str, Any]], idf: dict[str, float],
                   window_hours: int, threshold: float) -> list[list[int]]:
    """Join groups that describe the same event but were opened separately.

    A merge needs several links between the two groups, never a single bridge.
    """
    cache: dict[tuple[int, int], float] = {}

    def link(i: int, j: int) -> float:
        key = (min(i, j), max(i, j))
        if key not in cache:
            pair = score_pair(articles[i], articles[j], idf, window_hours)
            cache[key] = pair["score"] if pair else 0.0
        return cache[key]

    groups = [list(group) for group in clusters]
    merged = True
    while merged:
        merged = False
        for x in range(len(groups)):
            for y in range(x + 1, len(groups)):
                first, second = groups[x], groups[y]
                if len(first) < 2 and len(second) < 2:
                    continue
                scores = [link(i, j) for i in first for j in second]
                strong = sum(1 for value in scores if value >= threshold - MERGE_SLACK)
                if strong >= 2 and strong / len(scores) >= MERGE_DENSITY:
                    groups[x] = first + second
                    del groups[y]
                    merged = True
                    break
            if merged:
                break
    return groups


def make_event(group: list[int], articles: list[dict[str, Any]], idf: dict[str, float]) -> dict[str, Any]:
    members = [articles[i] for i in group]
    members.sort(key=lambda x: x["date"] or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    title = members[0]["title"]
    sources = sorted({item["source"] for item in members}, key=str.casefold)
    shared = set.intersection(*(item["title_tokens"] | item["description_tokens"] for item in members)) if members else set()
    if not shared:
        counts = Counter(term for item in members for term in (item["title_tokens"] | item["description_tokens"]))
        shared = {term for term, count in counts.items() if count >= 2}
    url_seed = "|".join(sorted(item["identity"] or item["link"] for item in members))
    signature = "|".join((title, members[0]["category"], url_seed))
    event_id = hashlib.sha1(signature.encode("utf-8")).hexdigest()[:12]
    raw_articles = [item["raw"] for item in members]
    newest = members[0]["date"]
    oldest = min((item["date"] for item in members if item["date"]), default=None)

    pair_scores = []
    best = [0.0] * len(members)
    for i, first in enumerate(members):
        for j in range(i + 1, len(members)):
            pair = score_pair(first, members[j], idf)
            if pair:
                pair_scores.append(pair["score"])
                best[i] = max(best[i], pair["score"])
                best[j] = max(best[j], pair["score"])
    average_score = sum(pair_scores) / len(pair_scores) if pair_scores else 0.0
    floor_score = min(pair_scores) if pair_scores else 0.0
    label_average, label_floor = average_score, floor_score
    # In a larger dossier the weakest of all pairs is almost always low. When most
    # members share at least two title or summary terms, judge each article on its
    # closest counterpart instead. A chain without that common core keeps the strict reading.
    if len(members) >= 3:
        counts = Counter(term for item in members for term in _anchor_terms(item["title_tokens"] | item["description_tokens"]))
        core = [term for term, count in counts.items() if count >= 0.75 * len(members)]
        if len(core) >= 2:
            label_average, label_floor = sum(best) / len(best), min(best)
    # Labels are editorial review cues, never calibrated probabilities.
    if label_average >= 0.52 and label_floor >= 0.34:
        match_label = "Signal textuel fort"
    elif label_average >= 0.39 and label_floor >= 0.27:
        match_label = "Signal textuel modéré"
    else:
        match_label = "À vérifier"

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
        "match_score": round(average_score, 4),
        "match_floor": round(floor_score, 4),
        "match_label": match_label,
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
        "events": [{k: e[k] for k in ("id", "title", "article_count", "source_count", "sources", "keywords", "match_score", "match_floor", "match_label")} for e in events],
        "review_candidates": pair_rows[:MAX_CANDIDATE_PAIRS],
        "notes": [
            "Les regroupements sont des propositions heuristiques, pas des faits vérifiés.",
            "Les articles originaux sont conservés dans events.json pour permettre l'ouverture des sources.",
            "Les indices textuels servent au tri et à la relecture; ils ne sont pas des probabilités.",
            "Les titres génériques de type galerie, bilan ou revue sont écartés comme preuves autonomes.",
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
    parser = argparse.ArgumentParser(description="Construit les dossiers d'événements NEXUS V5.2.")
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
