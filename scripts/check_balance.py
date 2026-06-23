"""
check_balance.py — Print label distribution for any labeled CSV.

Usage:
  python scripts/check_balance.py data/soccer_labeled.csv
  python scripts/check_balance.py data/prelabeled_posts.csv
"""

import csv
import sys
import os
from collections import Counter


def check(path):
    if not os.path.exists(path):
        print(f"File not found: {path}")
        sys.exit(1)

    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    if "label" not in (rows[0].keys() if rows else []):
        print("ERROR: CSV has no 'label' column")
        sys.exit(1)

    labels = [r["label"].strip() for r in rows]
    total = len(labels)
    counts = Counter(labels)

    print(f"\nFile: {path}")
    print(f"Total rows: {total}")
    print(f"\nLabel distribution:")
    for lbl, count in sorted(counts.items()):
        pct = count / total * 100 if total else 0
        bar = "█" * int(pct / 2)
        flag = " ← ⚠ OVER 70%" if pct > 70 else ""
        print(f"  {lbl:15s}: {count:4d}  ({pct:5.1f}%)  {bar}{flag}")

    unlabeled = counts.get("", 0)
    if unlabeled:
        print(f"\n  {unlabeled} rows still have no label — fill these in before training.")

    errors = counts.get("PARSE_ERROR", 0)
    if errors:
        print(f"\n  {errors} PARSE_ERROR rows — fix these before training.")

    max_pct = max(counts[l] / total * 100 for l in counts if l not in ("", "PARSE_ERROR"))
    if max_pct > 70:
        print("\n⚠ WARNING: imbalanced dataset. Collect more examples for underrepresented labels.")
    elif total >= 200 and unlabeled == 0 and errors == 0:
        print("\n✓ Dataset looks ready for training (200+ examples, no blanks or errors).")
    elif total < 200:
        print(f"\n  Need {200 - total} more labeled examples to reach the 200-example minimum.")


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "data/soccer_labeled.csv"
    check(path)
