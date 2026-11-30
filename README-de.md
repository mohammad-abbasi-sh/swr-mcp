# swr-mcp 📻

mcp-name: io.github.mohammad-abbasi-sh/swr-mcp

Inoffizieller **schreibgeschützter** MCP-Server für **[SWR](https://www.swr.de)** (Südwestrundfunk) — den ARD-Sender für Baden-Württemberg und Rheinland-Pfalz (etwa 13,5 Millionen Menschen im Sendegebiet) — über die offiziellen RSS-Feeds (kein Schlüssel, kein Login) und Artikelseiten, deren Volltext im serverseitig gerenderten `<article class="detail">`-Block in den `detail-body`-Absätzen steht. Neueste Meldungen, der SWR-Aktuell-Feed, Nachrichten nach Region, Stichwortsuche, Artikel nach Thema, die Themen des heutigen Feeds und Artikeltexte. Kein Schlüssel, kein Login.

> Erstellt von Mohammad Abbasi im Rahmen der „Germany MCP factory". Nicht mit dem SWR verbunden.

## Für KI-Agenten

In die MCP-Client-Konfiguration eintragen (stdio):

```json
{
  "mcpServers": {
    "swr": {
      "command": "uvx",
      "args": ["swr-mcp==0.1.0"]
    }
  }
}
```

Oder lokal starten: `python -m swr_mcp.server` (benötigt `mcp<2`, `httpx`).

## Tools

| Tool | Beschreibung |
|------|-------------|
| `swr_latest` | Neueste SWR-Meldungen (der offizielle Haupt-RSS-Feed, 55 Einträge), neueste zuerst — `limit` 1..60. Jeder Eintrag hat Titel, Artikellink, Teaser, Themen (die `<category>`-Tags des Feeds), Rubrik, Region (Baden-Württemberg / Rheinland-Pfalz, wenn in den Themen) , Bild-URL und Veröffentlichungszeit |
| `swr_aktuell` | Neueste SWR-Aktuell-Meldungen (der offizielle SWR-Aktuell-RSS-Feed, 58 Einträge), neueste zuerst — `limit` 1..60. Gleiche Eintragsform wie `swr_latest` |
| `swr_region` | Neueste SWR-Aktuell-Meldungen aus einer Region (der offizielle regionale RSS-Feed) — `region`: `baden-wuerttemberg` (77 Einträge) oder `rheinland-pfalz` (45 Einträge); `limit` 1..60 |
| `swr_search_news` | SWR-Meldungen nach Stichwort suchen (Titel + Teaser + Themen) im offiziellen Haupt-RSS-Feed — `query` (z. B. „Grundsteuer" oder „Mercedes"), `limit` 1..60 |
| `swr_by_topic` | Neueste SWR-Artikel zu einem Thema — `topic`: Politik, Wirtschaft, Wissen, Verkehr, Umwelt, Kultur, Gesundheit, … (exakte Übereinstimmung, Groß-/Kleinschreibung egal); `limit` 1..60 |
| `swr_topics` | Die Themen des heutigen SWR-Hauptfeeds mit Artikelzahlen — die meisten Artikel zuerst |
| `swr_get_article` | Volltext einer SWR-Artikelseite (die `detail-body`-Absätze des serverseitig gerenderten `<article class="detail">`-Blocks) — `url`: eine swr.de-Artikel-URL (/swraktuell/<region>/<slug>-<id>.html). Gibt Titel, Untertitel, Autor, Veröffentlichungszeit, Text und Wortzahl zurück. Videoseiten (/video/...) geben `kind: "video"` mit kurzer Beschreibung zurück. Feed-URLs, die Startseite und externe Links werden abgelehnt |
| `swr_health` | Erreichbarkeitsprüfung (ok / blocked / error) — eine höfliche Anfrage |

Beispielausgabe (`swr_latest`, `limit` 1):

```json
{"feed_title": "Südwestrundfunk | SWR.de", "total_results": 46, "count": 1,
 "items": [
  {"title": "Höhere Grundsteuer: Wohnen wird für viele in RLP erneut teurer",
   "link": "https://www.swr.de/swraktuell/rheinland-pfalz/wohnen-wird-fuer-viele-in-rlp-erneut-teurer-hoehere-grundsteuer-100.html",
   "description": "Mieter und Hausbesitzer aufgepasst: Zahlreiche Kommunen müssen im kommenden Jahr die Grundsteuer anheben. Es ist die dritte Erhöhung innerhalb von nur fünf Jahren.",
   "published": "2026-11-30T08:47:40+00:00",
   "topics": ["Nachrichten", "Politik", "Landespolitik RLP", "Welt", "Europa", "Deutschland", "Rheinland-Pfalz", "Grundsteuer"],
   "topic": "Nachrichten", "section": "Nachrichten", "region": "Rheinland-Pfalz",
   "image_url": "https://images.swr.de/image/4ecb456a-09be-4e36-a7f1-24d3ccefe908/AAABoirnwhw/AAABknZhdnQ/16x9-XL/grundsteuer-wird-2027-steigen-100.jpg"},
  ...]}
```

Hinweise:
- Der Server liest die offiziellen **RSS-Feeds** — Hauptfeed `https://www.swr.de/~rss/index.xml` (55 Einträge, live geprüft am 2026-11-30), SWR Aktuell `https://www.swr.de/~rss/swraktuell/index.xml` (58 Einträge), Baden-Württemberg `https://www.swr.de/~rss/swraktuell/baden-wuerttemberg/index.xml` (77 Einträge) und Rheinland-Pfalz `https://www.swr.de/~rss/swraktuell/rheinland-pfalz/index.xml` (45 Einträge). Jede SWR-Seite trägt ihren eigenen „Seite als RSS-Feed"-Link — die Feeds wurden aus diesen Links gefunden. Feed-Titel: „Südwestrundfunk | SWR.de", „SWR Aktuell", „SWR Aktuell Baden-Württemberg".
- **Externe Links werden verworfen, nie abgerufen:** Der Hauptfeed mischt 9 externe Einträge ein (swr3.de, YouTube, ARD Mediathek, ARD Audiothek, swr-vote.de) — nur `https://www.swr.de/`-Links werden zurückgegeben (46 von 55). Der SWR-Aktuell-Feed behält 45 von 58, der Baden-Württemberg-Feed 62 von 77. Manche Feed-Links tragen einen `?cfd=...`-Tracking-Parameter — er wird entfernt.
- **Kategorien sind hierarchisch und kommagetrennt** („Nachrichten, Politik, Landespolitik RLP, Welt, Europa, Deutschland, Rheinland-Pfalz, Grundsteuer") — Themen werden an Kommas getrennt und doppelte entfernt (Deutschland 27, Europa 27, Welt 27, Nachrichten 22, Baden-Württemberg 14, Rheinland-Pfalz 11 — Stichprobe vom 2026-11-30). 6 der 46 Hauptfeed-Einträge tragen gar kein `<category>` — sie werden mit leeren Themen zurückgegeben. Die Region (Baden-Württemberg / Rheinland-Pfalz) wird aus den Themen abgeleitet.
- Der Feed trägt **keinen Autor** (kein `dc:creator`) — der Autor stammt aus der Byline der Artikelseite („Von Autor/in …", z. B. „Gernot Ludwig" oder „Geli Hensolt, Christian Spöcker") und wird nur von `swr_get_article` zurückgegeben. Es gibt kein Tool nach Autor. Die Feed-Beschreibung ist ein sauberer Klartext-Teaser. Feed-Einträge tragen ein Bild (`<enclosure>`, images.swr.de).
- **Artikeltext, ehrlich:** SWR-Seiten tragen überhaupt kein JSON-LD. Die Überschrift ist das `<h1 class="headline">`, der Untertitel das `<p class="topline">`, der Teaser das `<meta itemprop="description">`, der Autor die Meta-persons-Byline und das Datum das `<time datetime>`. Der Text stammt aus den Absätzen des `<div class="container detail-body">` (ein RLP-Artikel: 8 Textabsätze / 408 Wörter, ein Stuttgart-Artikel: 5 Absätze / 299 Wörter, ein Leben-Artikel: 47 Absätze). Die Google-Promo-Absätze („Wenn Sie bei Google …", „Wenn Sie SWR Aktuell …", „→ Hier können Sie …") und Audio-Teaser („Expertin im Interview …") stehen im selben Container und werden herausgefiltert; der Artikel-Teaser steht außerhalb und wird nie mitgenommen.
- **Videoseiten** (/video/...) tragen dasselbe Detail-Template mit einem einzigen kurzen Beschreibungsabsatz — `kind: "video"`, meist `teaser_only: true`.
- **Keine Paywall:** Der SWR ist ein öffentlich-rechtlicher Sender, alle Artikel sind kostenlos — null Paywall-Marker („SWR Plus", „Bezahl", „Abo", „paywall", „isAccessibleForFree") auf beiden geprüften Artikeln und keine im Feed. Es ist kein Paywall-Zweig implementiert; eine Seite ohne verwertbaren Text meldet einen Fehler, nie eine erfundene Paywall.
- Daten: die öffentlichen RSS-Feeds und Artikelseiten des SWR — kein Schlüssel, kein Login, schreibgeschützt.

## Entwicklung

```bash
python3 -m venv .venv && .venv/bin/pip install "mcp<2" httpx pytest
.venv/bin/pip install -e .
.venv/bin/python -m pytest tests/ -q
```

- `tests/test_domain.py` — offline, parst die echten aufgezeichneten Feeds (Hauptfeed 55 Einträge, SWR Aktuell 58, Baden-Württemberg 77) plus drei echte Artikelseiten (ein RLP-Artikel, ein Stuttgart-Artikel mit zwei Autorinnen/Autoren, eine Videoseite)
- `tests/test_live.py` — vorsichtige Live-Anfragen an swr.de

Tests: 32/32 grün (23 offline + 9 live, 2026-11-30).

## Lizenz

[PolyForm Noncommercial 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0/) — kostenlos für persönliche und nicht-kommerzielle Nutzung; kommerzielle Nutzung braucht eine separate Lizenz (siehe LICENSE).

---

Built by [Mohammad Abbasi](https://github.com/mohammad-abbasi-sh) — [Almanibama](https://almanibama.ir) · [mabbasi.ir](https://mabbasi.ir)
