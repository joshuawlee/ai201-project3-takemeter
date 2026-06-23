"""
collect_data.py — Collect r/soccer posts and comments for TakeMeter labeling.

Uses Reddit's public JSON API (no authentication required).
Targets three label types: analysis, hot_take, reaction.

Output: data/raw_posts.csv with columns:
  text, source, url, label (empty), notes (empty)

Usage:
  python scripts/collect_data.py

Rate-limits to ~1 request/second to stay within Reddit's unauthenticated limits.
"""

import csv
import time
import requests
import os
import sys

HEADERS = {
    "User-Agent": "TakeMeter/1.0 academic-research-classifier (non-commercial)"
}
OUTPUT_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "raw_posts.csv")

MIN_LEN = 40     # chars — skip one-word reactions and link-only posts
MAX_LEN = 600    # chars — keep examples short enough for a classifier


def reddit_get(url, params=None):
    """GET a Reddit JSON endpoint, return parsed JSON, sleep 1s."""
    time.sleep(1.0)
    resp = requests.get(url, headers=HEADERS, params=params, timeout=15)
    resp.raise_for_status()
    return resp.json()


def extract_posts(listing_json):
    """Pull post selftext + title from a /r/soccer listing JSON response."""
    posts = []
    for child in listing_json["data"]["children"]:
        d = child["data"]
        # Use selftext if available, otherwise just the title
        text = d.get("selftext", "").strip()
        title = d.get("title", "").strip()
        url = "https://reddit.com" + d.get("permalink", "")

        if text and len(text) >= MIN_LEN and len(text) <= MAX_LEN:
            posts.append({"text": text, "source": "post_body", "url": url})
        elif title and len(title) >= MIN_LEN and not text:
            # Title-only posts that are long enough — often hot_takes
            posts.append({"text": title, "source": "post_title", "url": url})
    return posts


def fetch_search(query, sort="top", time_filter="year", limit=100):
    """Search r/soccer for posts matching a query."""
    url = "https://www.reddit.com/r/soccer/search.json"
    params = {
        "q": query,
        "restrict_sr": "1",
        "sort": sort,
        "t": time_filter,
        "limit": limit,
    }
    data = reddit_get(url, params)
    return extract_posts(data)


def fetch_listing(sort="hot", limit=100, after=None):
    """Fetch posts from r/soccer sorted feed."""
    url = f"https://www.reddit.com/r/soccer/{sort}.json"
    params = {"limit": limit}
    if after:
        params["after"] = after
    data = reddit_get(url, params)
    return extract_posts(data), data["data"].get("after")


def fetch_post_comments(post_url, limit=50):
    """Fetch top-level comments from a post URL."""
    comments = []
    # Convert permalink to JSON endpoint
    json_url = f"https://www.reddit.com{post_url}.json"
    try:
        data = reddit_get(json_url, params={"limit": limit, "sort": "top"})
    except Exception as e:
        print(f"  Warning: could not fetch comments for {post_url}: {e}")
        return []

    if len(data) < 2:
        return []

    for child in data[1]["data"]["children"]:
        if child.get("kind") != "t1":  # skip non-comment items
            continue
        body = child["data"].get("body", "").strip()
        if (
            MIN_LEN <= len(body) <= MAX_LEN
            and body not in ("[deleted]", "[removed]")
        ):
            url = "https://reddit.com" + child["data"].get("permalink", "")
            comments.append({"text": body, "source": "comment", "url": url})
    return comments


def deduplicate(records):
    """Remove exact-text duplicates."""
    seen = set()
    out = []
    for r in records:
        key = r["text"].strip().lower()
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
            writer.writerow(
                {"text": r["text"], "source": r["source"], "url": r["url"],
                 "label": "", "notes": ""}
            )


# ── Collection strategies per label type ─────────────────────────────────────

