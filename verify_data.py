"""Refuse de publier des fichiers de données incomplets ou incohérents."""
import json
from pathlib import Path

required = ("news.json", "events.json", "events_report.json", "event_history.json")
for name in required:
    path = Path(name)
    if not path.is_file() or path.stat().st_size == 0:
        raise SystemExit(f"Fichier absent ou vide : {name}")

def load(name):
    with Path(name).open(encoding="utf-8") as handle:
        return json.load(handle)

news = load("news.json")
events = load("events.json")
report = load("events_report.json")
memory = load("event_history.json")

if not isinstance(news.get("articles"), list) or not news["articles"]:
    raise SystemExit("news.json ne contient pas de liste d'articles valide.")
if int(news.get("count", len(news["articles"]))) != len(news["articles"]):
    raise SystemExit("Le compteur d'articles de news.json est incoherent.")
if not isinstance(events.get("events"), list):
    raise SystemExit("Format events.json invalide.")
if report.get("event_count") != len(events["events"]):
    raise SystemExit("Rapport events_report.json incoherent.")
if memory.get("schema_version") != 1 or not isinstance(memory.get("events"), list):
    raise SystemExit("Format event_history.json invalide.")

print(
    f"Validation OK : {len(news['articles'])} articles, "
    f"{len(events['events'])} dossiers, "
    f"{memory.get('total_events', 0)} dossiers en memoire."
)
