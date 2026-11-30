"""Domain logic: shape SWR's official RSS feeds and article pages
into compact dicts (stdlib only).

Data source: the official SWR RSS feeds (no key, no login) —
main feed https://www.swr.de/~rss/index.xml (55 items, newest
first), SWR Aktuell https://www.swr.de/~rss/swraktuell/index.xml
(60 items) and the two regional feeds
https://www.swr.de/~rss/swraktuell/baden-wuerttemberg/index.xml
(77 items) and .../rheinland-pfalz/index.xml (44 items) — plus
article pages, whose full text lives in the server-rendered
<article class="detail"> block's <div class="container
detail-body"> paragraphs (verified live 2026-11-30: an RLP news
article with 8 body paragraphs, a Stuttgart article with 5, a
Leben article with 47). SWR pages carry NO JSON-LD at all.

Honest limitations (verified live 2026-11-30):
- The main feed mixes in off-site links (swr3.de, youtube.com,
  ardmediathek.de, ardsounds.de, swr-vote.de — 9 of 55 items)
  which are never fetched: only https://www.swr.de/ links are
  kept. The SWR Aktuell feed is news-only but still mixes a few
  off-site links (13 of 58).
- Feed items carry NO author (no dc:creator) — the author comes
  from the article page's meta-persons byline ("Von Autor/in
  ...") and is returned by swr_get_article only. There is no
  by_author tool.
- The feed carries NO <category> on some items (10 of 55 have
  none) — those items have empty topics and are still returned.
- Categories are comma-separated and hierarchical ("Nachrichten,
  Politik, Landespolitik RLP, Welt, Europa, Deutschland,
  Rheinland-Pfalz, Grundsteuer") — topics are split on commas,
  de-duplicated, kept in order; the region is derived from them
  (Baden-Württemberg / Rheinland-Pfalz).
- The feed description is a clean plain-text teaser (unlike
  PC-WELT's full-HTML description) — it is used as-is.
- Article pages: the headline is the <h1 class="headline">, the
  teaser is the <meta itemprop="description">, the author is the
  meta-persons byline, the date is the <time datetime>. The
  detail-body paragraphs exclude the promo info-box ("Wenn Sie
  bei Google ...", "Wenn Sie SWR Aktuell ...", "→ Hier können
  Sie ...") and related-audio teasers ("Expertin im Interview
  ...") — both filtered by text. The related-article teaser
  ("Reform 2025 Neue Grundsteuer ... Marktcheck SWR") sits
  outside detail-body and is never included.
- Video pages (/video/...) carry the same detail template with a
  single short description paragraph — kind="video", usually
  teaser_only=true.
- NO paywall: SWR is a public broadcaster, all articles are
  free — zero paywall markers ("SWR Plus", "Bezahl", "Abo",
  "paywall", "isAccessibleForFree") on either sampled article
  and none in the feed. No paywall branch is implemented; a
  page with no usable body raises ValueError, never a
  fabricated paywall claim.
"""
from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from datetime import timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse

BASE = "https://www.swr.de"
MAIN_FEED = f"{BASE}/~rss/index.xml"
AKTUELL_FEED = f"{BASE}/~rss/swraktuell/index.xml"
REGION_FEEDS = {
    "baden-wuerttemberg": (
        f"{BASE}/~rss/swraktuell/baden-wuerttemberg/index.xml"
    ),
    "rheinland-pfalz": (
        f"{BASE}/~rss/swraktuell/rheinland-pfalz/index.xml"
    ),
}
REGIONS = tuple(REGION_FEEDS)
REGION_LABELS = {
    "baden-wuerttemberg": "Baden-Württemberg",
    "rheinland-pfalz": "Rheinland-Pfalz",
}
FEEDS = (MAIN_FEED, AKTUELL_FEED, *REGION_FEEDS.values())


