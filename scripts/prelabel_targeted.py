"""
prelabel_targeted.py — Prelabel only the most promising non-reaction candidates.

Since we already have ~68 good reaction examples, this script:
  1. Filters the raw pool to rows likely to be analysis or hot_take
  2. Skips match thread comments (already have enough reactions)
  3. Saves with incremental writes + resume support

Output: data/prelabeled_supplement.csv

Usage:
  GROQ_API_KEY=your_key python3 scripts/prelabel_targeted.py
"""

import csv
import os
import re
import sys
import time

try:
    from groq import Groq
except ImportError:
    print("pip3 install groq --break-system-packages")
    sys.exit(1)

RAW_PATH    = os.path.join(os.path.dirname(__file__), "..", "data", "raw_posts.csv")
OUTPUT_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "prelabeled_supplement.csv")
VALID_LABELS = {"analysis", "hot_take", "reaction"}
TARGET = 280  # stop after this many candidates are selected

SYSTEM_PROMPT = """You are a text classifier for r/soccer (soccer discussion forum).
Classify each post into exactly one category.
Respond with ONLY the label. No explanation, no punctuation.
Valid responses: analysis  hot_take  reaction"""

USER_PROMPT = """Classify this r/soccer post or comment.

analysis — structured argument with specific evidence: stats, tactical observations, historical data. Reasons toward a conclusion rather than expressing feeling.

hot_take — bold opinion stated without evidence. Assertive, often uses superlatives or absolutes. Argues nothing — just asserts.

reaction — immediate emotional response to a specific ongoing/just-concluded event (match, goal, transfer news). Dominant register is emotional.

Post: {text}

One word only: analysis, hot_take, or reaction"""


def parse_label(raw):
    """Tolerant parser — handles 'reaction.', 'hot take', 'Hot_Take', etc."""
    s = raw.strip().lower().replace(" ", "_").replace("-", "_").rstrip(".")
    if s in VALID_LABELS:
        return s
    for lbl in VALID_LABELS:
        if lbl in s:
            return lbl
    return None


# ── Heuristic filter: pick rows likely to be analysis or hot_take ─────────

SKIP_SOURCES = {"match_thread_comment"}  # already have enough reactions

ANALYSIS_SIGNALS = [
    r"\bxg\b", r"\bppda\b", r"\bper game\b", r"\bper 90\b",
    r"\bstatistic", r"\bdata\b", r"\btactical\b", r"\btactic",
    r"\bformation\b", r"\bpressing\b", r"\bpossession\b",
    r"\bdefensive\b", r"\boffensive\b", r"\bprogressive pass",
    r"\bcompared to\b", r"\bhistorically\b", r"\bover the season",
    r"\bwins?\b.*\blosses?\b", r"\bgoals? per\b",
]

HOT_TAKE_SIGNALS = [
    r"\bnever\b", r"\balways\b", r"\boverrated\b", r"\bunderrated\b",
    r"\bworst\b", r"\bbest ever\b", r"\bgoat\b", r"\bfraud\b",
    r"\bunpopular opinion\b", r"\bchange my mind\b", r"\bfight me\b",
    r"\bwill never\b", r"\bcannot\b", r"\bthey should\b",
    r"\bwill never win\b", r"\bis the best\b", r"\bis overrated\b",
    r"\bmassively overrated\b", r"\bno one talks about\b",
]

REASONING_SIGNALS = [
    r"\bbecause\b", r"\bhowever\b", r"\bdespite\b", r"\balthough\b",
    r"\btherefore\b", r"\bwhich means\b", r"\bthis is why\b",
    r"\bthe reason\b", r"\bthe issue is\b", r"\bthe problem\b",
    r"\bi think\b", r"\bi believe\b", r"\bin my opinion\b",
    r"\bargue\b", r"\bpoint is\b", r"\bfact is\b",
]


