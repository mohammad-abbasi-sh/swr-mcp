"""Live tests — hit the real swr.de RSS feeds and article pages.
Cautious: few requests.

Run:  pytest tests/test_live.py -v
Skip: pytest -m "not live"  (or set SWR_SKIP_LIVE=1)
"""
import json
import os
import pathlib
import sys
import unittest

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from swr_mcp import server as srv

pytestmark = pytest.mark.live
SKIP = os.environ.get("SWR_SKIP_LIVE") == "1"


@pytest.mark.skipif(SKIP, reason="SWR_SKIP_LIVE=1")
class TestLive(unittest.TestCase):
    def test_latest_live(self):
        out = json.loads(srv.swr_latest(limit=3))
        self.assertNotIn("error", out)
        self.assertGreaterEqual(out["count"], 1)
        self.assertTrue(all(i["title"] and i["description"] for i in out["items"]))
        self.assertTrue(all(
            i["link"].startswith("https://www.swr.de/") for i in out["items"]
        ))
        print(f"\nLIVE latest: {out['count']} items, first: {out['items'][0]['title']}")

    def test_aktuell_live(self):
        out = json.loads(srv.swr_aktuell(limit=3))
        self.assertNotIn("error", out)
        self.assertGreaterEqual(out["count"], 1)
        self.assertEqual(out["feed_title"], "SWR Aktuell")
        print(f"\nLIVE aktuell: {out['count']} items")

    def test_region_live(self):
        for region in ("baden-wuerttemberg", "rheinland-pfalz"):
            out = json.loads(srv.swr_region(region, limit=3))
            self.assertNotIn("error", out)
            self.assertGreaterEqual(out["count"], 1)
            print(f"\nLIVE region {region}: {out['count']} items")

    def test_region_invalid_live(self):
        out = json.loads(srv.swr_region("berlin", limit=3))
        self.assertIn("error", out)

    def test_search_live(self):
        out = json.loads(srv.swr_search_news("Deutschland", limit=3))
        self.assertNotIn("error", out)
        self.assertGreaterEqual(out["count"], 1)
        print(f"\nLIVE search 'Deutschland': {out['total_results']} hits")

    def test_by_topic_live(self):
        out = json.loads(srv.swr_by_topic("Politik", limit=3))
        self.assertNotIn("error", out)
        self.assertGreaterEqual(out["count"], 1)
        self.assertTrue(all("politik" in [t.casefold() for t in i["topics"]]
                            for i in out["items"]))
        print(f"\nLIVE by_topic Politik: {out['count']} items")

    def test_topics_live(self):
        out = json.loads(srv.swr_topics())
        self.assertNotIn("error", out)
        self.assertGreaterEqual(out["count"], 5)
        self.assertTrue(all(t["count"] >= 1 for t in out["topics"]))
        print(f"\nLIVE topics: {out['count']} topics")

    def test_get_article_live(self):
        head = json.loads(srv.swr_latest(limit=10))
        self.assertNotIn("error", head)
        news = [i for i in head["items"] if "/swraktuell/" in i["link"]]
        self.assertTrue(news)
        url = news[0]["link"]
        out = json.loads(srv.swr_get_article(url))
        self.assertNotIn("error", out)
        self.assertEqual(out["url"], url)
        self.assertGreater(out["word_count"], 100)
        self.assertTrue(out["author"])
        print(
            f"\nLIVE article: {out['title']!r} — {out['word_count']} words, "
            f"author {out['author']!r}"
        )

    def test_health_live(self):
        out = json.loads(srv.swr_health())
        self.assertEqual(out["status"], "ok")
        self.assertEqual(out["http_status"], 200)
        print(f"\nLIVE health: {out}")


if __name__ == "__main__":
    unittest.main()
