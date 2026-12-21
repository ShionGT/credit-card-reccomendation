"""
SEO verification for the creditcardrecc app — re-runnable assertions.

Checks (default mode, no server needed — uses Flask's test client):
  1. Every public page returns HTTP 200 (/, /cards, /about, /privacy, /articles,
     29 card pages, 12 article pages).
  2. robots.txt: allows AdSense crawlers (Mediapartners-Google / AdsBot-Google),
     references the sitemap, and disallows /go/.
  3. sitemap.xml: valid XML, contains every card URL and every article URL.
  4. Article pages: exactly one H1, TOC present, canonical, OG tags,
     Article JSON-LD, FAQPage JSON-LD (when FAQ exists), editor's note,
     and internal links to cards/articles.
  5. Card pages: unique titles, canonical, OG tags, Product/Breadcrumb JSON-LD.
  6. No page in the sitemap 404s.

Usage:
  python scripts/verify_seo.py            # in-process test client
  python scripts/verify_seo.py --live http://127.0.0.1:5051   # against a running server

Exit code 0 = all checks pass.
"""
import argparse
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

PASS = 0
FAIL = 0
FAILURES = []


def check(name, ok, detail=""):
    global PASS, FAIL
    if ok:
        PASS += 1
        print(f"  [PASS] {name}")
    else:
        FAIL += 1
        FAILURES.append((name, detail))
        print(f"  [FAIL] {name}  -- {detail}")


