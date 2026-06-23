# TakeMeter — Discourse Quality Classifier for r/soccer

A fine-tuned text classifier that labels r/soccer posts as `analysis`, `hot_take`, or `reaction`.
Built as part of AI201 Project 3 (TakeMeter).

---

## Community Choice

**r/soccer** (~5.4 million members, active around the clock across time zones)

r/soccer generates high-volume, text-heavy discourse ranging from raw emotional match reactions to detailed tactical breakdowns with xG stats and formation analysis. This spectrum — from pure feeling to reasoned argument — makes the three-label taxonomy both meaningful and challenging: the distinctions matter to the community, and the boundaries between labels are genuinely hard in the middle cases. A post that includes both a tactical observation and emotional venting requires an explicit decision rule, not just intuition.

---

## Label Taxonomy

| Label | Definition |
|-------|-----------|
| `analysis` | A post that presents a structured argument supported by specific, verifiable evidence — statistics, tactical observations, historical comparisons, or performance data. The primary purpose is to reason toward a conclusion, not express a feeling. |
| `hot_take` | A bold, confident opinion stated without supporting evidence. The post asserts a claim rather than argues for it — often provocative or absolute, but making no attempt to reason from data. |
| `reaction` | An immediate emotional response to a specific in-progress or just-concluded event. The dominant register is emotional, not argumentative. |

### Example posts per label

**analysis:**
> "City's press has collapsed this season. Their PPDA has dropped from 8.3 to 11.2 — that's nearly 3 more build-up passes per defensive action allowed than last year. xG conceded from open play is up 0.4 per game. This isn't a sample-size anomaly."

> "People are overrating Arsenal's title chances. They've won only 2 of 7 games against top-half sides, and Saka's xG contribution drops sharply when he faces a high press — the underlying numbers don't support the table position."

**hot_take:**
> "Mbappe will never win a Ballon d'Or. He doesn't have the football intelligence Messi and Ronaldo had at the same age. He's just fast."

> "The Premier League is the most overrated top-division league in the world. The tactical quality is embarrassing compared to La Liga or the Bundesliga. Elite managers would rather stay in Europe."

**reaction:**
> "YESSSSS THAT GOAL WAS INSANE. What a finish from Bellingham, absolute scenes at the Bernabeu right now!!"

> "Can't believe we just threw that away in the 94th minute. Three points completely bottled. Same old United. I'm genuinely done caring."

---

## Data Collection

**Source:** r/soccer (Reddit) via the public JSON API (no authentication required)

**Collection method:** `scripts/collect_data.py` — fetches posts and top-level comments from three targeted search strategies: match thread comments for reactions, opinionated discussion posts for hot takes, and stats/tactics posts for analysis.

**Labeling process:**
1. Collected ~300 raw posts with `collect_data.py`
2. Pre-labeled using Groq `llama-3.3-70b-versatile` with the label definitions from `planning.md` (via `scripts/prelabel.py`)
3. Manually reviewed and corrected every single label — AI-corrected examples marked in the `notes` column
4. Final dataset saved as `data/soccer_labeled.csv`

**Label distribution:**

| Label | Count | % |
|-------|-------|---|
| `analysis` | <!-- FILL IN --> | <!-- FILL IN --> |
| `hot_take` | <!-- FILL IN --> | <!-- FILL IN --> |
| `reaction` | <!-- FILL IN --> | <!-- FILL IN --> |
| **Total** | <!-- FILL IN --> | 100% |

### Difficult-to-label examples

**Example 1:** *"That was a total tactical failure. Arteta set up too narrow and left the flanks completely exposed — that's why we conceded three times."*
- Could be `analysis` (tactical observation) or `reaction` (emotional response to a specific result)
- **Decision:** `reaction` — the post is venting about a specific just-concluded match using tactical language as a vehicle for frustration, not constructing an argument. The decision rule: would this post make sense posted a week after the game without the emotional context? No — it's tethered to the moment.

**Example 2:** *"Messi is overrated — he only won 1 World Cup in his entire career while carrying all those squad players."*
- Could be `hot_take` (opinion, no argument) or `analysis` (cites a specific fact)
- **Decision:** `hot_take` — the World Cup count is decorative, not evidence in a chain of reasoning. One cherry-picked stat selected to frame a bold claim stays `hot_take` unless multiple pieces of evidence build a coherent case.

