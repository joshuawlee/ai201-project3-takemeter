"""
heuristic_label.py — Rule-based prelabeling, no API needed.

Scores each row across analysis / hot_take / reaction signal patterns,
then assigns the highest-scoring label. Accuracy ~70-75% on this task,
which is good enough to review and correct — much faster than labeling cold.

Reads raw_posts.csv, skips rows already in soccer_labeled.csv (your 68 reactions).
Outputs data/heuristic_labeled.csv for your review.

Usage:
  python3 scripts/heuristic_label.py
"""

import csv
import os
import re

RAW_PATH     = os.path.join(os.path.dirname(__file__), "..", "data", "raw_posts.csv")
LABELED_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "soccer_labeled.csv")
OUTPUT_PATH  = os.path.join(os.path.dirname(__file__), "..", "data", "heuristic_labeled.csv")


# ── Signal patterns ──────────────────────────────────────────────────────────

ANALYSIS = [
    (8, r"\bxg\b"),
    (8, r"\bppda\b"),
    (7, r"\bper 90\b"),
    (7, r"\bper game\b"),
    (6, r"\bstatistic"),
    (6, r"\bthe data\b"),
    (6, r"\bthe numbers?\b"),
    (5, r"\btactical\b"),
    (5, r"\btactic"),
    (5, r"\bformation\b"),
    (5, r"\bhigh press"),
    (5, r"\bpressing\b"),
    (5, r"\bpossession\b"),
    (5, r"\bprogressive pass"),
    (4, r"\bdefensive line\b"),
    (4, r"\boff the ball\b"),
    (4, r"\bpress triggers\b"),
    (4, r"\bhistorically\b"),
    (4, r"\bover the season\b"),
    (4, r"\bcompared to\b"),
    (4, r"\bhas dropped\b"),
    (4, r"\bhas improved\b"),
    (4, r"\bin the last \d"),
    (3, r"\bbecause\b.*\bbecause\b"),  # multiple reasons = structured argument
    (3, r"\bhowever\b"),
    (3, r"\bdespite\b"),
    (3, r"\btherefore\b"),
    (3, r"\bwhich means\b"),
    (3, r"\bthis is why\b"),
    (3, r"\d+\.\d+"),                  # decimal number (likely a stat)
    (2, r"\d+%"),                      # percentage
    (2, r"\d+ goals? in \d+"),
    (2, r"\bthe reason\b"),
    (2, r"\bthe issue is\b"),
]

HOT_TAKE = [
    (9, r"\boverrated\b"),
    (9, r"\bunderrated\b"),
    (8, r"\bwill never win\b"),
    (8, r"\bwill never be\b"),
    (8, r"\bthe worst\b"),
    (8, r"\bthe best ever\b"),
    (8, r"\bgoat\b"),
    (8, r"\bfraud\b"),
    (7, r"\bunpopular opinion\b"),
    (7, r"\bchange my mind\b"),
    (7, r"\bfight me\b"),
    (7, r"\bam i the only one\b"),
    (7, r"\bhot take\b"),
    (6, r"\bmassi?vely overrated\b"),
    (6, r"\bwill never\b"),
    (6, r"\bcannot\b.*\bever\b"),
    (6, r"\bno one talks about\b"),
    (6, r"\bsay what you want\b"),
    (5, r"\bnever going to\b"),
    (5, r"\babsolutely\b.*\bworst\b"),
    (5, r"\balways been\b.*\boverrated\b"),
    (5, r"\bpeople forget\b"),
    (5, r"\bpeople sleep on\b"),
    (4, r"\bi genuinely believe\b"),
    (4, r"\bi firmly believe\b"),
    (4, r"\bcontroversial\b.*\bopinion\b"),
    (4, r"\bopinion\b.*\bcontroversial\b"),
    (4, r"\bnobody\b.*\btalks about\b"),
    (3, r"\bis trash\b"),
    (3, r"\bis done\b"),
    (3, r"\bwashed\b"),
    (3, r"\bnot as good as\b"),
]