def collect_reaction_candidates():
    """
    Reactions live in match thread comments.
    Search for 'match thread' posts and pull their top comments.
    """
    print("\n[1/3] Collecting REACTION candidates (match thread comments)...")
    candidates = []

    # Search for match thread posts
    search_results = fetch_search("match thread", sort="top", time_filter="year", limit=25)
    print(f"  Found {len(search_results)} match-thread posts to mine for comments")

    # Fetch top comments from each match thread
    comment_targets = []
    url = "https://www.reddit.com/r/soccer/search.json"
    params = {"q": "match thread", "restrict_sr": "1", "sort": "top", "t": "year", "limit": 25}
    try:
        data = reddit_get(url, params)
        for child in data["data"]["children"]:
            permalink = child["data"].get("permalink", "")
            if permalink:
                comment_targets.append(permalink)
    except Exception as e:
        print(f"  Warning fetching match thread list: {e}")

    for permalink in comment_targets[:15]:  # cap at 15 threads to limit requests
        comments = fetch_post_comments(permalink, limit=30)
        candidates.extend(comments)
        print(f"  +{len(comments)} comments from {permalink[:60]}")

    # Also get comments from "final whistle" / result posts
    for query in ["final whistle", "full time", "FT result", "we won", "we lost"]:
        posts = fetch_search(query, sort="top", time_filter="year", limit=15)
        # Take the titles — they're often pure reactions
        candidates.extend(posts)

    return candidates


def collect_hot_take_candidates():
    """
    Hot takes appear in opinion/discussion posts and opinionated comments.
    """
    print("\n[2/3] Collecting HOT TAKE candidates...")
    candidates = []

    queries = [
        "unpopular opinion",
        "change my mind",
        "controversial take",
        "fight me",
        "overrated",
        "underrated",
        "most overrated player",
        "will never win",
        "is the best ever",
        "is not that good",
        "worst manager",
        "best league in the world",
        "is finished",
    ]

    for query in queries:
        posts = fetch_search(query, sort="top", time_filter="year", limit=20)
        candidates.extend(posts)
        print(f"  '{query}': {len(posts)} candidates")

    # Also grab hot listing posts — many are opinionated short takes
    hot_posts, _ = fetch_listing("hot", limit=100)
    candidates.extend(hot_posts)

    return candidates


def collect_analysis_candidates():
    """
    Analysis posts use stats, tactics, and structured arguments.
    """
    print("\n[3/3] Collecting ANALYSIS candidates...")
    candidates = []

    queries = [
        "xG analysis",
        "tactical breakdown",
        "statistics show",
        "data suggests",
        "pressing metrics",
        "formation analysis",
        "PPDA",
        "touch map",
        "heat map analysis",
        "progressive passes",
        "defensive line",
        "tactical discussion",
        "xA analysis",
        "possession stats",
        "football tactics",
    ]

    for query in queries:
        posts = fetch_search(query, sort="top", time_filter="year", limit=20)
        candidates.extend(posts)
        print(f"  '{query}': {len(posts)} candidates")

    return candidates


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    print("=" * 60)
    print("TakeMeter — r/soccer data collection")
    print("=" * 60)
    print(f"Output: {os.path.abspath(OUTPUT_PATH)}")
    print("Min length: {} chars  |  Max length: {} chars".format(MIN_LEN, MAX_LEN))

    all_records = []

    try:
        all_records.extend(collect_reaction_candidates())
    except Exception as e:
        print(f"Error in reaction collection: {e}")

    try:
        all_records.extend(collect_hot_take_candidates())
    except Exception as e:
        print(f"Error in hot_take collection: {e}")

    try:
        all_records.extend(collect_analysis_candidates())
    except Exception as e:
        print(f"Error in analysis collection: {e}")

    print(f"\nRaw records before dedup: {len(all_records)}")
    all_records = deduplicate(all_records)
    print(f"After deduplication: {len(all_records)}")

    write_csv(all_records, OUTPUT_PATH)
    print(f"\nSaved {len(all_records)} records to {OUTPUT_PATH}")
    print("\nNext step: run scripts/prelabel.py to get Groq-suggested labels,")
    print("then manually review and correct every label.")


if __name__ == "__main__":
    main()
