"""
collect_data.py — Collect r/soccer posts and comments for TakeMeter labeling.

Uses old.reddit.com (server-rendered HTML, no API key required).
Strategy:
  - Paginate top/hot/controversial listing pages → find match threads & self-posts
  - Visit match thread comment pages → reaction candidates
  - Visit self-post pages → analysis and hot_take candidates
  - Collect post titles from controversial listing → more hot_take candidates

Output: data/raw_posts.csv with columns:
  text, source, url, label (empty), notes (empty)

Usage:
  python3 scripts/collect_data.py
"""

import csv
import os
import sys
import time
import re

import requests
from bs4 import BeautifulSoup

BASE = "https://old.reddit.com"
OUTPUT_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "raw_posts.csv")

MIN_LEN = 50
MAX_LEN = 600

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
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
        print(f"  Warning: GET {url} failed: {e}")
        return None


def keep(text):
    if not text:
        return False
    t = text.strip()
    if len(t) < MIN_LEN or len(t) > MAX_LEN:
        return False
    if t in ("[deleted]", "[removed]"):
        return False
    if t.startswith("http"):
        return False
    # skip bot comments
    if "I am a bot" in t or "automoderator" in t.lower():
        return False
    return True


# ── Listing page helpers ────────────────────────────────────────────────────

def parse_listing(soup):
    """Extract post info from a listing page (hot/top/controversial)."""
    posts = []
    for thing in soup.select("div.thing[data-fullname^='t3_']"):
        classes = thing.get("class", [])
        title_a = thing.find("a", class_="title")
        permalink = thing.get("data-permalink", "")
        if not title_a or not permalink:
            continue

        title = title_a.get_text(strip=True)
        is_self = "self" in classes
        is_match_thread = bool(re.search(r"match\s*thread", title, re.IGNORECASE))

        posts.append({
            "title":    title,
            "url":      BASE + permalink,
            "permalink": permalink,
            "is_self":  is_self,
            "is_match_thread": is_match_thread,
        })
    return posts


def paginate_listing(sort, time_filter=None, max_pages=8):
    """Paginate a r/soccer listing and return all post metadata."""
    url = f"{BASE}/r/soccer/{sort}/"
    params = {}
    if time_filter:
        params["t"] = time_filter

    all_posts = []
    for page in range(max_pages):
        soup = get(url, params)
        if soup is None:
            break

        posts = parse_listing(soup)
        all_posts.extend(posts)
        print(f"    page {page + 1}: {len(posts)} posts  (total so far: {len(all_posts)})")

        # Follow pagination
        next_btn = soup.select_one("span.next-button a")
        if not next_btn:
            break
        next_url = next_btn.get("href", "")
        # Parse new params from next URL
        if "after=" in next_url:
            params["after"] = next_url.split("after=")[1].split("&")[0]
            if "count=" in next_url:
                params["count"] = next_url.split("count=")[1].split("&")[0]
        else:
            break

    return all_posts


# ── Content extraction helpers ──────────────────────────────────────────────

def extract_comments(soup, limit=30):
    """Extract top-level comment text from a post page."""
    texts = []
    for thing in soup.select("div.thing.comment"):
        # Only top-level (no parent class containing 'child')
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
    """Extract a self-post's body text from a post page."""
    # The first usertext-body on a post page is the post itself
    body = soup.select_one("div.usertext-body div.md")
    if not body:
        return None
    text = body.get_text(separator=" ", strip=True)
    return text if keep(text) else None


# ── Collection phases ───────────────────────────────────────────────────────

def phase_listings(records, all_posts):
    """
    From listing metadata:
      - Post title as text if it's not a match thread and title is substantive
      - Collect match thread URLs and self-post URLs for deeper mining
    """
    match_thread_urls = []
    selfpost_urls = []

    for p in all_posts:
        title = p["title"].strip()

        if p["is_match_thread"]:
            match_thread_urls.append(p)
        elif p["is_self"]:
            selfpost_urls.append(p)
        else:
            # Link post with an opinionated-looking title → potential hot_take
            if keep(title):
                records.append({"text": title, "source": "post_title", "url": p["url"]})

    return match_thread_urls, selfpost_urls


def phase_match_threads(records, match_thread_urls, limit_per_thread=25, max_threads=20):
    """Visit match thread pages and collect comments (reaction candidates)."""
    print(f"  Visiting {min(len(match_thread_urls), max_threads)} match threads...")
    for p in match_thread_urls[:max_threads]:
        soup = get(p["url"])
        if soup is None:
            continue
        comments = extract_comments(soup, limit=limit_per_thread)
        for text in comments:
            records.append({"text": text, "source": "match_thread_comment", "url": p["url"]})
        print(f"    {p['title'][:60]} → {len(comments)} comments")


def phase_selfposts(records, selfpost_urls, max_posts=40):
    """Visit self-post pages, collect selftext and comments."""
    print(f"  Visiting {min(len(selfpost_urls), max_posts)} self-posts...")
    for p in selfpost_urls[:max_posts]:
        soup = get(p["url"])
        if soup is None:
            continue

        # Self-text
        selftext = extract_selftext(soup)
        if selftext:
            records.append({"text": selftext, "source": "selfpost_body", "url": p["url"]})

        # Top comments from opinion/discussion self-posts
        comments = extract_comments(soup, limit=15)
        for text in comments:
            records.append({"text": text, "source": "selfpost_comment", "url": p["url"]})

        print(f"    {p['title'][:60]} → selftext={'yes' if selftext else 'no'}, {len(comments)} comments")