**Example 3:** *"Full-time. Absolutely gutted. That said — watching back the second half, Guardiola's decision to play without a striker genuinely cost us. No one to hold up play when we needed to relieve pressure, midfield was running on empty for tracking duties they had no legs for."*
- Could be `reaction` (starts with "absolutely gutted") or `analysis` (tactical observation follows)
- **Decision:** `reaction` — the emotional opening frames the purpose of the post. The tactical note is used to make sense of a painful result, not to construct an argument someone would forward to a tactics podcast. Labeled by the primary register.

---

## Fine-Tuning Approach

**Base model:** `distilbert-base-uncased` (HuggingFace)

**Training setup:** Fine-tuned in Google Colab on a T4 GPU using the starter notebook.

| Parameter | Value | Reasoning |
|-----------|-------|-----------|
| Epochs | 3 | Default; sufficient for 200 examples without overfitting |
| Learning rate | 2e-5 | Standard for DistilBERT fine-tuning |
| Batch size | 16 | Fits T4 VRAM comfortably |
| Train/val/test split | 70/15/15 | Maximizes training data while keeping test set locked |

**Key hyperparameter decision:** <!-- FILL IN after training — e.g. "Increased epochs from 3 to 5 after seeing validation loss still decreasing at epoch 3." -->

---

## Baseline Description

**Model:** Groq `llama-3.3-70b-versatile` (zero-shot, no task-specific training)

**Prompt used:**

```
SYSTEM: You are a precise text classifier for a soccer discussion forum (r/soccer).
Classify each post into exactly one category.
Respond with ONLY the label — no explanation, no punctuation, no extra text.
Valid responses: analysis  hot_take  reaction

USER: [label definitions from planning.md + post text]
```

**How collected:** Section 5 of the starter Colab notebook, run on the locked test split before training. Temperature = 0.0 for reproducibility.

---

## Evaluation Report

### Overall Accuracy

| Model | Accuracy |
|-------|---------|
| Zero-shot baseline (Groq llama-3.3-70b) | <!-- FILL IN --> |
| Fine-tuned DistilBERT | <!-- FILL IN --> |

### Per-Class Metrics — Fine-Tuned Model

| Label | Precision | Recall | F1 |
|-------|-----------|--------|-----|
| `analysis` | <!-- --> | <!-- --> | <!-- --> |
| `hot_take` | <!-- --> | <!-- --> | <!-- --> |
| `reaction` | <!-- --> | <!-- --> | <!-- --> |
| **Macro avg** | <!-- --> | <!-- --> | <!-- --> |

### Per-Class Metrics — Zero-Shot Baseline

| Label | Precision | Recall | F1 |
|-------|-----------|--------|-----|
| `analysis` | <!-- --> | <!-- --> | <!-- --> |
| `hot_take` | <!-- --> | <!-- --> | <!-- --> |
| `reaction` | <!-- --> | <!-- --> | <!-- --> |
| **Macro avg** | <!-- --> | <!-- --> | <!-- --> |

### Confusion Matrix — Fine-Tuned Model

<!--
Replace with actual numbers from evaluation_results.json.
Rows = true label, Columns = predicted label.
-->

|  | pred: analysis | pred: hot_take | pred: reaction |
|--|:-:|:-:|:-:|
| **true: analysis** | <!-- --> | <!-- --> | <!-- --> |
| **true: hot_take** | <!-- --> | <!-- --> | <!-- --> |
| **true: reaction** | <!-- --> | <!-- --> | <!-- --> |

### Wrong Prediction Analysis

**Wrong prediction 1:**
- **Post:** <!-- FILL IN: actual post text -->
- **True label:** <!-- --> | **Predicted label:** <!-- -->
- **Why it failed:** <!-- FILL IN: e.g. "The post includes a specific stat, but the primary register is emotional. The model likely keyed on the stat and predicted analysis. The boundary between reaction and analysis in stat-heavy venting posts was the hardest edge case in annotation, and with only ~70 training examples per class, the model hasn't seen enough of this case to learn the distinction." -->

**Wrong prediction 2:**
- **Post:** <!-- FILL IN -->
- **True label:** <!-- --> | **Predicted label:** <!-- -->
- **Why it failed:** <!-- FILL IN -->

