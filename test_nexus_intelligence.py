import unittest
from datetime import timedelta

from nexus_intelligence import (
    DEFAULT_THRESHOLD, analyze_payload, parse_date, score_pair, prepare_articles, build_idf,
    tokens, cluster_articles,
)


def article(title, source, date="Fri, 18 Dec 2026 10:00:00 GMT", description="", category="Monde", link=None):
    return {
        "title": title,
        "originalTitle": title,
        "description": description,
        "originalDescription": description,
        "source": source,
        "category": category,
        "date": date,
        "link": link or f"https://{source.lower().replace(' ', '')}.example/{abs(hash(title))}",
    }


class IntelligenceTests(unittest.TestCase):
    def test_date_parser_handles_rss_and_iso(self):
        self.assertIsNotNone(parse_date("Fri, 18 Dec 2026 10:00:00 GMT"))
        self.assertIsNotNone(parse_date("2026-12-18T10:00:00+01:00"))
        self.assertIsNone(parse_date("date inconnue"))

    def test_same_event_with_different_headlines_is_grouped(self):
        payload = {"articles": [
            article("L'UE inflige une amende record à TikTok pour sa conception addictive", "The Guardian",
                    description="La Commission européenne sanctionne TikTok pour ses mécanismes de conception et demande des changements."),
            article("TikTok condamné à une amende record par l'Union européenne", "Sky News",
                    description="L'Union européenne impose une sanction financière à TikTok et exige une modification de ses fonctionnalités."),
        ]}
        events, report = analyze_payload(payload)
        self.assertEqual(len(events["events"]), 1)
        self.assertEqual(events["events"][0]["source_count"], 2)
        self.assertEqual(report["grouped_article_count"], 2)
        self.assertIn(events["events"][0]["match_label"], {"Signal textuel fort", "Signal textuel modéré", "À vérifier"})

    def test_unrelated_articles_are_not_grouped(self):
        payload = {"articles": [
            article("L'OM jouera ses matchs de Ligue Europa à huis clos", "Le Figaro",
                    description="L'UEFA a annoncé une sanction contre le club marseillais.", category="France"),
            article("Une nouvelle étude sur les émissions des centres de données", "The Guardian",
                    description="Les centrales au gaz pourraient augmenter les émissions liées aux infrastructures informatiques.", category="Environnement"),
        ]}
        events, report = analyze_payload(payload)
        self.assertEqual(events["events"], [])
        self.assertEqual(report["unmatched_article_count"], 2)

    def test_same_generic_topic_but_different_entities_not_joined(self):
        payload = {"articles": [
            article("Gabriel Attal évoque le soutien de Poutine à Marine Le Pen", "Le Figaro",
                    description="La présidentielle française et la guerre en Ukraine sont évoquées.", category="France"),
            article("Le pont de Crimée visé par une nouvelle frappe ukrainienne", "BBC News",
                    description="Les autorités russes signalent des perturbations du trafic ferroviaire.", category="Monde"),
        ]}
        events, _ = analyze_payload(payload)
        self.assertEqual(events["events"], [])

    def test_old_articles_outside_window_are_not_joined(self):
        payload = {"articles": [
            article("Le projet de loi sur l'environnement est adopté", "Media A", "Fri, 18 Dec 2026 10:00:00 GMT"),
            article("Le projet de loi sur l'environnement est adopté", "Media B", "Fri, 11 Dec 2026 10:00:00 GMT"),
        ]}
        events, _ = analyze_payload(payload, window_hours=96)
        self.assertEqual(events["events"], [])

    def test_same_source_items_do_not_create_cross_media_dossier(self):
        payload = {"articles": [
            article("La meilleure série sur la technologie et la science", "WIRED"),
            article("Les meilleurs livres sur la technologie et la science", "WIRED"),
        ]}
        events, _ = analyze_payload(payload)
        self.assertEqual(events["events"], [])

    def test_tracking_query_duplicate_is_removed(self):
        same = "https://example.com/article?utm_source=feed&id=7#comments"
        payload = {"articles": [
            article("Un titre d'actualité suffisamment précis", "Media A", link=same),
            article("Un titre d'actualité suffisamment précis", "Media B", link="https://www.example.com/article?id=7&utm_medium=rss"),
        ]}
        events, report = analyze_payload(payload)
        self.assertEqual(report["valid_unique_article_count"], 1)
        self.assertEqual(report["duplicate_or_invalid_article_count"], 1)

    def test_translated_title_is_preferred_but_original_is_preserved(self):
        payload = {"articles": [
            {**article("Traduction française", "Media A"), "originalTitle": "Original title about the ESA mission"},
        ]}
        prepared = prepare_articles(payload["articles"])
        self.assertEqual(prepared[0]["title"], "Traduction française")
        self.assertEqual(prepared[0]["raw"]["originalTitle"], "Original title about the ESA mission")

    def test_current_feed_level_paraphrases_group_at_calibrated_threshold(self):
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

    def test_real_feed_headline_examples_form_four_cross_media_events(self):
        raw = [
            {"title":"Ligue Europa : l'OM jouera tous ses matchs au Vélodrome à huis clos","link":"https://www.lefigaro.fr/a","date":"Fri, 18 Dec 2026 15:25:17 +0100","description":"L’UEFA a annoncé, ce vendredi, que l’Olympique de Marseille disputera désormais toutes ses rencontres au Vélodrome à huis clos en Ligue Europa.","source":"Le Figaro","category":"France"},
            {"title":"L'OM condamné à jouer à huis clos tous ses matchs de Ligue Europa à domicile cette saison, après les violents affrontements contre le Levski Sofia","link":"https://www.franceinfo.fr/b","date":"Fri, 18 Dec 2026 15:07:29 +0100","description":"L'UEFA a annoncé la sanction, vendredi, trois semaines après les incidents qui ont eu lieu au Vélodrome.","source":"franceinfo","category":"France"},
            {"title":"EN DIRECT – Présidentielle 2027 : Bernard Cazeneuve va «aider» Raphaël Glucksmann","link":"https://www.liberation.fr/a","date":"Fri, 18 Dec 2026 13:16:12 +0000","description":"L’ancien Premier ministre a annoncé son soutien au candidat social-démocrate ce vendredi 18 décembre à l’occasion d’une conférence de presse commune à Paris.","source":"Libération","category":"France"},
            {"title":"EN DIRECT, présidentielle 2027 : Bernard Cazeneuve annonce officiellement son soutien à Raphaël Glucksmann et appelle à un « large rassemblement »","link":"https://www.lemonde.fr/b","date":"Fri, 18 Dec 2026 13:14:37 +0100","description":"« J’ai dit que j’aiderai et je suis là pour vous aider », a assumé l’ancien premier ministre lors d’une conférence de presse commune avec le candidat à la présidentielle.","source":"Le Monde","category":"France"},
            {"title":"TikTok frappe avec un record de 1,9 milliard d'euros d'amende UE sur l'impact de l'application «slot machine-like»","link":"https://www.theguardian.com/a","date":"Thu, 17 Dec 2026 13:16:11 GMT","description":"La Commission européenne ordonne à la société chinoise de médias sociaux de changer de conception addictive afin de protéger les utilisateurs. TikTok a été condamné à une amende de 1,91 milliard d'euros.","source":"The Guardian","category":"Technologie"},
            {"title":"TikTok condamné à une amende record de 1,6 milliard de livres sterling par l'UE","link":"https://news.sky.com/b","date":"Thu, 17 Dec 2026 00:01:00 +0000","description":"TikTok a été condamné à une amende record de 1,6 milliard de livres sterling (1,9 milliard d'euros) par l'Union européenne.","source":"Sky News","category":"Technologie"},
            {"title":"L'Ukraine frappe le pont russe à la Crimée, un fonctionnaire installé à Moscou dit","link":"https://www.bbc.co.uk/a","date":"Fri, 18 Dec 2026 14:08:20 GMT","description":"Les services ferroviaires ont été temporairement suspendus à la suite des grèves, mais l'ampleur des dommages n'est pas claire.","source":"BBC News","category":"Monde"},
            {"title":"Ukraine: le pont de Crimée de nouveau attaqué, une frappe fait trois morts à Louhansk selon Moscou","link":"https://www.rfi.fr/b","date":"Fri, 18 Dec 2026 07:37:01 GMT","description":"Le pont reliant la Russie à la péninsule de Crimée annexée par Moscou en 2014 a de nouveau été pris pour cible par une attaque ukrainienne, a annoncé vendredi le chef des autorités locales nommé par Moscou.","source":"RFI","category":"Monde"},
        ]
        events, report = analyze_payload({"articles": raw})
        self.assertEqual(report["event_count"], 4)
        self.assertEqual(report["grouped_article_count"], 8)
        self.assertTrue(all(event["source_count"] == 2 for event in events["events"]))

    def test_generic_image_roundups_do_not_group(self):
        payload = {"articles": [
            article("2026 en images", "The New York Times", description="Les images marquantes de l'année 2026.", category="Monde"),
            article("Les 11 plus incroyables images de la nature de 2026", "Scientific American",
                    description="Une sélection de photographies de la nature publiées pendant l'année.", category="Sciences"),
        ]}
        events, _ = analyze_payload(payload)
        self.assertEqual(events["events"], [])

    def test_year_only_is_not_a_shared_anchor(self):
        self.assertNotIn("2026", tokens("Les événements de 2026 en images"))
        self.assertNotIn("images", tokens("Les événements de 2026 en images"))

    def test_cross_media_clusters_need_two_sources(self):
        payload = {"articles": [
            article("Le studio confirme la suite du jeu 007 First Light", "BBC News",
                    description="IO Interactive confirme une suite au jeu 007 First Light."),
            article("007 First Light aura une suite, annonce IO Interactive", "The Verge",
                    description="Le studio IO Interactive travaille sur la suite du jeu James Bond 007 First Light."),
        ]}
        events, _ = analyze_payload(payload)
        self.assertEqual(len(events["events"]), 1)
        self.assertEqual(events["events"][0]["source_count"], 2)

    def test_pair_score_rejects_generic_image_overlap(self):
        prepared = prepare_articles([
            article("2026 en images", "Media A", description="Les images marquantes de l'année 2026."),
            article("Les images de la nature en 2026", "Media B", description="Une sélection de photographies de la nature de l'année."),
        ])
        pair = score_pair(prepared[0], prepared[1], build_idf(prepared))
        self.assertIsNone(pair)

    def test_event_includes_non_probability_match_cues(self):
        payload = {"articles": [
            article("TikTok condamné à une amende record par l'Union européenne", "Media A",
                    description="La Commission européenne sanctionne TikTok pour sa conception addictive."),
            article("L'Union européenne inflige une amende à TikTok", "Media B",
                    description="TikTok reçoit une sanction de la Commission européenne concernant sa conception."),
        ]}
        events, _ = analyze_payload(payload)
        self.assertEqual(len(events["events"]), 1)
        self.assertIn("match_score", events["events"][0])
        self.assertIn("match_floor", events["events"][0])
        self.assertIn("match_label", events["events"][0])
        self.assertNotIn("probability", events["events"][0])

    def test_empty_or_malformed_payload_fails_clearly(self):
        events, report = analyze_payload({"articles": []})
        self.assertEqual(events["event_count"], 0)
        self.assertEqual(report["valid_unique_article_count"], 0)

    def test_invalid_articles_are_skipped(self):
        events, report = analyze_payload({"articles": [None, {}, article("Titre valide assez précis", "Media A")]})
        self.assertEqual(report["valid_unique_article_count"], 1)
        self.assertEqual(events["event_count"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)


# Cas tirés de vrais flux : le regroupement doit survivre aux variantes de mots
# et aux traductions automatiques divergentes.
from nexus_intelligence import merge_clusters, prepare_articles, build_idf, tokens


def test_word_variants_share_one_form():
    assert tokens("cessez-le-feu") == tokens("trêve") == tokens("ceasefire")
    assert tokens("Ukrainiens russes drones") == tokens("Ukraine Russie drone")


def test_original_wording_rescues_divergent_translations():
    first = article("Meta commande d'arrêter de vendre des lunettes intelligentes aux Pays-Bas", "Alpha",
                    "2026-12-24T10:00:00Z", "Décision rendue à Amsterdam.", link="https://a.example/1")
    second = article("Le tribunal néerlandais interdit la vente de Meta smart lunches", "Beta",
                     "2026-12-24T11:00:00Z", "Préoccupation sur la confidentialité.", link="https://b.example/1")
    first.update(originalTitle="Meta ordered to stop selling smart glasses in the Netherlands",
                 originalDescription="A Dutch court ruled the glasses breach privacy law.")
    second.update(originalTitle="Dutch court bans sale of Meta smart glasses over privacy concerns",
                  originalDescription="The Netherlands ruling orders Meta to stop selling the glasses.")
    events, _ = analyze_payload({"articles": [first, second]})
    assert len(events["events"]) == 1
    assert events["events"][0]["articles"][0]["title"]


def test_two_groups_are_not_merged_through_a_single_bridge():
    titles = ["Roblox versera 75 millions pour la sécurité des enfants",
              "Roblox paiera 75 millions pour la sécurité des enfants",
              "Lisieux : un homme en détention après une agression raciste",
              "Agression raciste à Lisieux : un homme placé en détention"]
    items = prepare_articles([article(t, f"S{i}", "2026-12-24T10:00:00Z", link=f"https://s{i}.example/x")
                              for i, t in enumerate(titles)])
    merged = merge_clusters([[0, 1], [2, 3]], items, build_idf(items), 96, 0.265)
    assert sorted(map(sorted, merged)) == [[0, 1], [2, 3]]
