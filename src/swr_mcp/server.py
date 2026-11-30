"""MCP server: unofficial read-only access to SWR (swr.de), the
Südwestrundfunk — ARD public broadcaster for Baden-Württemberg
and Rheinland-Pfalz — via its official RSS feeds (no key, no
login) and article pages (full text from the server-rendered
<article class="detail"> block's detail-body paragraphs)."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone

from mcp.server.fastmcp import FastMCP

from . import domain as _dom
from . import http as _http

INSTRUCTIONS = """\
Unofficial read-only MCP server for SWR (swr.de), the
Südwestrundfunk — ARD public broadcaster for Baden-Württemberg
and Rheinland-Pfalz (about 13.5 million people in its coverage
area) — via its official RSS feeds (no key, no login) and
article pages. The latest news (the main feed, 55 items,
newest first), the SWR Aktuell news feed (60 items), news by
region (baden-wuerttemberg / rheinland-pfalz — the two regional
SWR Aktuell feeds), keyword search across the main feed (title
+ teaser + topics), stories by topic (the feed's <category>
tags: Nachrichten, Politik, Wirtschaft, Wissen, Verkehr,
Umwelt, Kultur, Gesundheit, …), the topics in today's feed,
and full article text (the server-rendered <article
class="detail"> block's detail-body paragraphs — an RLP news
article sampled 8 body paragraphs; the Google-preferred-source
promo and related-audio teasers are filtered out). The main
feed mixes in off-site links (swr3.de, YouTube, ARD Mediathek,
ARD Audiothek — 9 of 55 items) which are never fetched; only
swr.de links are returned. The feed carries no author, so the
author comes from the article page's byline and is returned by
swr_get_article only. SWR is a public broadcaster — all
articles are free, there is no paywall. Video pages
(/video/...) return kind="video" with a short description.
Built by Mohammad Abbasi (mohammad-abbasi-sh) — https://almanibama.ir · \
https://mabbasi.ir — Germany MCP factory.\
"""


_SOURCE = "swr.de"
_DISCLAIMER = "Unofficial read-only data from SWR's public RSS feeds and article pages; verify on the site before acting on it."


def _envelope() -> dict:
    return {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "source": _SOURCE,
        "disclaimer": _DISCLAIMER,
    }


def _ok(payload: dict) -> str:
    return json.dumps({**_envelope(), **payload}, ensure_ascii=False)


def _err(e: Exception) -> str:
    return _ok({"error": str(e)})


mcp = FastMCP("swr-mcp", instructions=INSTRUCTIONS)


def _feed_items(url: str) -> dict:
    parsed = _dom.parse_rss(_http.fetch_feed(url))
    merged = _dom.dedupe_sort(parsed["items"])
    return {
        "feed_title": parsed["feed_title"],
        "total_results": len(merged),
        "items": merged,
    }


def _feed_page(url: str, limit: int) -> dict:
    data = _feed_items(url)
    return {
        "feed_title": data["feed_title"],
        "total_results": data["total_results"],
        "count": min(limit, data["total_results"]),
        "items": data["items"][:limit],
    }


@mcp.tool()
def swr_latest(limit: int = 10) -> str:
    """Top SWR news (the official main RSS feed, 55 items),
    newest first. limit: 1..60 (default 10). Every item carries
    a title, a per-article link for swr_get_article, a teaser,
    topics (the feed's <category> tags), section, region
    (Baden-Württemberg / Rheinland-Pfalz, when in the topics),
    an image URL and publish time. Off-site links (swr3.de,
    YouTube, ARD Mediathek/Audiothek) are not listed."""
    try:
        lim = _dom.validate_limit(limit)
        out = _feed_page(_dom.MAIN_FEED, lim)
    except (_http.SWRError, ValueError) as e:
        return _err(e)
    return _ok(out)


@mcp.tool()
def swr_aktuell(limit: int = 10) -> str:
    """Latest SWR Aktuell news (the official SWR Aktuell RSS
    feed, 60 items), newest first. limit: 1..60 (default 10).
    Same item shape as swr_latest; off-site links are not
    listed."""
    try:
        lim = _dom.validate_limit(limit)
        out = _feed_page(_dom.AKTUELL_FEED, lim)
    except (_http.SWRError, ValueError) as e:
        return _err(e)
    return _ok(out)


@mcp.tool()
def swr_region(region: str, limit: int = 10) -> str:
    """Latest SWR Aktuell news from one region (the official
    regional RSS feed). region: "baden-wuerttemberg" (77 items)
    or "rheinland-pfalz" (45 items). limit: 1..60 (default 10).
    Same item shape as swr_latest; off-site links are not
    listed."""
    try:
        if not (region or "").strip():
            return _ok({"error": "region must not be empty"})
        key = _dom.validate_region(region)
        lim = _dom.validate_limit(limit)
        out = _feed_page(_dom.REGION_FEEDS[key], lim)
        out["region"] = _dom.REGION_LABELS[key]
    except (_http.SWRError, ValueError) as e:
        return _err(e)
    return _ok(out)


@mcp.tool()
def swr_search_news(query: str, limit: int = 10) -> str:
    """Search SWR news by keyword (title + teaser + topics)
    across the official main RSS feed (55 items). query: free
    text, e.g. "Grundsteuer" or "Mercedes". limit: 1..60
    (default 10). Newest first, de-duplicated by link."""
    try:
        if not (query or "").strip():
            return _ok({"error": "query must not be empty"})
        lim = _dom.validate_limit(limit)
        data = _feed_items(_dom.MAIN_FEED)
        found = _dom.search_items(data["items"], query.strip())
        out = {
            "query": query.strip(),
            "total_results": len(found),
            "count": min(lim, len(found)),
            "items": found[:lim],
        }
    except (_http.SWRError, ValueError) as e:
        return _err(e)
    return _ok(out)


@mcp.tool()
def swr_by_topic(topic: str, limit: int = 10) -> str:
    """Newest SWR stories on one topic (the feed's <category>
    tag, e.g. "Politik", "Wirtschaft", "Wissen", "Verkehr",
    "Umwelt", "Kultur", "Gesundheit"). topic: matched exactly,
    case-insensitively. limit: 1..60 (default 10). Items carry
    title, link (a per-article URL for swr_get_article), teaser,
    topics, section, region, image URL and publish time."""
    try:
        if not (topic or "").strip():
            return _ok({"error": "topic must not be empty"})
        lim = _dom.validate_limit(limit)
        data = _feed_items(_dom.MAIN_FEED)
        found = _dom.items_by_topic(data["items"], topic.strip())
        out = {
            "topic": topic.strip(),
            "total_results": len(found),
            "count": min(lim, len(found)),
            "items": found[:lim],
        }
    except (_http.SWRError, ValueError) as e:
        return _err(e)
    return _ok(out)


@mcp.tool()
def swr_topics() -> str:
    """The topics in today's SWR main feed, with how many
    stories each carries — most stories first. Use
    swr_by_topic to read one topic's stories."""
    try:
        data = _feed_items(_dom.MAIN_FEED)
        topics = _dom.topics_with_counts(data["items"])
        out = {
            "total_results": len(topics),
            "count": len(topics),
            "topics": topics,
        }
    except (_http.SWRError, ValueError) as e:
        return _err(e)
    return _ok(out)


@mcp.tool()
def swr_get_article(url: str) -> str:
    """Full text of one SWR article page (the server-rendered
    <article class="detail"> block's detail-body paragraphs).
    url: an swr.de article URL, e.g. from swr_latest
    (/swraktuell/<region>/<slug>-<id>.html). Returns title,
    subheading, author, publish time, body text and its word
    count. Video pages (/video/...) return kind="video" with a
    short description. SWR is a public broadcaster — all
    articles are free, there is no paywall. Feed URLs, the home
    page and off-site links are refused. Nothing is ever
    fabricated."""
    try:
        if not (url or "").strip():
            return _ok({"error": "url must not be empty"})
        url = url.strip()
        article = _dom.parse_article(_http.fetch_article(url), url)
        note = ""
        if article["teaser_only"]:
            note = (
                "Only the teaser is available for this item; the teaser "
                "is the whole freely available text."
            )
        out = {
            "url": url,
            "title": article["title"],
            "subheading": article["subheading"],
            "author": article["author"],
            "published": article["published"],
            "section": article["section"],
            "kind": article["kind"],
            "teaser_only": article["teaser_only"],
            "word_count": article["word_count"],
            "body": article["body"],
            "description": article["description"],
            "note": note,
        }
    except (_http.SWRError, ValueError) as e:
        return _err(e)
    return _ok(out)


@mcp.tool()
def swr_health() -> str:
    """Check whether the SWR RSS feed is reachable right now.

    Returns status ok (HTTP 200), blocked (HTTP 403/429 — bot wall
    or rate limit) or error, plus the HTTP status and the probed
    URL. One polite request; it does not fetch any listings."""
    return _ok(_http.health_check())


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    sys.exit(main())