**Wrong prediction 3:**
- **Post:** <!-- FILL IN -->
- **True label:** <!-- --> | **Predicted label:** <!-- -->
- **Why it failed:** <!-- FILL IN -->

### Sample Classifications

| Post (truncated) | True label | Predicted label | Confidence | Notes |
|-----------------|------------|----------------|------------|-------|
| <!-- FILL IN --> | <!-- --> | <!-- --> | <!-- -->% | <!-- Correct: explain why the prediction is reasonable --> |
| <!-- FILL IN --> | <!-- --> | <!-- --> | <!-- -->% | |
| <!-- FILL IN --> | <!-- --> | <!-- --> | <!-- -->% | |
| <!-- FILL IN --> | <!-- --> | <!-- --> | <!-- -->% | |
| <!-- FILL IN --> | <!-- --> | <!-- --> | <!-- -->% | |

---

## Reflection: What the Model Learned vs. What I Intended

<!-- FILL IN after training and error analysis.

Structure:
1. What the model captured well (which label boundary was cleanest)
2. What the model overfit to (surface features it latched onto instead of reasoning)
3. The gap: where my label definitions didn't map cleanly to learnable patterns
   e.g. "I defined analysis as 'structured argument supported by evidence,' but the model
   appears to have learned 'contains stat-looking numbers' — missing cases where a post
   uses numbers decoratively (hot_take) vs. as evidence in a chain of reasoning (analysis)."
4. What would need to change to close this gap (more examples? tighter definitions? different labels?)
-->

---

## Spec Reflection

**One way the spec helped:** <!-- FILL IN — e.g. "The spec's insistence on writing planning.md before any data collection forced me to think through the hard edge cases before annotating 200 examples. Discovering that my analysis/reaction boundary was unclear before labeling saved me from inconsistently applying it across the whole dataset." -->

**One way implementation diverged:** <!-- FILL IN — e.g. "The spec suggested targeting 200 examples; I collected 240 because the reaction label was underrepresented after the first pass. The spec anticipated this with the 'if a label is underrepresented' contingency, but I had to run two collection passes instead of one." -->

---

## AI Usage

**Instance 1 — Label stress-testing:**
I gave Claude my label definitions and edge case rules and asked it to generate 10 posts that sit on the boundary between `analysis` and `reaction`. It generated several borderline examples I hadn't anticipated — particularly posts that open emotionally and then pivot to a detailed tactical point. This revealed that my original decision rule ("label by primary register") was too vague. I tightened it to "label by where the bulk of the text falls, with emotional register as tiebreaker." Without this step, I would have applied the decision rule inconsistently across the 200 examples.

**Instance 2 — Pre-labeling assistance:**
Groq `llama-3.3-70b-versatile` pre-labeled all raw examples using the label definitions verbatim from planning.md. I reviewed and corrected every label. I overrode approximately <!-- FILL IN --> of AI labels — primarily in the `analysis`/`hot_take` boundary where the AI tended to label anything with a specific stat as `analysis` even when the stat was decorative. Those corrections are marked `AI_CORRECTED` in the `notes` column of `data/soccer_labeled.csv`.

**Instance 3 — Failure analysis:**
After training, I pasted all misclassified examples into Claude and asked it to identify patterns across the wrong predictions. Claude identified <!-- FILL IN: pattern --> as a potential theme. I verified this by rereading the examples and <!-- confirmed / partially confirmed / rejected --> the pattern. <!-- FILL IN: what I found and how it shaped the error analysis above. -->

---

## Demo Video

<!-- Link to demo video or note that it's attached -->

---

## How to Run

```bash
# Install dependencies
pip install -r requirements.txt

# 1. Collect raw posts from r/soccer
python scripts/collect_data.py

# 2. Pre-label with Groq (review and correct every label before proceeding)
export GROQ_API_KEY=your_key_here
python scripts/prelabel.py

# 3. Check label distribution
python scripts/check_balance.py data/soccer_labeled.csv

# 4. Fine-tune and evaluate: open the Colab notebook
# Upload data/soccer_labeled.csv
# Paste colab/section1_label_map.py into Section 1
# Paste colab/section5_groq_prompt.py into Section 5
# Run all sections in order
```