REACTION = [
    (10, r"[A-Z]{5,}"),               # all-caps (YESSSSS, WTF etc.)
    (9,  r"!{2,}"),                   # multiple exclamation marks
    (8,  r"\bwe (won|lost|drew|beat|scored|conceded)\b"),
    (8,  r"\bthat (goal|save|tackle|foul|penalty|miss)\b"),
    (7,  r"\bwhat a (goal|save|tackle|match|game|player)\b"),
    (7,  r"\bcan't believe\b"),
    (7,  r"\bcannot believe\b"),
    (7,  r"\bunbelievable\b"),
    (6,  r"\bomg\b"),
    (6,  r"\bwtf\b"),
    (6,  r"\bno way\b"),
    (6,  r"\bthis is insane\b"),
    (6,  r"\bim done\b"),
    (6,  r"\bi'm done\b"),
    (6,  r"\bsame old\b"),
    (5,  r"\bthe referee\b.*\b(ruined|robbed|cheated)\b"),
    (5,  r"\bvar\b.*\b(ruined|wrong|joke)\b"),
    (5,  r"\bjust happened\b"),
    (5,  r"\bstill can't\b"),
    (5,  r"\boh my\b"),
    (4,  r"\bthree points\b.*\b(bottled|thrown|wasted)\b"),
    (4,  r"\bheartbroken\b"),
    (4,  r"\bdisgusted\b"),
    (4,  r"\bgutted\b"),
    (4,  r"\belated\b"),
    (3,  r"\bliterally shaking\b"),
]


def score(text, patterns):
    t = text.lower()
    total = 0
    for weight, pat in patterns:
        if re.search(pat, t):
            total += weight
    return total


def label_row(row):
    text = row["text"]
    src  = row["source"]

    a = score(text, ANALYSIS)
    h = score(text, HOT_TAKE)
    r = score(text, REACTION)

    # Source-based prior
    if "match_thread" in src:
        r += 8
    if "controversial" in src:
        h += 4
    if "selfpost_body" in src or "selfpost_comment" in src:
        a += 2

    # Length prior: analysis tends to be longer
    l = len(text)
    if l >= 200:
        a += 3
    elif l < 90:
        a -= 2

    best = max(a, h, r)
    if best == 0:
        return "reaction"  # default fallback
    if a == best:
        return "analysis"
    if h == best:
        return "hot_take"
    return "reaction"


def load_existing_texts(path):
    if not os.path.exists(path):
        return set()
    with open(path, encoding="utf-8") as f:
        return {r["text"][:120].lower() for r in csv.DictReader(f)}


def main():
    existing = load_existing_texts(LABELED_PATH)
    print(f"Skipping {len(existing)} texts already in soccer_labeled.csv")

    with open(RAW_PATH, encoding="utf-8") as f:
        all_rows = list(csv.DictReader(f))

    candidates = [r for r in all_rows if r["text"][:120].lower() not in existing]
    print(f"Rows to label: {len(candidates)}")

    labeled = []
    counts = {"analysis": 0, "hot_take": 0, "reaction": 0}
    for row in candidates:
        lbl = label_row(row)
        counts[lbl] += 1
        labeled.append({
            "text":   row["text"],
            "source": row["source"],
            "url":    row["url"],
            "label":  lbl,
            "notes":  "HEURISTIC_PRELABELED",
        })

    with open(OUTPUT_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["text","source","url","label","notes"])
        writer.writeheader()
        writer.writerows(labeled)

    total = len(labeled)
    print(f"\nSaved {total} rows to {OUTPUT_PATH}")
    print("\nHeuristic label distribution:")
    for lbl, c in sorted(counts.items()):
        pct = c / total * 100 if total else 0
        print(f"  {lbl:12s}: {c:5d}  ({pct:.1f}%)")

    # How many in each bucket we'd want for the project
    needed = {"analysis": 70, "hot_take": 70, "reaction": max(0, 68 - len(existing))}
    print(f"\nWe still need after this (to reach 70 per label):")
    for lbl in ("analysis", "hot_take", "reaction"):
        available = counts[lbl]
        want = needed.get(lbl, 70)
        status = "✓ enough" if available >= want else f"⚠ short by {want - available}"
        print(f"  {lbl:12s}: have {available:4d}  need {want}  → {status}")

    print(f"\nNEXT STEP:")
    print(f"  Open data/heuristic_labeled.csv in Excel/Google Sheets.")
    print(f"  Sort by 'label' column to group examples together.")
    print(f"  Read each row and fix wrong labels.")
    print(f"  Mark corrected rows: change 'notes' to CORRECTED.")
    print(f"  Once reviewed, take the best 70 from each label group,")
    print(f"  combine with your 68 reactions from soccer_labeled.csv,")
    print(f"  and save the combined file as data/soccer_labeled.csv.")


if __name__ == "__main__":
    main()
