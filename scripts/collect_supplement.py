"""
collect_supplement.py — Targeted collection for analysis and hot_take content.

The first collection run got mostly reactions (match thread comments).
This script specifically hunts for opinionated debate and tactical analysis
by visiting different types of threads.

Appends to data/raw_posts.csv (won't re-add duplicates).

Usage:
  python3 scripts/collect_supplement.py
"""

import csv
import os
import re
import time

import requests
from bs4 import BeautifulSoup

BASE = "https://old.reddit.com"
OUTPUT_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "raw_posts.csv")

MIN_LEN, MAX_LEN = 60, 600

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
})


def get(url, params=None, delay=2.0):
    time.sleep(delay)
    try:
        r = SESSION.get(url, params=params, timeout=15)
        r.raise_for_status()
        return BeautifulSoup(r.text, "html.parser")
    except Exception as e:
        print(f"  Warning: {url[:60]} → {e}")
        return None


def keep(text):
    if not text:
        return False
    t = text.strip()
    return (
        MIN_LEN <= len(t) <= MAX_LEN
        and t not in ("[deleted]", "[removed]")
        and not t.startswith("http")
        and "I am a bot" not in t
        and "automoderator" not in t.lower()
    )


def extract_comments(soup, limit=40):
    texts = []
    for thing in soup.select("div.thing.comment"):
        body = thing.select_one("div.usertext-body div.md")
        if not body:
            continue
        text = body.get_text(separator=" ", strip=True)
        if keep(text):
            texts.append(text)
        if len(texts) >= limit:
            break
    return texts


def extract_selftext(soup):
    body = soup.select_one("div.usertext-body div.md")
    if not body:
        return None
    text = body.get_text(separator=" ", strip=True)
    return text if keep(text) else None


def load_existing_texts():
    if not os.path.exists(OUTPUT_PATH):
        return set()
    with open(OUTPUT_PATH, encoding="utf-8") as f:
        return {r["text"][:120].lower() for r in csv.DictReader(f)}


def append_csv(new_records, existing_texts):
    added = 0
    file_exists = os.path.exists(OUTPUT_PATH) and os.path.getsize(OUTPUT_PATH) > 0
    with open(OUTPUT_PATH, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["text", "source", "url", "label", "notes"])
        if not file_exists:
            writer.writeheader()
        for r in new_records:
            key = r["text"][:120].lower()
            if key not in existing_texts:
                writer.writerow({"text": r["text"], "source": r["source"],
                                 "url": r["url"], "label": "", "notes": ""})
                existing_texts.add(key)
                added += 1
    return added


def paginate_listing(sort, time_filter=None, max_pages=6):
    url = f"{BASE}/r/soccer/{sort}/"
    params = {}
    if time_filter:
        params["t"] = time_filter
    posts = []
    for page in range(max_pages):
        soup = get(url, params)
        if not soup:
            break
        for thing in soup.select("div.thing[data-fullname^='t3_']"):
            title_a = thing.find("a", class_="title")
            permalink = thing.get("data-permalink", "")
            if not title_a or not permalink:
                continue
            title = title_a.get_text(strip=True)
            classes = thing.get("class", [])
            posts.append({
                "title": title,
                "url": BASE + permalink,
                "permalink": permalink,
                "is_self": "self" in classes,
                "is_match_thread": bool(re.search(r"match\s*thread", title, re.IGNORECASE)),
            })
        next_btn = soup.select_one("span.next-button a")
        if not next_btn:
            break
        href = next_btn.get("href", "")
        if "after=" in href:
            params["after"] = href.split("after=")[1].split("&")[0]
            if "count=" in href:
                params["count"] = href.split("count=")[1].split("&")[0]
        else:
            break
    return posts


def fetch_thread(url, source_tag, limit=50):
    soup = get(url)
    if not soup:
        return []
    comments = extract_comments(soup, limit=limit)
    selftext = extract_selftext(soup)
    records = [{"text": t, "source": source_tag, "url": url} for t in comments]
    if selftext:
        records.append({"text": selftext, "source": source_tag + "_body", "url": url})
    return records


