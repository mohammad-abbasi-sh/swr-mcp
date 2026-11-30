"""Offline tests — parse the recorded SWR fixtures only,
no network.

Run:  pytest tests/test_domain.py -v
"""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from swr_mcp import domain as dom

FIX = pathlib.Path(__file__).resolve().parent / "fixtures"


def _read(name: str) -> str:
    return (FIX / name).read_text(encoding="utf-8")


class TestParseRss(unittest.TestCase):
    def setUp(self):
        self.feed = dom.parse_rss(_read("feed.xml"))
        self.items = self.feed["items"]

    def test_feed_shape(self):
        # 55 items in the XML; 9 link off-site (swr3.de, YouTube,
        # ARD Mediathek/Audiothek, swr-vote.de) and are dropped.
        self.assertEqual(self.feed["count"], 46)
        self.assertEqual(len(self.items), 46)
        self.assertEqual(self.feed["feed_title"], "Südwestrundfunk | SWR.de")

    def test_first_item_fields(self):
        first = self.items[0]
        self.assertEqual(
            first["title"],
            "Höhere Grundsteuer: Wohnen wird für viele in RLP erneut teurer",
        )
        self.assertTrue(first["link"].startswith("https://www.swr.de/swraktuell/"))
        self.assertTrue(first["description"].startswith(
            "Mieter und Hausbesitzer aufgepasst"
        ))
        self.assertTrue(first["published"].endswith("+00:00"))
        self.assertEqual(first["region"], "Rheinland-Pfalz")
        self.assertIn("Rheinland-Pfalz", first["topics"])
        self.assertIn("Grundsteuer", first["topics"])
        self.assertTrue((first["image_url"] or "").startswith(
            "https://images.swr.de/image/"
        ))

    def test_no_offsite_links(self):
        self.assertTrue(all(
            i["link"].startswith("https://www.swr.de/")
            for i in self.items
        ))

    def test_no_author_in_feed(self):
        # The feed carries no dc:creator — the author comes from
        # the article page's byline only.
        self.assertTrue(all("author" not in i for i in self.items))

    def test_canonical_link_strips_tracking_params(self):
        # One feed link carries ?cfd=... — it must not survive.
        self.assertTrue(all("?" not in i["link"] for i in self.items))

    def test_items_without_categories_have_empty_topics(self):
        # 6 of the 46 onsite items carry no <category> at all.
        bare = [i for i in self.items if not i["topics"]]
        self.assertEqual(len(bare), 6)
        self.assertTrue(all(i["region"] == "" for i in bare))

    def test_dedupe_sort_newest_first(self):
        merged = dom.dedupe_sort(self.items * 2)
        self.assertEqual(len(merged), 46)
        pubs = [i["published"] for i in merged]
        self.assertEqual(pubs, sorted(pubs, reverse=True))

    def test_invalid_xml(self):
        with self.assertRaises(ValueError):
            dom.parse_rss("<not xml")
        with self.assertRaises(ValueError):
            dom.parse_rss("<html><body>not a feed</body></html>")


class TestOtherFeeds(unittest.TestCase):
    def test_aktuell_feed(self):
        feed = dom.parse_rss(_read("feed-aktuell.xml"))
        # 58 items in the XML; 13 link off-site.
        self.assertEqual(feed["count"], 45)
        self.assertEqual(feed["feed_title"], "SWR Aktuell")
        self.assertTrue(all(
            i["link"].startswith("https://www.swr.de/")
            for i in feed["items"]
        ))

    def test_region_feed_bw(self):
        feed = dom.parse_rss(_read("feed-region-bw.xml"))
        # 77 items in the XML; 15 link off-site.
        self.assertEqual(feed["count"], 62)
        self.assertEqual(feed["feed_title"], "SWR Aktuell Baden-Württemberg")
        self.assertTrue(all(
            i["link"].startswith("https://www.swr.de/")
            for i in feed["items"]
        ))


