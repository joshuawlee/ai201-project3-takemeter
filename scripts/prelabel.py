"""
prelabel.py — Pre-label raw r/soccer posts using Groq for manual review.

Reads: data/raw_posts.csv
Writes: data/prelabeled_posts.csv (same format + filled-in 'label' column)

Every AI-assigned label MUST be reviewed and corrected by a human.
Examples where you override the AI label → add "AI_CORRECTED" to notes column.

Usage:
  export GROQ_API_KEY=your_key_here
  python scripts/prelabel.py

  Or on Windows:
  set GROQ_API_KEY=your_key_here && python scripts/prelabel.py
"""

import csv
import os
import sys
import time

try:
    from groq import Groq
except ImportError:
    print("Install groq: pip install groq")
    sys.exit(1)

INPUT_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "raw_posts.csv")
OUTPUT_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "prelabeled_posts.csv")

VALID_LABELS = {"analysis", "hot_take", "reaction"}

SYSTEM_PROMPT = """You are a precise text classifier for a soccer discussion forum (r/soccer).
Your job is to classify each post into exactly one of three categories.
Respond with ONLY the label — no explanation, no punctuation, no quotes.
Valid responses: analysis  hot_take  reaction"""

# Keep this identical to the definitions in planning.md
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


def classify_with_groq(client, text, retry=2):
    """Send a post to Groq and return a label string, retrying on failure."""
    prompt = USER_PROMPT_TEMPLATE.format(text=text[:800])  # cap at 800 chars
    for attempt in range(retry + 1):
        try:
            completion = client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.0,
                max_tokens=10,
            )
            label = completion.choices[0].message.content.strip().lower()
            # Normalize common variations
            label = label.replace(" ", "_").replace("-", "_")
            if label in VALID_LABELS:
                return label
            else:
                print(f"  Unexpected label '{label}' — retrying...")
        except Exception as e:
            if attempt < retry:
                print(f"  API error (attempt {attempt + 1}): {e} — retrying...")
                time.sleep(2)
            else:
                print(f"  Failed after {retry + 1} attempts: {e}")
    return "PARSE_ERROR"


def main():
    api_key = os.environ.get("GROQ_API_KEY", "")
    if not api_key:
        print("ERROR: Set GROQ_API_KEY environment variable before running.")
        sys.exit(1)

    if not os.path.exists(INPUT_PATH):
        print(f"ERROR: {INPUT_PATH} not found. Run collect_data.py first.")
        sys.exit(1)

    client = Groq(api_key=api_key)

    with open(INPUT_PATH, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    print(f"Loaded {len(rows)} rows from {INPUT_PATH}")
    print("Pre-labeling with Groq llama-3.3-70b-versatile (temp=0.0)...")
    print("This will take ~{:.0f} minutes at 1 req/s".format(len(rows) / 60))
    print("-" * 60)

    labeled = []
    label_counts = {"analysis": 0, "hot_take": 0, "reaction": 0, "PARSE_ERROR": 0}

    for i, row in enumerate(rows):
        text = row["text"].strip()
        label = classify_with_groq(client, text)
        label_counts[label if label in label_counts else "PARSE_ERROR"] += 1

        row["label"] = label
        # Mark as AI-prelabeled so reviewer knows to check it
        row["notes"] = "AI_PRELABELED"
        labeled.append(row)

        if (i + 1) % 10 == 0:
            print(
                f"  [{i+1}/{len(rows)}] analysis={label_counts['analysis']} "
                f"hot_take={label_counts['hot_take']} "
                f"reaction={label_counts['reaction']} "
                f"errors={label_counts['PARSE_ERROR']}"
            )

        time.sleep(0.8)  # ~1 req/s — stay within Groq free tier limits

    # Write output
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    fieldnames = labeled[0].keys() if labeled else ["text", "source", "url", "label", "notes"]
    with open(OUTPUT_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(labeled)

    print("\n" + "=" * 60)
    print(f"Saved {len(labeled)} pre-labeled rows to {OUTPUT_PATH}")
    print("\nLabel distribution (AI-assigned, BEFORE your review):")
    for lbl, count in sorted(label_counts.items()):
        pct = count / len(labeled) * 100 if labeled else 0
        print(f"  {lbl:15s}: {count:4d}  ({pct:.1f}%)")
    print("\nNEXT STEP: Open data/prelabeled_posts.csv and review EVERY row.")
    print("  - Change 'label' where the AI was wrong")
    print("  - Change 'notes' to 'AI_CORRECTED' if you changed the label")
    print("  - Delete rows you don't want to include")
    print("  - Save as data/soccer_labeled.csv when done")
    print("\nAim for 65-75 examples per label (no label > 70% of total).")


if __name__ == "__main__":
    main()
