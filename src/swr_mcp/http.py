"""HTTP layer for swr_mcp — plain httpx GETs against swr.de.

Endpoints, all public, no key, no login:
- the official RSS feeds: https://www.swr.de/~rss/index.xml
  (main feed, 55 items), https://www.swr.de/~rss/swraktuell/
  index.xml (SWR Aktuell, 60 items) and the two regional feeds
  https://www.swr.de/~rss/swraktuell/baden-wuerttemberg/index.xml
  (77 items) and .../rheinland-pfalz/index.xml (44 items).
  The feeds are discovered from the site's own RSS <link> tags
  (every SWR page carries its own "Seite als RSS-Feed" link).
- article pages: https://www.swr.de/swraktuell/<region>/<slug>-<id>.html
  (and /leben/, /video/, /swr1/, ... shapes) — the full text is
  read from the server-rendered <article class="detail"> block's
  detail-body <div> (see domain.parse_article). SWR pages carry
  no JSON-LD.

Only swr.de is ever fetched. Feed items that link off-site
(swr3.de, youtube.com, ardmediathek.de, ardsounds.de, ...) are
never fetched: fetch_article only accepts www.swr.de article
URLs ending in -<id>.html.
"""
from __future__ import annotations

import os
import ssl
import time
from urllib.parse import urlparse

import httpx

from . import domain as _dom

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
TIMEOUT = 25.0
ALLOWED_HOSTS = ("www.swr.de", "swr.de")
HEALTH_URL = "https://www.swr.de/~rss/index.xml"


class SWRError(RuntimeError):
    pass


def _verify():
    """TLS trust store: the OS bundle when present, else httpx/certifi.

    The OS bundle matters behind MITM egress proxies (their CA is in the
    system store, not in certifi) and is the right default on Linux
    anyway; on systems without it we fall back to certifi.
    """
    for path in (
        "/etc/ssl/certs/ca-certificates.crt",
        ssl.get_default_verify_paths().openssl_cafile,
    ):
        if path and os.path.exists(path):
            return ssl.create_default_context(cafile=path)
    return True


def _client(accept: str) -> httpx.Client:
    # NOTE: we read the proxy URL from the environment but never log it.
    # trust_env=False because httpx fails to parse bracketed IPv6 entries
    # (e.g. [::1]) that some environments put in no_proxy.
    proxy = os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY")
    return httpx.Client(
        headers={"User-Agent": UA, "Accept": accept},
        timeout=TIMEOUT,
        proxy=proxy or None,
        trust_env=False,
        verify=_verify(),
        follow_redirects=True,
    )


def _check_host(url: str) -> None:
    host = (urlparse(url).netloc or "").lower()
    if host not in ALLOWED_HOSTS:
        raise SWRError(
            f"only {', '.join(ALLOWED_HOSTS)} pages are fetched "
            f"(got {host or url!r})"
        )


def _get(url: str, accept: str) -> str:
    """GET with one retry on 429/5xx and on transient network errors."""
    _check_host(url)
    last_exc: Exception | None = None
    r: httpx.Response | None = None
    for attempt in range(2):
        try:
            with _client(accept) as c:
                r = c.get(url)
        except httpx.HTTPError as e:
            last_exc = e
            if attempt == 0:
                time.sleep(1.0)
                continue
            raise SWRError(f"network error fetching {url}: {e}") from e
        if r.status_code in (429, 500, 502, 503):
            if attempt == 0:
                time.sleep(1.0)
                continue
        break
    assert r is not None  # loop always assigns r or raises
    if r.status_code == 403:
        raise SWRError(
            f"swr.de returned HTTP 403 for {url} (bot wall) — try again later"
        )
    if r.status_code == 429:
        raise SWRError(
            "swr.de rate-limited the request (HTTP 429) — try again later"
        )
    if r.status_code != 200:
        raise SWRError(f"swr.de returned HTTP {r.status_code} for {url}")
    return r.text


def fetch_feed(url: str) -> str:
    """GET one of the official SWR RSS feeds; returns the raw XML text."""
    parsed = urlparse(url)
    host = (parsed.netloc or "").lower()
    ok = host in ALLOWED_HOSTS and parsed.path.startswith("/~rss/")
    if not ok:
        raise SWRError(
            f"only the SWR RSS feed URLs are fetched (got {url!r})"
        )
    return _get(url, "application/rss+xml, application/xml, text/xml, */*")


def fetch_article(url: str) -> str:
    """GET one swr.de article page; returns the raw HTML.

    Article URLs end in -<id>.html (e.g.
    /swraktuell/rheinland-pfalz/<slug>-100.html). Feed URLs
    (/~rss/...), the home page and any other host are refused.
    """
    parsed = urlparse(url)
    if parsed.fragment:
        raise SWRError(
            "URLs with a fragment are not articles (got {url!r})".format(url=url)
        )
    path = parsed.path
    if path.rstrip("/") in ("", "/index.html"):
        raise SWRError(
            "only swr.de article URLs are fetched — the home page "
            f"and feed URLs are not articles (got {url!r})"
        )
    if path.startswith("/~rss/") or path.endswith((".xml", ".rss")):
        raise SWRError(
            "only swr.de article URLs are fetched — feed URLs are "
            f"not articles (got {url!r})"
        )
    if not path.endswith(".html"):
        raise SWRError(
            "only swr.de article URLs (ending in .html) are fetched "
            f"(got {url!r})"
        )
    return _get(url, "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8")


def health_check() -> dict:
    """One polite probe of the source feed.

    Returns {"status": "ok"|"blocked"|"error", "http_status": int|None,
    "url": ..., "detail": ...}. Used by the `swr_health` tool
    and the daily smoke CI.
    """
    url = HEALTH_URL
    try:
        fetch_feed(url)
    except SWRError as e:
        msg = str(e)
        if "403" in msg:
            return {"status": "blocked", "http_status": 403, "url": url, "detail": msg}
        if "429" in msg:
            return {"status": "blocked", "http_status": 429, "url": url, "detail": msg}
        return {"status": "error", "http_status": None, "url": url, "detail": msg}
    return {"status": "ok", "http_status": 200, "url": url}
