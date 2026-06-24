"""
merge_labeled.py — Combine soccer_labeled.csv with heuristic_labeled.csv
after you have finished your review pass on heuristic_labeled.csv.

Usage:
  python3 scripts/merge_labeled.py

What it does:
  - Reads all labeled rows from soccer_labeled.csv (your 68 reactions)
  - Reads all labeled rows from heuristic_labeled.csv (your reviewed batch)
  - Strips the HEURISTIC_PRELABELED note (replace with empty so the file is clean)
  - Deduplicates on text
  - Saves final soccer_labeled.csv (overwrites it)
  - Prints balance report
"""

import csv
import os
from collections import Counter

BASE = os.path.join(os.path.dirname(__file__), "..")
LABELED = os.path.join(BASE, "data", "soccer_labeled.csv")
HEURISTIC = os.path.join(BASE, "data", "heuristic_labeled.csv")
FIELDNAMES = ["text", "source", "url", "label", "notes"]


def load(path, skip_empty=True):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if skip_empty:
        rows = [r for r in rows if r.get("label", "").strip() and r["label"] not in ("", "PARSE_ERROR")]
    return rows


def main():
    existing = load(LABELED)
    heuristic = load(HEURISTIC)

    print(f"soccer_labeled.csv:    {len(existing)} rows")
    print(f"heuristic_labeled.csv: {len(heuristic)} rows (your reviewed selections)")

    # Merge, dedup on text
    seen = set()
    merged = []
    for row in existing + heuristic:
        key = row["text"][:120].lower()
        if key not in seen and row.get("label", "").strip():
            seen.add(key)
            row["notes"] = row.get("notes", "").replace("HEURISTIC_PRELABELED", "").strip()
            merged.append(row)

    print(f"After merge + dedup: {len(merged)} rows")

    # Write final file
    with open(LABELED, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        for row in merged:
            writer.writerow({k: row.get(k, "") for k in FIELDNAMES})

    # Report
    counts = Counter(r["label"] for r in merged)
    total = len(merged)
    print(f"\nFinal label distribution:")
    for lbl in ("analysis", "hot_take", "reaction"):
        c = counts.get(lbl, 0)
        pct = c / total * 100 if total else 0
        flag = " ← ⚠ OVER 70%" if pct > 70 else ""
        print(f"  {lbl:12s}: {c:4d}  ({pct:.1f}%){flag}")

    if total < 200:
        print(f"\n⚠ Only {total} rows — need {200 - total} more before training.")
    elif max(counts.values()) / total > 0.70:
        print("\n⚠ Imbalanced — collect more examples for underrepresented labels.")
    else:
        print(f"\n✓ Dataset ready ({total} rows, balanced). Upload to Colab next.")


if __name__ == "__main__":
    main()
