# ─────────────────────────────────────────────────────────────
# COLAB SECTION 1 — Label Map
# Copy-paste this block into the "Define your label map" cell.
# ─────────────────────────────────────────────────────────────

# Maps string labels (as they appear in your CSV) to integer IDs.
# The notebook uses this to encode labels for training.
LABEL_MAP = {
    "analysis": 0,
    "hot_take": 1,
    "reaction":  2,
}

# Human-readable names for plots and metrics output.
# Must match the order of LABEL_MAP values (0, 1, 2).
LABEL_NAMES = ["analysis", "hot_take", "reaction"]

# The column names in your CSV file.
TEXT_COLUMN  = "text"
LABEL_COLUMN = "label"