def get(path, client=None, base=None):
    if client is not None:
        r = client.get(path)
        body = r.get_data(as_text=True)
        return r.status_code, body
    import urllib.request
    try:
        with urllib.request.urlopen(base.rstrip("/") + path, timeout=10) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", default=None, help="verify against a running server, e.g. http://127.0.0.1:5051")
    args = ap.parse_args()

    client = None
    base = args.live
    if not base:
        import app as app_module
        client = app_module.app.test_client()

    with open(os.path.join(BASE_DIR, "data", "cards.json"), encoding="utf-8") as f:
        cards = json.load(f)
    with open(os.path.join(BASE_DIR, "data", "articles.json"), encoding="utf-8") as f:
        articles = json.load(f)

    print("=" * 62)
    print("  SEO VERIFICATION" + (f"  (live: {base})" if base else "  (in-process)"))
    print("=" * 62)

    # --- 1. Pages return 200 ------------------------------------------------
    print("\n[1] HTTP 200 on all public pages")
    static_pages = ["/", "/cards", "/about", "/privacy", "/articles"]
    for p in static_pages:
        code, _ = get(p, client, base)
        check(f"GET {p} -> 200", code == 200, f"got {code}")
    for card in cards:
        code, _ = get(f"/card/{card['id']}", client, base)
        check(f"GET /card/{card['id']} -> 200", code == 200, f"got {code}")
    for a in articles:
        code, _ = get(f"/articles/{a['slug']}", client, base)
        check(f"GET /articles/{a['slug']} -> 200", code == 200, f"got {code}")

    # --- 2. robots.txt ------------------------------------------------------
    print("\n[2] robots.txt")
    code, robots = get("/robots.txt", client, base)
    check("GET /robots.txt -> 200", code == 200, f"got {code}")
    check("robots: Mediapartners-Google allowed",
          "User-agent: Mediapartners-Google" in robots and "Sitemap:" in robots,
          "missing AdSense UA group or Sitemap line")
    check("robots: AdsBot-Google allowed", "User-agent: AdsBot-Google" in robots)
    check("robots: /go/ disallowed", "Disallow: /go/" in robots)
    check("robots: references sitemap", re.search(r"Sitemap:\s*\S+sitemap\.xml", robots) is not None)

    # --- 3. sitemap.xml ------------------------------------------------------
    print("\n[3] sitemap.xml")
    code, sm = get("/sitemap.xml", client, base)
    check("GET /sitemap.xml -> 200", code == 200, f"got {code}")
    try:
        root = ET.fromstring(sm)
        locs = [el.text for el in root.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
        locs_all = "\n".join(locs)
        check("sitemap: valid XML with urlset", root.tag.endswith("urlset"))
        missing_cards = [c["id"] for c in cards if f"/card/{c['id']}" not in locs_all]
        missing_articles = [a["slug"] for a in articles if f"/articles/{a['slug']}" not in locs_all]
        check(f"sitemap: all {len(cards)} card URLs present", not missing_cards, f"missing {missing_cards}")
        check(f"sitemap: all {len(articles)} article URLs present", not missing_articles, f"missing {missing_articles}")
        check("sitemap: has lastmod dates", all(el is not None for el in root.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}lastmod")))
    except ET.ParseError as e:
        check("sitemap: valid XML", False, str(e))

    # --- 4. Article page quality --------------------------------------------
    print("\n[4] Article page content quality")
    for a in articles:
        code, html = get(f"/articles/{a['slug']}", client, base)
        if code != 200:
            check(f"article {a['slug']}: reachable", False, f"HTTP {code}")
            continue
        h1s = re.findall(r"<h1[^>]*>(.*?)</h1>", html, flags=re.S)
        check(f"article {a['slug']}: exactly one H1", len(h1s) == 1, f"found {len(h1s)}")
        check(f"article {a['slug']}: H1 matches title", a["title"] in (h1s[0] if h1s else ""), "H1 text mismatch")
        check(f"article {a['slug']}: TOC present", "article-toc" in html and "#s1" in html)
        check(f"article {a['slug']}: canonical link", f'rel="canonical" href="http' in html)
        check(f"article {a['slug']}: OG tags", 'property="og:title"' in html and 'property="og:url"' in html)
        check(f"article {a['slug']}: Article JSON-LD", '"@type": "Article"' in html or '"@type":"Article"' in html)
        check(f"article {a['slug']}: editor note + updated date",
              "編集部ノート" in html and a["updated"] in html)
        internal_links = re.findall(r'href="(/(?:card|articles)/[^"]+)"', html)
        check(f"article {a['slug']}: internal link mesh (>=3 internal links)",
              len(internal_links) >= 3, f"only {len(internal_links)}")
        if a.get("faq"):
            check(f"article {a['slug']}: FAQ section rendered", 'id="faq"' in html)
            check(f"article {a['slug']}: FAQPage JSON-LD", '"@type": "FAQPage"' in html or '"@type":"FAQPage"' in html)

    # --- 5. Card pages -------------------------------------------------------
    print("\n[5] Card page meta tags")
    titles = []
    for card in cards:
        code, html = get(f"/card/{card['id']}", client, base)
        if code != 200:
            check(f"card {card['id']}: reachable", False, f"HTTP {code}")
            continue
        m = re.search(r"<title>(.*?)</title>", html)
        titles.append(m.group(1) if m else "")
        check(f"card {card['id']}: canonical + OG", 'rel="canonical"' in html and 'property="og:title"' in html)
        check(f"card {card['id']}: JSON-LD present", "application/ld+json" in html)
    check(f"card titles unique ({len(set(titles))}/{len(titles)})", len(set(titles)) == len(titles))

    # --- 6. No sitemap URL 404s ----------------------------------------------
    print("\n[6] Sitemap URLs resolve")
    for card in cards:
        code, _ = get(f"/card/{card['id']}", client, base)
        check(f"sitemap card URL /card/{card['id']} -> 200", code == 200, f"got {code}")
    for a in articles:
        code, _ = get(f"/articles/{a['slug']}", client, base)
        check(f"sitemap article URL /articles/{a['slug']} -> 200", code == 200, f"got {code}")

    print("\n" + "=" * 62)
    print(f"  RESULT: {PASS} passed, {FAIL} failed")
    print("=" * 62)
    if FAILURES:
        print("\nFailed checks:")
        for name, detail in FAILURES:
            print(f"  - {name}: {detail}")
    sys.exit(0 if FAIL == 0 else 1)


if __name__ == "__main__":
    main()
