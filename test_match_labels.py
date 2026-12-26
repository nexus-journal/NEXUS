import unittest
from datetime import datetime, timezone
from unittest import mock

import nexus_intelligence as ni


def article(name, terms):
    return {"title": name, "category": "Monde", "source": name, "identity": name, "link": name, "raw": {},
            "date": datetime(2026, 12, 26, tzinfo=timezone.utc), "title_tokens": set(terms), "description_tokens": set()}


def label(members, scores):
    pair = lambda a, b, idf, *args: {"score": scores[frozenset((a["title"], b["title"]))]}
    with mock.patch.object(ni, "score_pair", pair):
        return ni.make_event(list(range(len(members))), members, {})["match_label"]


# A-B and C-D are close, the other pairs are weak.
SCORES = {frozenset(p): 0.25 for p in ("AC", "AD", "BC", "BD")}
SCORES.update({frozenset("AB"): 0.6, frozenset("CD"): 0.6})


class MatchLabelTests(unittest.TestCase):
    def test_common_core_uses_closest_counterpart(self):
        members = [article(n, {"russie", "kiev", n * 5}) for n in "ABCD"]
        self.assertEqual(label(members, SCORES), "Signal textuel fort")

    def test_two_subjects_without_core_stay_uncertain(self):
        members = [article("A", {"russie", "kiev"}), article("B", {"russie", "kiev"}),
                   article("C", {"tchad", "boko"}), article("D", {"tchad", "boko"})]
        self.assertEqual(label(members, SCORES), "À vérifier")

    def test_weak_pair_stays_uncertain(self):
        members = [article(n, {"russie", "kiev"}) for n in "AC"]
        self.assertEqual(label(members, SCORES), "À vérifier")


if __name__ == "__main__":
    unittest.main()
