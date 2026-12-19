import unittest
from datetime import datetime, timezone

from event_memory import update_memory


NOW = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)


def payload(events, generated="2026-12-19T12:00:00+00:00"):
    return {"generated_at": generated, "events": events}


def event(event_id, title, links, sources=None, category="France", keywords=None):
    sources = sources or ["Le Monde", "Libération"]
    return {
        "id": event_id,
        "title": title,
        "category": category,
        "first_seen": "2026-12-19T10:00:00+00:00",
        "last_updated": "2026-12-19T11:30:00+00:00",
        "article_count": len(links),
        "source_count": len(sources),
        "sources": sources,
        "keywords": keywords or [],
        "articles": [
            {"title": title, "source": sources[i % len(sources)], "date": "2026-12-19T11:00:00+00:00", "link": link}
            for i, link in enumerate(links)
        ],
    }


class EventMemoryTests(unittest.TestCase):
    def test_creates_first_stable_record(self):
        result = update_memory(payload([event("id-1", "Incendie industriel à Molsheim", ["https://example.com/a"])]), now=NOW)
        self.assertEqual(result["active_count"], 1)
        record = result["events"][0]
        self.assertTrue(record["stable_id"].startswith("event-"))
        self.assertEqual(record["status"], "active")
        self.assertEqual(len(record["snapshots"]), 1)

    def test_shared_url_keeps_stable_identity_and_records_new_source(self):
        first = update_memory(payload([event("id-1", "Incendie industriel à Molsheim", ["https://example.com/a"])]), now=NOW)
        stable_id = first["events"][0]["stable_id"]
        second_time = datetime(2026, 12, 19, 13, 0, tzinfo=timezone.utc)
        second = update_memory(
            payload([event("id-2", "Incendie à Molsheim : le site industriel reste surveillé", [
                "https://example.com/a?utm_source=rss", "https://example.net/b"
            ], sources=["Le Monde", "France Info"], category="France")], "2026-12-19T13:00:00+00:00"),
            first,
            now=second_time,
        )
        record = second["events"][0]
        self.assertEqual(record["stable_id"], stable_id)
        self.assertEqual(record["total_articles_seen"], 2)
        self.assertEqual(record["source_count"], 3)
        self.assertEqual(len(record["snapshots"]), 2)

    def test_conservative_title_match_can_follow_reworded_update(self):
        first_event = event(
            "id-1", "Incendie industriel Molsheim usine chimique Alsace",
            ["https://example.com/a"], keywords=["incendie", "industriel", "Molsheim", "Alsace"],
        )
        first = update_memory(payload([first_event]), now=NOW)
        second_event = event(
            "id-2", "Molsheim : l'incendie sur le site industriel en Alsace maîtrisé",
            ["https://different.example/b"], keywords=["incendie", "industriel", "Molsheim", "Alsace"],
        )
        second = update_memory(
            payload([second_event], "2026-12-19T14:00:00+00:00"),
            first,
            now=datetime(2026, 12, 19, 14, 0, tzinfo=timezone.utc),
        )
        self.assertEqual(second["events"][0]["stable_id"], first["events"][0]["stable_id"])

    def test_ambiguous_match_creates_new_record_instead_of_merging(self):
        base_event = event("id-1", "Incendie industriel Molsheim usine chimique Alsace", ["https://example.com/a"])
        first = update_memory(payload([base_event]), now=NOW)
        duplicate = dict(first["events"][0])
        duplicate["stable_id"] = "event-second"
        first["events"].append(duplicate)
        current = event("id-2", "Incendie industriel Molsheim usine chimique Alsace", ["https://example.com/a"])
        result = update_memory(payload([current], "2026-12-19T13:00:00+00:00"), first,
                               now=datetime(2026, 12, 19, 13, 0, tzinfo=timezone.utc))
        active = [item for item in result["events"] if item["status"] == "active"]
        self.assertEqual(len(active), 1)
        self.assertNotEqual(active[0]["stable_id"], "event-second")
        self.assertNotEqual(active[0]["stable_id"], first["events"][0]["stable_id"])

    def test_repeated_poll_does_not_duplicate_snapshots(self):
        first = update_memory(payload([event("id-1", "Incendie industriel à Molsheim", ["https://example.com/a"])]), now=NOW)
        second = update_memory(
            payload([event("id-1", "Incendie industriel à Molsheim", ["https://example.com/a"])], "2026-12-19T12:15:00+00:00"),
            first,
            now=datetime(2026, 12, 19, 12, 15, tzinfo=timezone.utc),
        )
        self.assertEqual(len(second["events"][0]["snapshots"]), 1)
        self.assertEqual(second["events"][0]["observation_count"], 1)
        self.assertEqual(second["updated_at"], first["updated_at"])

    def test_missing_event_becomes_dormant_and_is_retained(self):
        first = update_memory(payload([event("id-1", "Incendie industriel à Molsheim", ["https://example.com/a"])]), now=NOW)
        second = update_memory(payload([], "2026-12-20T12:00:00+00:00"), first,
                               now=datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc))
        self.assertEqual(second["dormant_count"], 1)
        self.assertEqual(second["events"][0]["status"], "dormant")

    def test_restricted_topics_are_not_added_to_documentary_memory(self):
        restricted = event("id-x", "A prediction market story involving betting", ["https://example.com/x"])
        result = update_memory(payload([restricted]), now=NOW)
        self.assertEqual(result["total_events"], 0)

    def test_invalid_existing_memory_is_rejected(self):
        with self.assertRaises(ValueError):
            update_memory(payload([]), {"schema_version": 99, "events": []}, now=NOW)


if __name__ == "__main__":
    unittest.main()