def main():
    print("=" * 60)
    print("TakeMeter — Supplemental collection (hot_take + analysis)")
    print("=" * 60)

    SESSION.get(f"{BASE}/r/soccer/", timeout=10)
    time.sleep(1.5)

    existing = load_existing_texts()
    print(f"Existing unique texts: {len(existing)}")

    new_records = []

    # ── 1. Controversial posts → comment debates → hot_takes ──────────────
    print("\n[1/5] Controversial listing — comment debates (HOT_TAKE target)...")
    controversial_posts = paginate_listing("controversial", "year", max_pages=8)
    non_match = [p for p in controversial_posts if not p["is_match_thread"]]
    print(f"  {len(non_match)} non-match controversial posts found")
    for p in non_match[:25]:
        records = fetch_thread(p["url"], "controversial_comment", limit=30)
        new_records.extend(records)
        print(f"  {p['title'][:55]}: {len(records)} records")

    # ── 2. Self-posts from controversial listing → body + comments ─────────
    print("\n[2/5] Self-posts from controversial listing...")
    self_posts = [p for p in controversial_posts if p["is_self"]]
    print(f"  {len(self_posts)} self-posts found")
    for p in self_posts[:20]:
        records = fetch_thread(p["url"], "controversial_selfpost", limit=25)
        new_records.extend(records)
        if records:
            print(f"  {p['title'][:55]}: {len(records)} records")

    # ── 3. Related subreddits with more opinionated discourse ─────────────
    print("\n[3/5] Related subreddits (r/PremierLeague, r/soccer top self-posts)...")
    for sub, sort, tf in [
        ("PremierLeague", "top", "year"),
        ("Barca",         "controversial", "year"),
        ("realmadrid",    "controversial", "year"),
        ("chelseafc",     "controversial", "year"),
        ("LiverpoolFC",   "controversial", "year"),
    ]:
        url = f"{BASE}/r/{sub}/{sort}/"
        params = {"t": tf} if tf else {}
        soup = get(url, params)
        if not soup:
            continue
        posts = []
        for thing in soup.select("div.thing[data-fullname^='t3_']"):
            title_a = thing.find("a", class_="title")
            permalink = thing.get("data-permalink", "")
            if not title_a or not permalink:
                continue
            classes = thing.get("class", [])
            posts.append({
                "title": title_a.get_text(strip=True),
                "url": BASE + permalink,
                "is_self": "self" in classes,
                "is_match_thread": False,
            })
        print(f"  r/{sub}: {len(posts)} posts")
        # visit top 8 non-match self/link posts for comments
        for p in posts[:8]:
            records = fetch_thread(p["url"], f"r_{sub}_comment", limit=20)
            new_records.extend(records)

    # ── 4. r/soccer hot posts right now (World Cup 2026 discourse) ────────
    print("\n[4/5] Current hot posts (World Cup 2026 discussion)...")
    hot_posts = paginate_listing("hot", max_pages=5)
    wc_posts = [p for p in hot_posts if not p["is_match_thread"]]
    print(f"  {len(wc_posts)} non-match hot posts")
    for p in wc_posts[:20]:
        records = fetch_thread(p["url"], "hot_comment", limit=25)
        new_records.extend(records)

    # ── 5. Rising and new self-posts ──────────────────────────────────────
    print("\n[5/5] Rising posts...")
    rising_posts = paginate_listing("rising", max_pages=3)
    for p in rising_posts:
        if p["is_self"] and not p["is_match_thread"]:
            records = fetch_thread(p["url"], "rising_selfpost", limit=20)
            new_records.extend(records)

    # Deduplicate new records among themselves first
    seen = set()
    deduped = []
    for r in new_records:
        k = r["text"][:120].lower()
        if k not in seen:
            seen.add(k)
            deduped.append(r)
    print(f"\nNew records collected: {len(new_records)} → {len(deduped)} after dedup")

    added = append_csv(deduped, existing)
    print(f"Added {added} new unique rows to {OUTPUT_PATH}")
    print(f"Total rows in file now: {len(existing)}")


if __name__ == "__main__":
    main()
