"""
prelabel.py — Pre-label raw r/soccer posts using Groq for manual review.

Saves progress every 10 rows and resumes automatically if interrupted.
Run it multiple times until complete — it won't redo already-labeled rows.

Usage:
  GROQ_API_KEY=your_key python3 scripts/prelabel.py
"""

import csv
import os
import re
import sys
import time

try:
    from groq import Groq
except ImportError:
    print("Install groq: pip3 install groq --break-system-packages")
    sys.exit(1)

INPUT_PATH  = os.path.join(os.path.dirname(__file__), "..", "data", "raw_posts.csv")
OUTPUT_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "prelabeled_posts.csv")
VALID_LABELS = {"analysis", "hot_take", "reaction"}

SYSTEM_PROMPT = """You are a precise text classifier for a soccer discussion forum (r/soccer).
Classify each post into exactly one category.
Respond with ONLY the label — no explanation, no punctuation, no quotes.
Valid responses: analysis  hot_take  reaction"""

USER_PROMPT_TEMPLATE = """Classify this r/soccer post into exactly one label.

LABEL DEFINITIONS:

analysis — The post presents a structured argument supported by specific, verifiable evidence: statistics, tactical observations, historical comparisons, or performance data. The primary purpose is to reason toward a conclusion, not to express a feeling. KEY TEST: would this post make sense posted a week after the relevant match, stripped of emotional context?

hot_take — A bold, confident opinion stated without supporting evidence. The post asserts a claim rather than argues for it — often provocative or using superlatives. A single cherry-picked stat to decorate an opinion is still hot_take, not analysis.

reaction — An immediate emotional response to a specific in-progress or just-concluded event (goal, result, transfer, injury, red card). The dominant register is emotional, not argumentative. Tactical observations used to vent rather than construct an argument are still reaction.

HARD CASES:
- Emotional + one tactical point → if venting about a specific event, it's reaction
- Opinion + one cherry-picked stat → still hot_take unless multiple pieces of evidence build a coherent argument
- Long post that starts emotional then analyzes → label by where the BULK of the text falls

POST TO CLASSIFY:
{text}

Respond with exactly one word: analysis, hot_take, or reaction"""

SKIP_PATTERNS = [
    r"^\[?\w[\w\s]*\]?:\s",
    r"^(Official|OFFICIAL)[\s:]",
    r"confirms|announces|signs|loan",
    r"I am a bot",
    r"automoderator",
]

def is_junk(text, source):
    if source == "post_title":
        for pat in SKIP_PATTERNS:
            if re.search(pat, text, re.IGNORECASE):
                return True
        opinion_signals = ["?", "!", "never", "always", "best", "worst",
                           "overrated", "underrated", "fraud", "goat", "think",
                           "believe", "terrible", "amazing", "hate", "love",
                           "should", "must", "opinion", "wrong", "right", "why"]
        if len(text.strip()) < 80 and not any(s in text.lower() for s in opinion_signals):
            return True
    return False


def classify(client, text, retries=2):
    prompt = USER_PROMPT_TEMPLATE.format(text=text[:800])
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
            label = resp.choices[0].message.content.strip().lower()
            label = label.replace(" ", "_").replace("-", "_")
            if label in VALID_LABELS:
                return label
            print(f"  Unexpected response '{label}' — retrying...")
        except Exception as e:
            if attempt < retries:
                print(f"  API error: {e} — retry {attempt+1}...")
                time.sleep(3)
            else:
                print(f"  Failed: {e}")
    return "PARSE_ERROR"


def load_done(path):
    """Return set of already-labeled text keys (first 120 chars, lowercased)."""
    if not os.path.exists(path):
        return {}
    done = {}
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row.get("label") and row["label"] not in ("", "PARSE_ERROR"):
                done[row["text"][:120].lower()] = row
    return done


def main():
    api_key = os.environ.get("GROQ_API_KEY", "")
    if not api_key:
        print("ERROR: GROQ_API_KEY not set.")
        sys.exit(1)

    with open(INPUT_PATH, encoding="utf-8") as f:
        all_rows = list(csv.DictReader(f))

    before = len(all_rows)
    all_rows = [r for r in all_rows if not is_junk(r["text"], r["source"])]
    print(f"Filtered {before - len(all_rows)} junk rows → {len(all_rows)} to label")

    # Load already-completed rows so we can resume
    done_map = load_done(OUTPUT_PATH)
    print(f"Already labeled: {len(done_map)}  |  Remaining: {len(all_rows) - len(done_map)}")

    client = Groq(api_key=api_key)
    fieldnames = ["text", "source", "url", "label", "notes"]

    # Open output in append mode; write header only if file is new
    file_exists = os.path.exists(OUTPUT_PATH) and os.path.getsize(OUTPUT_PATH) > 0
    out_f = open(OUTPUT_PATH, "a", newline="", encoding="utf-8")
    writer = csv.DictWriter(out_f, fieldnames=fieldnames)
    if not file_exists:
        writer.writeheader()

    counts = {"analysis": 0, "hot_take": 0, "reaction": 0, "PARSE_ERROR": 0}
    # Seed counts from already-done rows
    for r in done_map.values():
        lbl = r.get("label", "PARSE_ERROR")
        counts[lbl if lbl in counts else "PARSE_ERROR"] += 1

    new_done = 0
    try:
        for i, row in enumerate(all_rows):
            key = row["text"][:120].lower()
            if key in done_map:
                continue  # already labeled, skip

            label = classify(client, row["text"])
            counts[label if label in counts else "PARSE_ERROR"] += 1

            out_row = {
                "text":   row["text"],
                "source": row["source"],
                "url":    row["url"],
                "label":  label,
                "notes":  "AI_PRELABELED",
            }
            writer.writerow(out_row)
            done_map[key] = out_row
            new_done += 1

            if new_done % 10 == 0:
                out_f.flush()  # incremental save every 10 rows
                total_done = len(done_map)
                print(
                    f"  [{total_done}/{len(all_rows)}] "
                    f"analysis={counts['analysis']}  "
                    f"hot_take={counts['hot_take']}  "
                    f"reaction={counts['reaction']}  "
                    f"errors={counts['PARSE_ERROR']}"
                )

            time.sleep(0.7)
    finally:
        out_f.flush()
        out_f.close()

    total = sum(counts.values())
    print(f"\nDone. {new_done} new rows labeled. Total in file: {len(done_map)}")
    print("\nLabel distribution (AI-assigned, before your review):")
    for lbl in ("analysis", "hot_take", "reaction", "PARSE_ERROR"):
        pct = counts[lbl] / total * 100 if total else 0
        print(f"  {lbl:15s}: {counts[lbl]:4d}  ({pct:.1f}%)")
    print(f"\nOutput: {OUTPUT_PATH}")
    print("\nNEXT: open data/prelabeled_posts.csv, review every label,")
    print("correct mistakes, delete low-quality rows,")
    print("save as data/soccer_labeled.csv when ≥200 rows and no label >70%.")


if __name__ == "__main__":
    main()