def validate_limit(limit: int) -> int:
    """Clamp/validate the page size (feeds carry 44-77 items)."""
    if not 1 <= limit <= 60:
        raise ValueError(f"limit out of range: {limit} (expected 1..60)")
    return limit


def validate_region(region: str) -> str:
    """Region slug, case-insensitively: baden-wuerttemberg or
    rheinland-pfalz."""
    key = (region or "").strip().casefold()
    if key not in REGION_FEEDS:
        raise ValueError(
            "unknown region: "
            f"{region!r} (expected 'baden-wuerttemberg' or 'rheinland-pfalz')"
        )
    return key


_TAG_RE = re.compile(r"<[^>]+>")


def _strip_tags(raw: str) -> str:
    text = _TAG_RE.sub("", raw)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _rfc822(date_text: str) -> str | None:
    if not date_text:
        return None
    try:
        dt = parsedate_to_datetime(date_text.strip())
        if dt is None:
            return None
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    except (ValueError, TypeError):
        return None


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def canonical_link(link: str) -> str:
    """Strip tracking query params from a feed link (some carry
    ?cfd=...)."""
    parsed = urlparse(link)
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}"


def _topics_from_categories(elem) -> list:
    """Feed <category> tags: one element holding several
    comma-separated topics — split, strip, de-duplicate, keep
    order."""
    topics: list[str] = []
    for cat in elem.findall("category"):
        raw = (cat.text or "").strip()
        if not raw:
            continue
        for part in raw.split(","):
            name = part.strip()
            if name and name not in topics:
                topics.append(name)
    return topics


def _region_from_topics(topics: list) -> str:
    for label in ("Baden-Württemberg", "Rheinland-Pfalz"):
        if label in topics:
            return label
    return ""


def compact_item(item: ET.Element) -> dict | None:
    """One RSS <item>: title, canonical link, teaser (the plain-
    text description), publish time, topics (split <category>
    tags), section (first topic), region (Baden-Württemberg /
    Rheinland-Pfalz, when in the topics) and image URL (the
    <enclosure> image, when present).

    Returns None for off-site links (swr3.de, youtube.com,
    ardmediathek.de, ardsounds.de, swr-vote.de, ...).
    """
    link = ""
    for child in item:
        if _local(child.tag) == "link" and (child.text or "").strip():
            link = canonical_link(child.text.strip())
            break
    if not link.startswith("https://www.swr.de/"):
        return None
    title = ""
    description = ""
    published = None
    image_url = None
    for child in item:
        name = _local(child.tag)
        if name == "title":
            title = html.unescape((child.text or "").strip())
        elif name == "description":
            description = _strip_tags(child.text or "")
        elif name == "pubDate":
            published = _rfc822(child.text or "")
        elif name == "enclosure":
            url = child.get("url") or ""
            if url:
                image_url = html.unescape(url)
    topics = _topics_from_categories(item)
    if not title:
        title = description
    return {
        "title": title,
        "link": link,
        "description": description,
        "published": published,
        "topics": topics,
        "topic": topics[0] if topics else "",
        "section": topics[0] if topics else "",
        "region": _region_from_topics(topics),
        "image_url": image_url,
    }


