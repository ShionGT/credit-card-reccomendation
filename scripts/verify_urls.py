"""
URL verification for data/cards.json — re-runnable health check.

Checks every card's affiliate_url/official_url with a realistic browser
User-Agent, follows redirects, and reports the FINAL HTTP status + final URL.

Usage:
    python scripts/verify_urls.py [--out results.json]

Exit code 0 = all URLs reachable (2xx), 1 = at least one non-2xx/blocked.
"""
import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import requests

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARDS_FILE = os.path.join(BASE_DIR, "data", "cards.json")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "ja-JP,ja;q=0.9,en-US;q=0.8,en;q=0.7",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
}

BLOCKED_CODES = {403, 406, 412, 418, 429, 503, 999}


def check(url: str) -> dict:
    result = {"url": url, "status": None, "final_url": url, "method": "GET", "ok": False, "note": ""}
    try:
        r = requests.get(url, headers=HEADERS, timeout=30, allow_redirects=True)
        result["status"] = r.status_code
        result["final_url"] = r.url
        if r.status_code < 300:
            result["ok"] = True
        elif r.status_code in BLOCKED_CODES:
            result["note"] = "likely bot-blocked (valid for real browsers)"
        return result
    except requests.RequestException as e:
        result["note"] = f"request error: {type(e).__name__}: {e}"
        return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None, help="write JSON results here")
    args = ap.parse_args()

    with open(CARDS_FILE, "r", encoding="utf-8") as f:
        cards = json.load(f)

    targets = []
    for c in cards:
        url = c.get("affiliate_url") or c.get("official_url")
        if not url:
            targets.append({"card_id": c["id"], "name": c["name"], "url": None,
                            "status": None, "final_url": None, "method": "n/a",
                            "ok": False, "note": "NO URL in cards.json"})
        else:
            targets.append({"card_id": c["id"], "name": c["name"], **check(url)})

    ok = sum(1 for t in targets if t["ok"])
    blocked = [t for t in targets if not t["ok"]]
    print(f"\n{'='*72}\nURL verification: {ok}/{len(targets)} reachable (HTTP 2xx)\n{'='*72}")
    for t in targets:
        mark = "OK " if t["ok"] else "!! "
        print(f"  [{mark}] {t['card_id']:26s} {str(t['status']):5s} {t['url']}")
        if not t["ok"]:
            print(f"           final={t['final_url']}  note={t['note']}")
    print(f"\nFailed/blocked: {len(blocked)}")

    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(targets, f, ensure_ascii=False, indent=2)
        print(f"Results written to {args.out}")

    sys.exit(0 if not blocked else 1)


if __name__ == "__main__":
    main()