class TestSearchAndFilters(unittest.TestCase):
    def setUp(self):
        self.items = dom.dedupe_sort(
            dom.parse_rss(_read("feed.xml"))["items"]
        )

    def test_search_title(self):
        found = dom.search_items(self.items, "Grundsteuer")
        self.assertEqual(len(found), 1)
        self.assertIn("Grundsteuer", found[0]["title"])

    def test_search_topic(self):
        found = dom.search_items(self.items, "Baden-Württemberg")
        self.assertGreaterEqual(len(found), 1)

    def test_search_empty_query(self):
        with self.assertRaises(ValueError):
            dom.search_items(self.items, "   ")

    def test_search_no_hits(self):
        self.assertEqual(dom.search_items(self.items, "zzqqxx-no-such-word"), [])

    def test_by_topic(self):
        rlp = dom.items_by_topic(self.items, "Rheinland-Pfalz")
        self.assertEqual(len(rlp), 11)
        self.assertTrue(all("rheinland-pfalz" in [t.casefold() for t in i["topics"]]
                            for i in rlp))
        # Case-insensitive.
        self.assertEqual(
            len(dom.items_by_topic(self.items, "rheinland-pfalz")), len(rlp)
        )

    def test_by_topic_empty(self):
        with self.assertRaises(ValueError):
            dom.items_by_topic(self.items, " ")

    def test_topics_with_counts(self):
        topics = dom.topics_with_counts(self.items)
        self.assertGreaterEqual(len(topics), 10)
        self.assertEqual(topics[0]["count"], 27)
        self.assertIn(topics[0]["topic"], ("Deutschland", "Europa", "Welt"))
        counts = [t["count"] for t in topics]
        self.assertEqual(counts, sorted(counts, reverse=True))
        self.assertEqual(sum(counts), 509)

    def test_validate_limit(self):
        self.assertEqual(dom.validate_limit(1), 1)
        self.assertEqual(dom.validate_limit(60), 60)
        with self.assertRaises(ValueError):
            dom.validate_limit(0)
        with self.assertRaises(ValueError):
            dom.validate_limit(61)

    def test_validate_region(self):
        self.assertEqual(
            dom.validate_region("Baden-Wuerttemberg"), "baden-wuerttemberg"
        )
        self.assertEqual(
            dom.validate_region("rheinland-pfalz"), "rheinland-pfalz"
        )
        with self.assertRaises(ValueError):
            dom.validate_region("berlin")
        with self.assertRaises(ValueError):
            dom.validate_region(" ")


class TestParseArticle(unittest.TestCase):
    def test_rlp_news_article(self):
        art = dom.parse_article(
            _read("article-rlp.html"),
            "https://www.swr.de/swraktuell/rheinland-pfalz/wohnen-wird-"
            "fuer-viele-in-rlp-erneut-teurer-hoehere-grundsteuer-100.html",
        )
        self.assertEqual(
            art["title"],
            "Höhere Grundsteuer: Wohnen wird für viele in RLP erneut teurer",
        )
        self.assertEqual(
            art["subheading"], "Reform der Finanzierung von Städten und Gemeinden"
        )
        self.assertEqual(art["author"], "Gernot Ludwig")
        self.assertEqual(art["published"], "2026-11-30T05:01:11+01:00")
        self.assertEqual(art["kind"], "article")
        self.assertFalse(art["teaser_only"])
        self.assertEqual(art["word_count"], 408)
        # The Google-preferred-source promo must NOT leak into the body.
        self.assertNotIn("Wenn Sie bei Google", art["body"])
        self.assertNotIn("Wenn Sie SWR Aktuell", art["body"])
        # The related-article teaser sits outside detail-body.
        self.assertNotIn("Marktcheck SWR", art["body"])
        self.assertIn("Kommunalfinanzierung", art["body"])
        self.assertTrue(art["body"].startswith(
            "Hintergrund ist eine Reform der Kommunalfinanzierung"
        ))

    def test_stuttgart_article_two_authors(self):
        art = dom.parse_article(
            _read("article-stuttgart.html"),
            "https://www.swr.de/swraktuell/baden-wuerttemberg/stuttgart/"
            "mercedes-abfindungsprogramm-geht-in-neue-runde-100.html",
        )
        self.assertEqual(
            art["title"],
            "Abfindung bei Mercedes-Benz: 100.000 Euro und mehr sind "
            "drin - aber nicht für alle",
        )
        self.assertEqual(art["author"], "Geli Hensolt, Christian Spöcker")
        self.assertEqual(art["subheading"], "Doppelte Freiwilligkeit")
        self.assertEqual(art["word_count"], 299)
        # The related-audio teaser must NOT leak into the body.
        self.assertNotIn("Expertin im Interview", art["body"])
        self.assertIn("Mercedes-Benz", art["body"])

    def test_video_page(self):
        art = dom.parse_article(
            _read("article-video.html"),
            "https://www.swr.de/video/sendungen-a-z/kaffee-oder-tee/"
            "was-bedeuten-unsere-traeume-100.html",
        )
        self.assertEqual(art["title"], "Was bedeuten unsere Träume?")
        self.assertEqual(art["kind"], "video")
        self.assertEqual(art["author"], "")
        self.assertEqual(art["word_count"], 30)

    def test_no_article_body(self):
        with self.assertRaises(ValueError):
            dom.parse_article("<html><body><p>no article here</p></body></html>")


if __name__ == "__main__":
    unittest.main()
