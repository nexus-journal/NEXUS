import unittest
from datetime import datetime, timezone, timedelta

import update_news


class CollectorFreshnessTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc)

    def test_recent_article_is_kept(self):
        ok, reason = update_news.is_recent_article({"date": "Fri, 18 Dec 2026 10:00:00 GMT"}, self.now)
        self.assertTrue(ok, reason)

    def test_article_older_than_retention_is_rejected(self):
        old = self.now - timedelta(days=15)
        ok, reason = update_news.is_recent_article({"date": old.isoformat()}, self.now)
        self.assertFalse(ok)
        self.assertEqual(reason, "article trop ancien")

    def test_invalid_date_is_rejected(self):
        ok, reason = update_news.is_recent_article({"date": "unknown date"}, self.now)
        self.assertFalse(ok)
        self.assertEqual(reason, "date absente ou illisible")

    def test_unreasonable_future_date_is_rejected(self):
        future = self.now + timedelta(days=3)
        ok, reason = update_news.is_recent_article({"date": future.isoformat()}, self.now)
        self.assertFalse(ok)
        self.assertEqual(reason, "date située anormalement dans le futur")

    def test_tracking_query_is_ignored_for_duplicate_identity(self):
        first = "https://www.example.com/story?id=12&utm_source=rss#comments"
        second = "https://example.com/story?id=12&utm_medium=feed"
        self.assertEqual(update_news.canonical_link(first), update_news.canonical_link(second))

    def test_original_title_is_not_shortened_by_description_limit(self):
        title = "Titre très long " + ("information " * 70)
        self.assertEqual(update_news.translate_text(title, "France 24", None), title.strip())
        self.assertGreater(len(update_news.translate_text(title, "France 24", None)), 450)


class SourceStatusTests(unittest.TestCase):
    def test_failed_feed_is_reported_without_error_details(self):
        status = update_news.source_status(("France", "Alpha", "https://a.example/rss"), [], "HTTP 500")
        self.assertEqual(status, {"source": "Alpha", "category": "France", "ok": False, "items": 0})


if __name__ == "__main__":
    unittest.main(verbosity=2)
