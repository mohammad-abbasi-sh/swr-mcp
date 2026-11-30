# swr-mcp 📻

mcp-name: io.github.mohammad-abbasi-sh/swr-mcp

سرور MCP **فقط‌خواندنی** و غیررسمی برای **[SWR](https://www.swr.de)** (زودوستروندفونک) — رسانهٔ عمومی ARD برای بادن-وورتمبرگ و راینلاند-فالتس (حدود ۱۳٫۵ میلیون نفر در منطقهٔ پوشش) — از طریق فیدهای رسمی RSS (بدون کلید، بدون ورود) و صفحات مقالات که متن کامل آن‌ها در پاراگراف‌های `detail-body` در بلوک `<article class="detail">` رندرشده در سرور است. تازه‌ترین خبرها، فید خبری SWR Aktuell، خبرها بر اساس منطقه، جست‌وجوی کلیدواژه، مقاله‌ها بر اساس موضوع، موضوع‌های فید امروز و متن کامل مقالات. بدون کلید، بدون ورود.

> ساختهٔ محمد عباسی در چارچوب «کارخانهٔ MCP آلمان». وابسته به SWR نیست.

## برای ایجنت‌های هوش مصنوعی

به پیکربندی کلاینت MCP خود اضافه کنید (stdio):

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

یا اجرای محلی: `python -m swr_mcp.server` (نیازمند `mcp<2` و `httpx`).

## ابزارها

| ابزار | توضیح |
|------|-------|
| `swr_latest` | تازه‌ترین خبرهای SWR (فید اصلی RSS، ۵۵ مورد)، جدیدترین اول — `limit` از ۱ تا ۶۰. هر مورد عنوان، لینک مقاله، تیزر، موضوع‌ها (تگ‌های `<category>` فید)، بخش، منطقه (بادن-وورتمبرگ / راینلاند-فالتس، وقتی در موضوع‌ها باشد)، آدرس تصویر و زمان انتشار دارد |
| `swr_aktuell` | تازه‌ترین خبرهای SWR Aktuell (فید رسمی RSS، ۵۸ مورد)، جدیدترین اول — `limit` از ۱ تا ۶۰. شکل موردها مثل `swr_latest` است |
| `swr_region` | تازه‌ترین خبرهای SWR Aktuell از یک منطقه (فید رسمی منطقه‌ای RSS) — `region`: `baden-wuerttemberg` (۷۷ مورد) یا `rheinland-pfalz` (۴۵ مورد)؛ `limit` از ۱ تا ۶۰ |
| `swr_search_news` | جست‌وجوی خبرهای SWR با کلیدواژه (عنوان + تیزر + موضوع‌ها) در فید اصلی RSS — `query` (مثلاً «Grundsteuer» یا «Mercedes»)، `limit` از ۱ تا ۶۰ |
| `swr_by_topic` | تازه‌ترین مقاله‌های SWR در یک موضوع — `topic`: Politik، Wirtschaft، Wissen، Verkehr، Umwelt، Kultur، Gesundheit و… (تطابق دقیق، بدون حساسیت به بزرگی و کوچکی حروف)؛ `limit` از ۱ تا ۶۰ |
| `swr_topics` | موضوع‌های فید اصلی امروز SWR با تعداد مقاله‌های هر کدام — پرتعدادترین اول |
| `swr_get_article` | متن کامل یک صفحهٔ مقالهٔ SWR (پاراگراف‌های `detail-body` در بلوک `<article class="detail">` رندرشده در سرور) — `url`: آدرس مقالهٔ swr.de (به شکل /swraktuell/‎<region>‎/<slug>-<id>.html). عنوان، زیرعنوان، نویسنده، زمان انتشار، متن و تعداد کلمات را برمی‌گرداند. صفحات ویدیو (/video/...) با `kind: "video"` و توضیح کوتاه برمی‌گردند. آدرس‌های فید، صفحهٔ اصلی و لینک‌های خارجی رد می‌شوند |
| `swr_health` | بررسی دسترسی (ok / blocked / error) — یک درخواست مؤدبانه |

نمونهٔ خروجی (`swr_latest` با `limit` برابر ۱):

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

نکته‌ها:
- سرور فیدهای رسمی **RSS** را می‌خواند — فید اصلی `https://www.swr.de/~rss/index.xml` (۵۵ مورد، بررسی زنده در ۲۰۲۶-۱۱-۳۰)، SWR Aktuell به آدرس `https://www.swr.de/~rss/swraktuell/index.xml` (۵۸ مورد)، بادن-وورتمبرگ `https://www.swr.de/~rss/swraktuell/baden-wuerttemberg/index.xml` (۷۷ مورد) و راینلاند-فالتس `https://www.swr.de/~rss/swraktuell/rheinland-pfalz/index.xml` (۴۵ مورد). هر صفحهٔ SWR لینک «Seite als RSS-Feed» خودش را دارد — فیدها از همان لینک‌ها پیدا شدند. عنوان فیدها: «Südwestrundfunk | SWR.de»، «SWR Aktuell»، «SWR Aktuell Baden-Württemberg».
- **لینک‌های خارجی حذف می‌شوند و هرگز خوانده نمی‌شوند:** فید اصلی ۹ مورد خارجی دارد (swr3.de، یوتیوب، ARD Mediathek، ARD Audiothek و swr-vote.de) — فقط لینک‌های `https://www.swr.de/` برگردانده می‌شوند (۴۶ مورد از ۵۵). فید SWR Aktuell ۴۵ مورد از ۵۸ و فید بادن-وورتمبرگ ۶۲ مورد از ۷۷ را نگه می‌دارد. بعضی لینک‌های فید پارامتر ردیابی `?cfd=...` دارند که حذف می‌شود.
- **دسته‌بندی‌ها سلسله‌مراتبی و با کاما جدا شده‌اند** («Nachrichten, Politik, Landespolitik RLP, Welt, Europa, Deutschland, Rheinland-Pfalz, Grundsteuer») — موضوع‌ها با کاما جدا و تکراری‌ها حذف می‌شوند (Deutschland با ۲۷، Europa با ۲۷، Welt با ۲۷، Nachrichten با ۲۲، Baden-Württemberg با ۱۴ و Rheinland-Pfalz با ۱۱ — نمونهٔ ۲۰۲۶-۱۱-۳۰). ۶ مورد از ۴۶ مورد فید اصلی اصلاً `<category>` ندارند و با موضوع‌های خالی برگردانده می‌شوند. منطقه (بادن-وورتمبرگ / راینلاند-فالتس) از روی موضوع‌ها به دست می‌آید.
- فید **نویسنده ندارد** (بدون `dc:creator`) — نویسنده از خط نویسندهٔ صفحهٔ مقاله («Von Autor/in …» مثل «Gernot Ludwig» یا «Geli Hensolt, Christian Spöcker») می‌آید و فقط `swr_get_article` آن را برمی‌گرداند. ابزاری برای جست‌وجو بر اساس نویسنده نیست. توضیح فید یک تیزر متنی تمیز است. موردهای فید تصویر دارند (`<enclosure>` از images.swr.de).
- **متن مقاله، صادقانه:** صفحات SWR اصلاً JSON-LD ندارند. عنوان همان `<h1 class="headline">` است، زیرعنوان `<p class="topline">`، تیزر `<meta itemprop="description">`، نویسنده خط meta-persons و تاریخ `<time datetime>`. متن از پاراگراف‌های `<div class="container detail-body">` می‌آید (یک مقالهٔ خبری RLP با ۸ پاراگراف متن / ۴۰۸ کلمه، یک مقالهٔ اشتوتگارت با ۵ پاراگراف / ۲۹۹ کلمه و یک مقالهٔ Leben با ۴۷ پاراگراف). پاراگراف‌های تبلیغاتی گوگل («Wenn Sie bei Google …»، «Wenn Sie SWR Aktuell …»، «→ Hier können Sie …») و تیزرهای صوتی مرتبط («Expertin im Interview …») در همان کانتینر هستند و حذف می‌شوند؛ تیزر مقالهٔ مرتبط بیرون از آن است و هرگز نمی‌آید.
- **صفحات ویدیو** (/video/...) همان قالب را با یک پاراگراف توضیح کوتاه دارند — با `kind: "video"` و معمولاً `teaser_only: true`.
- **بدون دیوار پرداخت:** SWR رسانهٔ عمومی است و همهٔ مقاله‌ها رایگان‌اند — هیچ نشان پولی («SWR Plus»، «Bezahl»، «Abo»، «paywall»، «isAccessibleForFree») در هیچ‌یک از دو مقالهٔ نمونه و در فید نیست. شاخهٔ دیوار پرداخت پیاده نشده است؛ صفحه‌ای بدون متن قابل‌استفاده خطا می‌دهد، نه ادعای پولیِ ساختگی.
- داده: فیدهای عمومی RSS و صفحات مقالات SWR — بدون کلید، بدون ورود، فقط‌خواندنی.

## توسعه

```bash
python3 -m venv .venv && .venv/bin/pip install "mcp<2" httpx pytest
.venv/bin/pip install -e .
.venv/bin/python -m pytest tests/ -q
```

- `tests/test_domain.py` — آفلاین؛ فیدهای واقعیِ ضبط‌شده (فید اصلی ۵۵ مورد، SWR Aktuell با ۵۸ مورد، بادن-وورتمبرگ ۷۷ مورد) به‌علاوهٔ سه صفحهٔ مقالهٔ واقعی (یک مقالهٔ خبری RLP، یک مقالهٔ اشتوتگارت با دو نویسنده و یک صفحهٔ ویدیو) را تجزیه می‌کند
- `tests/test_live.py` — درخواست‌های زندهٔ محتاطانه به swr.de

تست‌ها: ۳۲/۳۲ سبز (۲۳ آفلاین + ۹ زنده، ۲۰۲۶-۱۱-۳۰).

## مجوز

[PolyForm Noncommercial 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0/) — رایگان برای استفادهٔ شخصی و غیرتجاری؛ استفادهٔ تجاری نیازمند مجوز جداگانه است (به LICENSE نگاه کنید).

---

Built by [Mohammad Abbasi](https://github.com/mohammad-abbasi-sh) — [Almanibama](https://almanibama.ir) · [mabbasi.ir](https://mabbasi.ir)
