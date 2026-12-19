#!/usr/bin/env python3
"""NEXUS V5.5 — persistent, conservative documentary event memory.

The memory stores public article metadata already present in events.json. It
links an updated dossier to an older one only through a shared canonical URL
or a strong, unambiguous title/keyword match.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

SCHEMA_VERSION = 1
RETENTION_DAYS = 365
MAX_EVENTS = 1000
MAX_ARTICLES_PER_EVENT = 80
MAX_SNAPSHOTS_PER_EVENT = 120
MIN_SHARED_TOKENS = 3
MIN_TOKEN_COVERAGE = 0.65
MAX_LEXICAL_GAP_DAYS = 45

STOPWORDS = set("""
a an and are as at be been being but by can could did do does for from had has
have he her hers him his how i if in into is it its may might more most must my
no not of on or our out over she should so than that the their theirs them then
there these they this those through to too under up us was we were what when
where which who will with would you your
le la les l de du des un une et en à au aux pour par sur dans avec sans que qui
quoi dont ce cette ces son sa ses leur leurs est sont être avoir a ont été se
il elle ils elles nous vous on plus moins comme après avant selon alors mais ou
où fait faire tout tous toute toutes pas depuis entre vers aussi bien encore
très chaque plusieurs celui celle ceux celles donc car ni si ne je tu mon ma
mes tes ton ta notre votre eux lui y
news update latest livebreaking breaking images gallery video podcast review
reporting report reports 2026 2025 2024 2023
""".split())

# Exclude gambling/prediction-market stories from the persistent memory view.
# The ordinary news feed is unchanged; this prevents the memory feature from
# becoming a way to discover or follow age-restricted betting services.
RESTRICTED_TOPIC_PATTERNS = (
    r"\bprediction markets?\b", r"\bsports betting\b", r"\bsportsbook\b",
    r"\bgambling\b", r"\bcasino\b", r"\bbookmaker\b", r"\bbetting\b",
    r"\bparis sportifs\b", r"\bparieur\b", r"\bpari\b", r"\bparier\b",
)


def parse_datetime(value: object) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        parsed = value
    else:
        text = str(value).strip()
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            try:
                from email.utils import parsedate_to_datetime
                parsed = parsedate_to_datetime(text)
            except (TypeError, ValueError, OverflowError):
                return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


def _plain_text(value: object) -> str:
    normalized = unicodedata.normalize("NFKD", str(value or ""))
    return "".join(char for char in normalized if not unicodedata.combining(char)).lower()


def _is_restricted_event(event: dict) -> bool:
    keywords = event.get("keywords", [])
    if not isinstance(keywords, list):
        keywords = []
    text = _plain_text(" ".join([str(event.get("title") or ""), *map(str, keywords)]))
    return any(re.search(pattern, text) for pattern in RESTRICTED_TOPIC_PATTERNS)


def canonical_url(value: object) -> str:
    raw = str(value or "").strip()
    if not raw:
        return ""
    try:
        parts = urlsplit(raw)
        if parts.scheme.lower() not in {"http", "https"} or not parts.netloc:
            return ""
        host = parts.netloc.lower()
        path = re.sub(r"/{2,}", "/", parts.path or "/")
        if path != "/":
            path = path.rstrip("/")
        tracking = {"fbclid", "gclid", "mc_cid", "mc_eid", "ref_src"}
        query = [
            (key, val) for key, val in parse_qsl(parts.query, keep_blank_values=True)
            if not key.lower().startswith("utm_") and key.lower() not in tracking
        ]
        return urlunsplit(("https", host, path, urlencode(query, doseq=True), ""))
    except ValueError:
        return ""


def tokens(value: object) -> set[str]:
    words = re.findall(r"[a-z0-9]{4,}", _plain_text(value))
    return {word for word in words if word not in STOPWORDS and not word.isdigit()}


def _article_refs(event: dict) -> list[dict]:
    found: dict[str, dict] = {}
    raw_articles = event.get("articles", [])
    if not isinstance(raw_articles, list):
        return []
    for item in raw_articles:
        if not isinstance(item, dict):
            continue
        link = canonical_url(item.get("link"))
        if not link:
            continue
        found[link] = {
            "title": str(item.get("title") or "")[:500],
            "source": str(item.get("source") or "")[:160],
            "date": str(item.get("date") or "")[:100],
            "link": link,
        }
    return list(found.values())


def _event_tokens(event: dict) -> set[str]:
    keywords = event.get("keywords", [])
    if not isinstance(keywords, list):
        keywords = []
    return tokens(" ".join([str(event.get("title") or ""), *map(str, keywords)]))


def _match_score(current: dict, previous: dict, observed_at: datetime) -> tuple[float, int] | None:
    current_links = {article["link"] for article in _article_refs(current)}
    previous_links = {
        canonical_url(article.get("link"))
        for article in previous.get("articles", [])
        if isinstance(article, dict)
    }
    shared_links = current_links & previous_links
    if shared_links:
        return 1.0, len(shared_links)

    current_category = str(current.get("category") or "").strip().casefold()
    previous_category = str(previous.get("category") or "").strip().casefold()
    if current_category and previous_category and current_category != previous_category:
        return None

    last_seen = parse_datetime(previous.get("last_seen"))
    if not last_seen or observed_at - last_seen > timedelta(days=MAX_LEXICAL_GAP_DAYS):
        return None

    left = _event_tokens(current)
    right = tokens(" ".join([
        str(previous.get("title") or ""),
        " ".join(map(str, previous.get("keywords", []))),
    ]))
    shared = left & right
    if len(shared) < MIN_SHARED_TOKENS:
        return None
    coverage = len(shared) / max(1, min(len(left), len(right)))
    if coverage < MIN_TOKEN_COVERAGE:
        return None
    return min(0.99, coverage), len(shared)


def _find_match(current: dict, records: list[dict], used: set[str],
                observed_at: datetime) -> dict | None:
    scored = []
    for previous in records:
        stable_id = str(previous.get("stable_id") or "")
        if not stable_id or stable_id in used:
            continue
        score = _match_score(current, previous, observed_at)
        if score:
            scored.append((score[0], score[1], previous))
    if not scored:
        return None
    scored.sort(key=lambda row: (row[0], row[1], str(row[2].get("last_seen") or "")), reverse=True)
    if len(scored) > 1 and abs(scored[0][0] - scored[1][0]) < 0.08:
        return None
    return scored[0][2]


def _snapshot(event: dict, observed_at: datetime, new_articles: list[dict],
              new_sources: list[str]) -> dict:
    sources = sorted({str(item) for item in event.get("sources", []) if item})
    return {
        "observed_at": iso(observed_at),
        "title": str(event.get("title") or "Événement sans titre")[:500],
        "article_count": int(event.get("article_count") or len(_article_refs(event))),
        "source_count": int(event.get("source_count") or len(sources)),
        "sources": sources,
        "new_article_count": len(new_articles),
        "new_sources": sorted(new_sources),
        "new_articles": new_articles[:20],
    }


def _new_record(event: dict, observed_at: datetime) -> dict:
    articles = _article_refs(event)
    sources = sorted({str(item) for item in event.get("sources", []) if item})
    first_seen = parse_datetime(event.get("first_seen")) or observed_at
    seed = "|".join([
        str(event.get("id") or ""),
        str(event.get("title") or ""),
        articles[0]["link"] if articles else "",
        iso(observed_at),
    ])
    stable_id = "event-" + hashlib.sha256(seed.encode("utf-8")).hexdigest()[:16]
    return {
        "stable_id": stable_id,
        "source_event_id": str(event.get("id") or ""),
        "title": str(event.get("title") or "Événement sans titre")[:500],
        "category": str(event.get("category") or "Autres")[:100],
        "first_seen": iso(first_seen),
        "tracked_since": iso(observed_at),
        "last_seen": iso(observed_at),
        "status": "active",
        "observation_count": 1,
        "article_count": int(event.get("article_count") or len(articles)),
        "total_articles_seen": len(articles),
        "source_count": int(event.get("source_count") or len(sources)),
        "sources": sources,
        "keywords": sorted(_event_tokens(event))[:16],
        "articles": articles[-MAX_ARTICLES_PER_EVENT:],
        "snapshots": [_snapshot(event, observed_at, articles, sources)],
    }


def _update_record(previous: dict, event: dict, observed_at: datetime) -> dict:
    record = dict(previous)
    old_articles = [
        item for item in record.get("articles", [])
        if isinstance(item, dict) and canonical_url(item.get("link"))
    ]
    old_by_link = {canonical_url(item.get("link")): item for item in old_articles}
    current_articles = _article_refs(event)
    new_articles = [item for item in current_articles if item["link"] not in old_by_link]
    merged = dict(old_by_link)
    merged.update({item["link"]: item for item in current_articles})
    merged_articles = list(merged.values())[-MAX_ARTICLES_PER_EVENT:]

    old_sources = {str(item) for item in record.get("sources", []) if item}
    current_sources = {str(item) for item in event.get("sources", []) if item}
    new_sources = sorted(current_sources - old_sources)
    all_sources = sorted(old_sources | current_sources)
    old_title = str(record.get("title") or "")
    new_title = str(event.get("title") or old_title)
    snapshots = list(record.get("snapshots", []))
    last_snapshot = parse_datetime(snapshots[-1].get("observed_at")) if snapshots and isinstance(snapshots[-1], dict) else None
    current_count = int(event.get("article_count") or len(current_articles))
    old_count = int(record.get("article_count") or 0)
    returned_from_dormancy = record.get("status") != "active"
    meaningful_change = bool(
        new_articles or new_sources or (new_title and new_title != old_title)
        or current_count != old_count or returned_from_dormancy
    )
    daily_checkpoint = not last_snapshot or observed_at - last_snapshot >= timedelta(hours=24)
    record.update({
        "source_event_id": str(event.get("id") or record.get("source_event_id") or ""),
        "title": (new_title or "Événement sans titre")[:500],
        "category": str(event.get("category") or record.get("category") or "Autres")[:100],
        "status": "active",
        "article_count": current_count,
        "total_articles_seen": int(record.get("total_articles_seen") or len(old_by_link)) + len(new_articles),
        "source_count": len(all_sources),
        "sources": all_sources,
        "keywords": sorted(_event_tokens(event) | set(record.get("keywords", [])))[:20],
        "articles": merged_articles,
    })
    if meaningful_change or daily_checkpoint:
        record["last_seen"] = iso(observed_at)
        record["observation_count"] = int(record.get("observation_count") or 0) + 1
        snapshots.append(_snapshot(event, observed_at, new_articles, new_sources))
    record["snapshots"] = snapshots[-MAX_SNAPSHOTS_PER_EVENT:]
    return record


def update_memory(events_payload: dict, previous: dict | None = None,
                  now: datetime | None = None) -> dict:
    if not isinstance(events_payload, dict) or not isinstance(events_payload.get("events"), list):
        raise ValueError("Format events.json invalide : le champ events doit être une liste.")
    if previous is None:
        previous = {}
    if previous and (
        previous.get("schema_version") != SCHEMA_VERSION
        or not isinstance(previous.get("events"), list)
    ):
        raise ValueError("Format event_history.json invalide : mémoire existante non modifiée.")

    generated = parse_datetime(events_payload.get("generated_at"))
    observed_at = generated or (now or datetime.now(timezone.utc))
    current_records = [item for item in previous.get("events", []) if isinstance(item, dict)]
    used: set[str] = set()
    updated: list[dict] = []

    for event in events_payload["events"]:
        if not isinstance(event, dict) or _is_restricted_event(event):
            continue
        match = _find_match(event, current_records, used, observed_at)
        if match:
            stable_id = str(match["stable_id"])
            used.add(stable_id)
            updated.append(_update_record(match, event, observed_at))
        else:
            updated.append(_new_record(event, observed_at))

    retained = []
    for record in current_records:
        stable_id = str(record.get("stable_id") or "")
        if stable_id in used:
            continue
        last_seen = parse_datetime(record.get("last_seen"))
        if not last_seen or observed_at - last_seen > timedelta(days=RETENTION_DAYS):
            continue
        item = dict(record)
        item["status"] = "dormant"
        retained.append(item)

    all_records = updated + retained
    all_records.sort(key=lambda item: (
        item.get("status") == "active",
        str(item.get("last_seen") or ""),
    ), reverse=True)
    all_records = all_records[:MAX_EVENTS]

    active_count = sum(item.get("status") == "active" for item in all_records)
    dormant_count = len(all_records) - active_count
    has_changed = all_records != current_records
    previous_updated = previous.get("updated_at") if isinstance(previous, dict) else None
    previous_source_time = previous.get("source_generated_at") if isinstance(previous, dict) else None
    current_time = now or datetime.now(timezone.utc)
    return {
        "schema_version": SCHEMA_VERSION,
        "updated_at": iso(current_time) if has_changed or not previous_updated else previous_updated,
        "source_generated_at": iso(observed_at) if has_changed or not previous_source_time else previous_source_time,
        "active_count": active_count,
        "dormant_count": dormant_count,
        "total_events": len(all_records),
        "retention_days": RETENTION_DAYS,
        "matching_policy": "URL commune ou rapprochement lexical fort, non ambigu et limité dans le temps.",
        "events": all_records,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Met à jour la mémoire documentaire NEXUS.")
    parser.add_argument("--input", default="events.json")
    parser.add_argument("--history", default="event_history.json")
    args = parser.parse_args()
    input_path, history_path = Path(args.input), Path(args.history)
    try:
        events_payload = json.loads(input_path.read_text(encoding="utf-8"))
        previous = json.loads(history_path.read_text(encoding="utf-8")) if history_path.exists() else None
        updated = update_memory(events_payload, previous)
        temp_path = history_path.with_suffix(history_path.suffix + ".tmp")
        temp_path.write_text(json.dumps(updated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temp_path.replace(history_path)
    except (OSError, json.JSONDecodeError, ValueError) as error:
        print(f"ERREUR MÉMOIRE NEXUS : {error}", file=sys.stderr)
        return 1
    print(
        "Mémoire documentaire : "
        f"{updated['active_count']} actif(s), {updated['dormant_count']} en veille, "
        f"{updated['total_events']} conservé(s)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
