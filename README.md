# クレジットカードおすすめ比較
Japanese credit card recommendation website with AdSense and auto-updating data.

## Setup
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python app.py
```

Visit [https://japanese-ccr.onrender.com](https://japanese-ccr.onrender.com)

## Features
- Interactive recommendation quiz
- Credit card database (JSON, auto-updatable)
- Google AdSense integration
- Data update scripts (scrape + manual edit)
- Mobile-responsive Japanese UI

## Affiliate (ASP) monetization
Application links run through `/go/<card_id>` (tracked, `robots.txt`-excluded) and
read `data/affiliate_links.json`. To switch a card to a real ASP tracking link:
1. Register with an ASP (A8.net, アクセストレード, etc.) and apply to the card program.
2. Paste the tracking URL into `tracking.<asp>` for that card in `data/affiliate_links.json`.
3. Set that card's `active` to the ASP key (e.g. `"a8"`). Commit + push — done.

`active: ""` falls back to the official site URL in `cards.json`.
Click analytics: `GET /api/clicks` (aggregated, no personal data).
Regenerate slots after adding cards: `python scripts/gen_affiliate_links.py`

## Articles & SEO (2026-12)
- 12 original comparison articles live under `/articles` — content in `data/articles/*.html`,
  metadata (title, description, FAQ, related cards) in `data/articles.json`. Add an article by
  dropping a new `.html` file + a matching JSON entry; routes, sitemap and TOC are automatic.
- `/sitemap.xml` (dynamic: 5 static pages + 29 cards + 12 articles, with lastmod) and
  `/robots.txt` (allows Mediapartners-Google / AdsBot-Google, disallows `/go/`, sitemap ref).
- Structured data: `Article`+`BreadcrumbList`+`FAQPage` on articles, `Product`+`BreadcrumbList`
  on card pages, `ItemList`/`WebSite` on index and lists. Canonical + OG tags on every page.
- Set the canonical domain with the `SITE_URL` env var (default `https://japanese-ccr.onrender.com`).

## Verification scripts
```bash
python tests/test_app.py            # app logic (7 tests)
python scripts/verify_seo.py        # 276 SEO assertions, in-process
python scripts/verify_seo.py --live http://127.0.0.1:5051   # against a running server
python scripts/verify_urls.py       # re-check all 29 card URLs (needs internet)
```
ASP application steps: see `ASP_APPLICATION.md`.