def score_row(row):
    """Return a priority score (higher = more likely analysis or hot_take)."""
    text = row["text"].lower()
    src  = row["source"]

    if src in SKIP_SOURCES:
        return -1

    score = 0

    # Length bonus (analysis tends to be longer)
    l = len(row["text"])
    if l >= 200:
        score += 3
    elif l >= 120:
        score += 2
    elif l >= 80:
        score += 1

    # Source bonus
    if "controversial" in src:
        score += 4
    if "club" in src or any(club in src for club in ["Barca","realmadrid","chelsea","Liverpool","PremierLeague"]):
        score += 3
    if "selfpost" in src:
        score += 2
    if "hot_comment" in src:
        score += 1

    for pat in ANALYSIS_SIGNALS:
        if re.search(pat, text):
            score += 5
    for pat in HOT_TAKE_SIGNALS:
        if re.search(pat, text):
            score += 4
    for pat in REASONING_SIGNALS:
        if re.search(pat, text):
            score += 2

    # Penalty for raw emotional reactions (even from non-match-thread sources)
    if re.search(r"(!{2,}|[A-Z]{4,})", row["text"]):
        score -= 2
    if re.search(r"\b(we|our team|we won|we lost|we drew)\b", text):
        score -= 1

    return score


def load_done(path):
    if not os.path.exists(path):
        return set()
    with open(path, encoding="utf-8") as f:
        return {r["text"][:120].lower() for r in csv.DictReader(f) if r.get("label")}


def classify(client, text, retries=1):
    prompt = USER_PROMPT.format(text=text[:700])
    for attempt in range(retries + 1):
        try:
            resp = client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user",   "content": prompt},
                ],
                temperature=0.0,
                max_tokens=10,
            )
            raw = resp.choices[0].message.content
            label = parse_label(raw)
            if label:
                return label
            print(f"  Unparseable: '{raw}' → skipping")
            return None
        except Exception as e:
            if attempt < retries:
                time.sleep(2)
            else:
                print(f"  Error: {e}")
    return None


def main():
    api_key = os.environ.get("GROQ_API_KEY", "")
    if not api_key:
        print("ERROR: set GROQ_API_KEY")
        sys.exit(1)

    print("Loading and scoring raw rows...")
    with open(RAW_PATH, encoding="utf-8") as f:
        all_rows = list(csv.DictReader(f))

    scored = [(score_row(r), r) for r in all_rows]
    scored = [(s, r) for s, r in scored if s >= 0]
    scored.sort(key=lambda x: -x[0])

    candidates = [r for _, r in scored[:TARGET]]
    print(f"Selected {len(candidates)} candidates from {len(all_rows)} total rows")

    done = load_done(OUTPUT_PATH)
    print(f"Already labeled: {len(done)}")

    client = Groq(api_key=api_key)
    fieldnames = ["text", "source", "url", "label", "notes"]

    file_exists = os.path.exists(OUTPUT_PATH) and os.path.getsize(OUTPUT_PATH) > 0
    out_f = open(OUTPUT_PATH, "a", newline="", encoding="utf-8")
    writer = csv.DictWriter(out_f, fieldnames=fieldnames)
    if not file_exists:
        writer.writeheader()

    counts = {"analysis": 0, "hot_take": 0, "reaction": 0}
    new = 0

    try:
        for i, row in enumerate(candidates):
            key = row["text"][:120].lower()
            if key in done:
                continue

            label = classify(client, row["text"])
            if label is None:
                continue  # skip unparseable — don't waste file space

            counts[label] = counts.get(label, 0) + 1
            writer.writerow({
                "text": row["text"], "source": row["source"],
                "url": row["url"], "label": label, "notes": "AI_PRELABELED",
            })
            done.add(key)
            new += 1

            if new % 10 == 0:
                out_f.flush()
                print(
                    f"  [{new} new / {i+1} tried]  "
                    f"analysis={counts['analysis']}  "
                    f"hot_take={counts['hot_take']}  "
                    f"reaction={counts['reaction']}"
                )

            time.sleep(0.6)
    finally:
        out_f.flush()
        out_f.close()

    total = sum(counts.values())
    print(f"\nDone. {new} new rows labeled.")
    print("\nDistribution:")
    for lbl, c in counts.items():
        pct = c / total * 100 if total else 0
        print(f"  {lbl:12s}: {c:4d}  ({pct:.1f}%)")
    print(f"\nOutput: {OUTPUT_PATH}")
    print("Next: merge this with your existing soccer_labeled.csv,")
    print("review, correct, and save a final balanced CSV.")