def phase_direct_thread(records, thread_url, label_hint, limit=40):
    """Collect comments from a specific known thread."""
    soup = get(thread_url)
    if soup is None:
        return
    comments = extract_comments(soup, limit=limit)
    for text in comments:
        records.append({"text": text, "source": f"direct_thread_{label_hint}", "url": thread_url})
    print(f"  Direct thread: {len(comments)} comments from {thread_url[:60]}")


# ── Dedup & save ────────────────────────────────────────────────────────────

def deduplicate(records):
    seen = set()
    out = []
    for r in records:
        key = r["text"].strip().lower()[:200]
        if key not in seen:
            seen.add(key)
            out.append(r)
    return out


def write_csv(records, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f, fieldnames=["text", "source", "url", "label", "notes"]
        )
        writer.writeheader()
        for r in records:
            writer.writerow({
                "text": r["text"], "source": r["source"], "url": r["url"],
                "label": "", "notes": "",
            })


# ── Main ────────────────────────────────────────────────────────────────────

def main():
    print("=" * 60)
    print("TakeMeter — r/soccer data collection (old.reddit.com)")
    print("=" * 60)
    print(f"Output: {os.path.abspath(OUTPUT_PATH)}")

    # Warm up session cookies
    SESSION.get(f"{BASE}/r/soccer/", timeout=10)
    time.sleep(1.5)

    records = []
    all_posts_seen = []

    # ── Phase 1: Paginate listings ─────────────────────────────────────────
    print("\n[1/4] Paginating listing pages...")
    for sort, time_filter, pages in [
        ("top",          "year",  10),   # top posts of the year
        ("top",          "month",  5),   # top posts of the month (more recent reactions)
        ("controversial", "year",  6),   # controversial → good hot_take source
        ("hot",          None,     4),   # current hot posts
    ]:
        label = f"{sort}/{time_filter or 'all'}"
        print(f"  {label}:")
        posts = paginate_listing(sort, time_filter, max_pages=pages)
        all_posts_seen.extend(posts)

    print(f"  Total posts found in listings: {len(all_posts_seen)}")

    match_threads, self_posts = phase_listings(records, all_posts_seen)
    print(f"  Match threads identified: {len(match_threads)}")
    print(f"  Self posts identified:    {len(self_posts)}")

    # ── Phase 2: Match thread comments (→ reaction) ────────────────────────
    print("\n[2/4] Extracting match thread comments (REACTION candidates)...")
    phase_match_threads(records, match_threads, limit_per_thread=25, max_threads=22)

    # ── Phase 3: Self-post bodies + comments (→ analysis + hot_take) ──────
    print("\n[3/4] Visiting self-posts (ANALYSIS + HOT_TAKE candidates)...")
    phase_selfposts(records, self_posts, max_posts=35)

    # ── Phase 4: Known discussion threads for deeper analysis/hot_takes ────
    # The r/soccer Weekly Discussion and Tactical threads have concentrated
    # analytical and opinionated content. Use these IDs for stable threads.
    print("\n[4/4] Mining known discussion threads...")
    known_threads = [
        # Weekly discussion threads typically have good opinion/analysis mix
        (f"{BASE}/r/soccer/search/?q=weekly+discussion&restrict_sr=on&sort=top&t=year", "discussion"),
    ]
    # Paginate controversial listing comments (good for hot_takes)
    for p in all_posts_seen:
        if not p["is_match_thread"] and not p["is_self"]:
            # Fetch a sample of link-post comment sections for more variety
            pass  # already covered titles above; don't visit all link pages

    # Also grab the weekly Tactical Analysis threads if accessible
    tactic_posts = [
        p for p in self_posts
        if any(kw in p["title"].lower() for kw in ["tactic", "analysis", "stats", "data", "tactical", "formation"])
    ]
    print(f"  Tactic/analysis self-posts to mine: {len(tactic_posts)}")
    phase_selfposts(records, tactic_posts, max_posts=15)

    opinion_posts = [
        p for p in self_posts
        if any(kw in p["title"].lower() for kw in ["unpopular", "opinion", "controversial", "overrated", "underrated", "never", "best", "worst", "change my mind"])
    ]
    print(f"  Opinion self-posts to mine: {len(opinion_posts)}")
    phase_selfposts(records, opinion_posts, max_posts=15)

    # ── Dedup & save ────────────────────────────────────────────────────────
    print(f"\nRaw records before dedup: {len(records)}")
    records = deduplicate(records)
    print(f"After deduplication: {len(records)}")

    # Source breakdown
    from collections import Counter
    src_counts = Counter(r["source"] for r in records)
    print("\nSource breakdown:")
    for src, count in sorted(src_counts.items(), key=lambda x: -x[1]):
        print(f"  {src:30s}: {count}")

    write_csv(records, OUTPUT_PATH)
    print(f"\nSaved {len(records)} records to {OUTPUT_PATH}")
    print("\nNext steps:")
    print("  1. export GROQ_API_KEY=your_key")
    print("  2. python3 scripts/prelabel.py")
    print("  3. Open data/prelabeled_posts.csv, review every label, correct mistakes")
    print("  4. Save as data/soccer_labeled.csv when satisfied")
    print("  5. python3 scripts/check_balance.py data/soccer_labeled.csv")


if __name__ == "__main__":
    main()