def parse_rss(xml_text: str) -> dict:
    """Parse an SWR RSS feed into {feed_title, count, items}.
    Raises ValueError on malformed XML or a non-RSS document."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as e:
        raise ValueError(f"invalid RSS XML: {e}") from e
    if _local(root.tag) != "rss":
        raise ValueError("unexpected feed shape: no <rss> element")
    channel = root.find("channel")
    if channel is None:
        raise ValueError("unexpected feed shape: no <channel> element")
    title_elem = channel.find("title")
    feed_title = (
        html.unescape((title_elem.text or "").strip())
        if title_elem is not None
        else ""
    )
    items = []
    for item in channel.findall("item"):
        compacted = compact_item(item)
        if compacted is not None:
            items.append(compacted)
    return {
        "feed_title": feed_title,
        "count": len(items),
        "items": items,
    }


_DETAIL_ARTICLE_RE = re.compile(
    r'<article[^>]*class="detail"[^>]*>(.*?)</article>', re.S | re.I
)
_ARTICLE_RE = re.compile(r"<article[^>]*>(.*?)</article>", re.S | re.I)
_H1_RE = re.compile(
    r'<h1[^>]*class="headline"[^>]*>(.*?)</h1>', re.S | re.I
)
_TOPLINE_RE = re.compile(
    r'<p[^>]*class="topline"[^>]*>(.*?)</p>', re.S | re.I
)
_META_DESC_RE = re.compile(
    r'<meta[^>]+itemprop="description"[^>]+content="([^"]*)"',
    re.S | re.I,
)
_META_PERSONS_RE = re.compile(
    r'meta-persons">(.*?)</div>', re.S | re.I
)
_TIME_RE = re.compile(r'<time[^>]*datetime="([^"]+)"', re.I)
# The detail-body div holds the real body paragraphs; its
# nested divs are depth-counted, not regex-matched.
_DETAIL_BODY_MARKER = "detail-body"
# Promo / related teasers that live inside detail-body:
# the Google-preferred-source info-box and related-audio teasers.
_DROP_PREFIXES = (
    "Wenn Sie bei Google",
    "Wenn Sie SWR Aktuell",
    "→",
)
_DROP_RE = re.compile(
    r"^(Expertin|Experte) im Interview", re.I
)


def _detail_body_segment(article_html: str) -> str:
    """The <div class="container detail-body"> segment, found by
    depth-counting <div> tags (the segment nests further divs).
    Returns "" when there is no detail-body div."""
    marker = article_html.find(_DETAIL_BODY_MARKER)
    if marker < 0:
        return ""
    open_idx = article_html.rfind("<div", 0, marker)
    if open_idx < 0:
        return ""
    depth = 0
    for mm in re.finditer(r"</?div\b", article_html[open_idx:]):
        if mm.group(0) == "<div":
            depth += 1
        else:
            depth -= 1
            if depth == 0:
                return article_html[open_idx:open_idx + mm.end()]
    return article_html[open_idx:]


def _parse_authors(byline: str) -> str:
    """'Von Autor/in Geli Hensolt, Christian Spöcker' ->
    'Geli Hensolt, Christian Spöcker'."""
    text = _strip_tags(byline)
    m = re.search(r"Autor/in\s+(.*)", text)
    if m:
        return m.group(1).strip()
    if text.startswith("Von "):
        return text[4:].strip()
    return text


def _ssr_body(article_html: str) -> str:
    """Body text from the detail-body <div>: <p> paragraphs plus
    <h2> subheadings (kept as their own lines), in document
    order.

    Filters out the Google-preferred-source promo paragraphs,
    related-audio teaser paragraphs and de-duplicates identical
    paragraphs. Raises ValueError when no usable body
    paragraphs are found.
    """
    segment = _detail_body_segment(article_html)
    if not segment:
        # Fallback: any <article> block's paragraphs (older
        # templates); the promo filters still apply.
        match = _ARTICLE_RE.search(article_html)
        if not match:
            raise ValueError(
                "no article text found on this page (no <article> body) — "
                "the page may be JS-rendered or an error page"
            )
        segment = match.group(1)
    paras: list[str] = []
    seen: set[str] = set()
    for tag, raw in re.findall(
        r"<(p|h2)[^>]*>(.*?)</\1>", segment, re.S | re.I
    ):
        text = _strip_tags(raw)
        if not text:
            continue
        if tag.lower() == "p":
            if text.startswith(_DROP_PREFIXES):
                continue  # promo info-box, not article text
            if _DROP_RE.search(text):
                continue  # related-audio teaser, not article text
        if text in seen:
            continue  # repeated paragraph
        seen.add(text)
        paras.append(text)
    body = "\n\n".join(paras).strip()
    if not body:
        raise ValueError(
            "no article text found on this page (the <article> body is "
            "empty after filtering)"
        )
    return body


def parse_article(html_text: str, url: str = "") -> dict:
    """Extract the article from an swr.de page.

    Metadata comes from the page itself: the <h1
    class="headline"> title, the <p class="topline"> subheading,
    the <meta itemprop="description"> teaser, the meta-persons
    byline ("Von Autor/in ...") and the <time datetime>. The
    body comes from the detail-body <div>'s paragraphs (see
    _ssr_body). Video pages (/video/...) carry the same
    template with a single short description paragraph and
    return kind="video". SWR is a public broadcaster — all
    articles are free, there is no paywall. Returns {title,
    subheading, description, body, author, published, section,
    word_count, teaser_only, kind}. Raises ValueError when no
    usable text is found.
    """
    detail = _DETAIL_ARTICLE_RE.search(html_text)
    article_html = detail.group(1) if detail else html_text
    h1 = _H1_RE.search(article_html)
    title = _strip_tags(h1.group(1)) if h1 else ""
    if not title:
        title_match = re.search(
            r"<title[^>]*>(.*?)</title>", html_text, re.S | re.I
        )
        if title_match:
            title = _strip_tags(title_match.group(1))
            title = re.sub(r"\s*-\s*SWR.*$", "", title)
    topline = _TOPLINE_RE.search(article_html)
    subheading = _strip_tags(topline.group(1)) if topline else ""
    desc = _META_DESC_RE.search(html_text)
    description = html.unescape(desc.group(1)).strip() if desc else ""
    persons = _META_PERSONS_RE.search(article_html)
    author = _parse_authors(persons.group(1)) if persons else ""
    time_m = _TIME_RE.search(article_html) or _TIME_RE.search(html_text)
    published = time_m.group(1) if time_m else None
    kind = "video" if "/video/" in urlparse(url).path else "article"
    body = _ssr_body(article_html)
    teaser_only = bool(body) and body == description
    return {
        "title": title,
        "subheading": subheading,
        "description": description,
        "body": body,
        "author": author,
        "published": published,
        "section": "",
        "word_count": len(body.split()),
        "teaser_only": teaser_only,
        "kind": kind,
    }


def search_items(items: list, query: str) -> list:
    """Case-insensitive substring match over title + description + topics."""
    q = (query or "").strip().casefold()
    if not q:
        raise ValueError("query must not be empty")
    return [
        it for it in items
        if q in (it.get("title") or "").casefold()
        or q in (it.get("description") or "").casefold()
        or q in " ".join(it.get("topics") or []).casefold()
    ]


def items_by_topic(items: list, topic: str) -> list:
    """Newest items whose topic matches exactly,
    case-insensitively (any of the item's topics)."""
    q = (topic or "").strip().casefold()
    if not q:
        raise ValueError("topic must not be empty")
    return [
        it for it in items
        if q in [t.casefold() for t in it.get("topics") or []]
    ]


def topics_with_counts(items: list) -> list:
    """Distinct topics in the feed, with their story counts, most
    stories first."""
    counts: dict[str, int] = {}
    for it in items:
        for name in it.get("topics") or []:
            name = (name or "").strip()
            if name:
                counts[name] = counts.get(name, 0) + 1
    return [
        {"topic": name, "count": n}
        for name, n in sorted(
            counts.items(), key=lambda kv: (-kv[1], kv[0])
        )
    ]


def dedupe_sort(items: list) -> list:
    """De-duplicate by canonical link, newest first (empty publish
    time sorts last)."""
    seen: dict[str, dict] = {}
    order: list[dict] = []
    for it in items:
        if it["link"] not in seen:
            seen[it["link"]] = it
            order.append(it)
    order.sort(key=lambda it: it.get("published") or "", reverse=True)
    return order
