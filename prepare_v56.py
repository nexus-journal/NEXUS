#!/usr/bin/env python3
"""Apply the NEXUS V5.6 cross-media calibration patch safely and idempotently."""
from __future__ import annotations

from pathlib import Path
import sys

ENGINE_PATH = Path("nexus_intelligence.py")
TEST_PATH = Path("test_nexus_intelligence.py")
OLD_THRESHOLD = "DEFAULT_THRESHOLD = 0.34"
NEW_THRESHOLD = "DEFAULT_THRESHOLD = 0.265"
REGRESSION_NAME = "test_current_feed_level_paraphrases_group_at_calibrated_threshold"
OLD_IMPORT = """from nexus_intelligence import (
    analyze_payload, parse_date, score_pair, prepare_articles, build_idf,
    tokens, cluster_articles,
)"""
NEW_IMPORT = """from nexus_intelligence import (
    DEFAULT_THRESHOLD, analyze_payload, parse_date, score_pair, prepare_articles, build_idf,
    tokens, cluster_articles,
)"""
INSERT_BEFORE = "    def test_real_feed_headline_examples_form_four_cross_media_events(self):"
REGRESSION_TEST = '''    def test_current_feed_level_paraphrases_group_at_calibrated_threshold(self):
        payload = {"articles": [
            article(
                "Le point sur les rassemblements à Paris et en régions pour la mobilisation du 19 décembre",
                "franceinfo",
                date="Sat, 19 Dec 2026 17:14:41 +0100",
                description="La nouvelle journée de mobilisation contre la vie chère a débuté samedi. Les autorités ont mobilisé 70 000 policiers et gendarmes sur l'ensemble du territoire.",
                category="France",
                link="https://franceinfo.example/mobilisation-paris",
            ),
            article(
                "EN DIRECT – Mobilisation du 19 décembre : à Paris, «ça pète de partout, il y a plein de nasses»",
                "Libération",
                date="Sat, 19 Dec 2026 16:04:34 +0000",
                description="Redoutant un 17 octobre bis, les autorités ont interdit les manifestations dans les centres-villes. A Paris, Bordeaux ou Marseille, des cortèges sauvages tentent d’y pénétrer provoquant des affrontements avec les forces de l’ordre.",
                category="France",
                link="https://liberation.example/mobilisation-19-decembre",
            ),
        ]}
        self.assertEqual(DEFAULT_THRESHOLD, 0.265)
        events, report = analyze_payload(payload)
        self.assertEqual(report["event_count"], 1)
        self.assertEqual(report["grouped_article_count"], 2)
        self.assertEqual(events["events"][0]["source_count"], 2)

'''


def patch_engine(source: str) -> str:
    if NEW_THRESHOLD in source:
        return source
    if source.count(OLD_THRESHOLD) != 1:
        raise ValueError("Seuil NEXUS inattendu : modification refusee.")
    return source.replace(OLD_THRESHOLD, NEW_THRESHOLD, 1)


def patch_tests(source: str) -> str:
    if REGRESSION_NAME in source:
        if "DEFAULT_THRESHOLD, analyze_payload" not in source:
            raise ValueError("Le test de calibration existe sans son import : correction manuelle requise.")
        return source
    if source.count(OLD_IMPORT) != 1:
        raise ValueError("Bloc d'import du test NEXUS inattendu : modification refusee.")
    if source.count(INSERT_BEFORE) != 1:
        raise ValueError("Ancre de regression introuvable ou ambigue : test non modifie.")
    updated = source.replace(OLD_IMPORT, NEW_IMPORT, 1)
    return updated.replace(INSERT_BEFORE, REGRESSION_TEST + INSERT_BEFORE, 1)


def _atomic_write(path: Path, content: str) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(content, encoding="utf-8")
    temporary.replace(path)


def main() -> int:
    try:
        engine = ENGINE_PATH.read_text(encoding="utf-8")
        tests = TEST_PATH.read_text(encoding="utf-8")
        updated_engine = patch_engine(engine)
        updated_tests = patch_tests(tests)
        if updated_engine != engine:
            _atomic_write(ENGINE_PATH, updated_engine)
        if updated_tests != tests:
            _atomic_write(TEST_PATH, updated_tests)
    except (OSError, ValueError) as error:
        print(f"ERREUR PREPARATION V5.6 : {error}", file=sys.stderr)
        return 1
    print("NEXUS V5.6 : seuil de rapprochement calibre a 0.265.")
    print("NEXUS V5.6 : test de regression des titres reformules present.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
