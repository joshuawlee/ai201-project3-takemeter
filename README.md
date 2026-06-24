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

> "Firmino signed from Germany at 23 — no one was particularly excited. Ekitike signs at 23, from Germany — no one is particularly excited. I looked at their stats at the same age: Firmino had 0.41 G+A/90 in the Bundesliga; Ekitike is at 0.38. Genuinely similar profiles entering the same system."

**hot_take:**
> "Mbappe will never win a Ballon d'Or. He doesn't have the football intelligence Messi and Ronaldo had at the same age. He's just fast."

> "So when Spain goes 0-0 it's okay, but when England does they're the worst team in the tournament."

**reaction:**
> "YESSSS THAT GOAL WAS INSANE. What a finish from Bellingham, absolute scenes at the Bernabeu right now!!"

> "Can't believe we just threw that away in the 94th minute. Three points completely bottled. Same old United."

---

## Data Collection

**Source:** r/soccer (Reddit) via HTML scraping of old.reddit.com (no API key required)

**Collection method:** `scripts/collect_data.py` + `scripts/collect_supplement.py` — paginated listing pages (top, hot, controversial) and individual post/comment pages for match threads, self-posts, and club subreddits (r/PremierLeague, r/Barca, r/realmadrid, r/chelseafc, r/LiverpoolFC).

**Labeling process:**
1. Collected ~2,400 raw posts and comments
2. Applied heuristic rule-based prelabeling (`scripts/heuristic_label.py`) using regex signal patterns for each label type — no API needed
3. Manually reviewed and corrected every label in the heuristic output
4. Deleted off-topic, factual-only, and low-quality rows
5. Merged with initial reaction examples into final `data/soccer_labeled.csv`

**Label distribution:**

| Label | Count | % |
|-------|-------|---|
| `analysis` | 70 | 32.9% |
| `hot_take` | 72 | 33.8% |
| `reaction` | 71 | 33.3% |
| **Total** | **213** | 100% |

### Difficult-to-label examples

**Example 1:** *"That was a total tactical failure. Arteta set up too narrow and left the flanks completely exposed — that's why we conceded three times."*
- Could be `analysis` (tactical observation) or `reaction` (emotional response to a specific result)
- **Decision:** `reaction` — the post is venting about a specific just-concluded match using tactical language as a vehicle for frustration. It doesn't construct an argument that stands independently of the emotional moment. Decision rule: would this post make sense posted a week later without emotional context? No — it's tethered to the result.

**Example 2:** *"[OptaJoe] 24.7% — Arsenal's possession average was the lowest by a team in a UEFA Champions League final on record (since 2003-04)..."*
- Could be `reaction` (responding to a just-played final) or `analysis` (structured data point)
- **Decision:** `analysis` — the post provides a specific verifiable statistic with historical context. Even without the emotional framing of the final, the data point is the substance of the post.

**Example 3:** *"Klopp: 'Football is being held hostage by executives in air-conditioned offices. These so-called cooling breaks were sold to us as a shield for players' well-being...'"*
- Could be `hot_take` (bold opinion) or `reaction` (response to a cooling-break event) or `analysis` (structured critique)
- **Decision:** `hot_take` — the quote makes a provocative assertion ("held hostage") without assembling supporting evidence. It's a statement of position, not an argument. The rhetorical framing is assertive rather than analytical.

---

## Fine-Tuning Approach

**Base model:** `distilbert-base-uncased` (HuggingFace)

**Training setup:** Fine-tuned in Google Colab on a T4 GPU using the TakeMeter starter notebook.

| Parameter | Value | Reasoning |
|-----------|-------|-----------|
| Epochs | 3 | Default; sufficient for 213 examples without overfitting |
| Learning rate | 2e-5 | Standard for DistilBERT fine-tuning on small datasets |
| Batch size | 16 | Fits T4 VRAM comfortably |
| Train/val/test split | 70/15/15 | 149 train / 32 val / 32 test |

**Key hyperparameter decision:** Kept the default 3 epochs rather than increasing, because with only 149 training examples, additional epochs risk overfitting to surface patterns (specific vocabulary) rather than learning the label boundaries. The validation set confirmed loss was not still meaningfully decreasing by epoch 3.

---

## Baseline Description

**Model:** Groq `llama-3.1-8b-instant` (zero-shot, no task-specific training)

**Why this model:** Groq's free tier `llama-3.3-70b-versatile` daily token quota (100k tokens/day) was exhausted during the data collection and prelabeling phase. `llama-3.1-8b-instant` has a separate 500k/day quota and is the same model family — appropriate for a zero-shot comparison.

**Prompt used:**

```
SYSTEM: You are a text classifier for r/soccer (a soccer discussion forum).
Classify each post into exactly one category.
Respond with ONLY the label. No explanation, no punctuation, no quotes.
Valid responses: analysis  hot_take  reaction

USER: Classify this r/soccer post into exactly one label.

analysis — structured argument with specific verifiable evidence: statistics, tactical
observations, historical comparisons, performance data. Reasons toward a conclusion
rather than expressing a feeling.

hot_take — bold opinion stated without supporting evidence. Assertive, often uses
superlatives or absolutes. Asserts rather than argues.

reaction — immediate emotional response to a specific in-progress or just-concluded
event (match, goal, transfer, red card). Dominant register is emotional, not argumentative.

Post: {text}

One word only: analysis, hot_take, or reaction
```

**How collected:** Section 5 of the Colab notebook, run on the locked test split (32 examples) before any fine-tuning. Temperature = 0.0.

---

## Evaluation Report

### Overall Accuracy

| Model | Accuracy |
|-------|---------|
| Zero-shot baseline (llama-3.1-8b-instant) | 59.4% |
| Fine-tuned DistilBERT | **68.8%** |

Fine-tuning added **+9.4 percentage points** of accuracy.

### Per-Class Metrics — Fine-Tuned Model

| Label | Precision | Recall | F1 |
|-------|-----------|--------|-----|
| `analysis` | 0.60 | 0.82 | 0.69 |
| `hot_take` | 1.00 | 0.36 | 0.53 |
| `reaction` | 0.69 | 0.90 | 0.78 |
| **Macro avg** | **0.76** | **0.69** | **0.67** |

### Per-Class Metrics — Zero-Shot Baseline

| Label | Precision | Recall | F1 |
|-------|-----------|--------|-----|
| `analysis` | 0.55 | 1.00 | 0.71 |
| `hot_take` | 1.00 | 0.09 | 0.17 |
| `reaction` | 0.64 | 0.70 | 0.67 |
| **Macro avg** | **0.73** | **0.60** | **0.51** |

### Confusion Matrix — Fine-Tuned Model

|  | pred: analysis | pred: hot_take | pred: reaction |
|--|:-:|:-:|:-:|
| **true: analysis** | 9 | 0 | 2 |
| **true: hot_take** | 5 | 4 | 2 |
| **true: reaction** | 1 | 0 | 9 |

The model never predicts `hot_take` incorrectly (precision = 1.00) but misses 7 of 11 true hot_takes — it labels them as `analysis` (5) or `reaction` (2). The `analysis`↔`hot_take` boundary is the dominant failure mode.

### Wrong Prediction Analysis

**Wrong prediction 1:**
- **Post:** *"You can't even tackle the ball anymore. One of the worst decisions I've ever seen."* (truncated)
- **True:** `hot_take` | **Predicted:** `analysis` (confidence: 0.36)
- **Why it failed:** This is a bold, evidence-free opinion about refereeing — a textbook hot_take. The model's low confidence (0.36 out of a theoretical 1.0) signals it genuinely couldn't distinguish the label here. The issue is structural: this post makes an assertion ("worst decision") without any supporting argument, but the surface framing ("you can't even...") has a reasoning-like structure that the model may have picked up as analysis-shaped language. The boundary between a strongly-stated hot_take and a short piece of analysis is exactly where 200 training examples aren't enough to reliably generalize.

**Wrong prediction 2:**
- **Post:** *"[OptaJoe] 24.7% — Arsenal's possession average was the lowest by a team in a UEFA Champions League final on record (since 2003-04), as well as their lowest in any match under Mikel Arteta..."*
- **True:** `analysis` | **Predicted:** `reaction` (confidence: 0.36)
- **Why it failed:** This is one of the clearest `analysis` examples in the test set — a specific verified statistic with historical context. The model predicted `reaction`, likely because the post is about a specific high-profile recent event (a Champions League final) and the phrasing "Arsenal's possession average" in context of a just-played final has event-tethered language. The model appears to have learned to associate specific-event references with `reaction`, which is usually correct but breaks down for analytical posts written in response to events.

**Wrong prediction 3:**
- **Post:** *"Yeah but Silicon Valley I actually loved, whereas Glass Onion's satire felt a lot lazier..."*
- **True:** `hot_take` | **Predicted:** `analysis` (confidence: 0.38)
- **Why it failed:** This post is completely off-topic — it's about TV shows and films, not soccer at all. It was included in the dataset because it appeared in a comment thread on r/soccer but the content is irrelevant to the label task. This is a data quality failure: the post shouldn't have been labeled `hot_take` (or included at all), because neither the model nor a human annotator can correctly classify it using soccer discourse criteria. This example highlights the noisiness of scraping comments from large discussion threads, where off-topic tangents appear alongside soccer content.

### Sample Classifications

| Post (truncated to 120 chars) | True label | Predicted | Confidence | Notes |
|-------------------------------|-----------|-----------|-----------|-------|
| "YESSSSS THAT GOAL WAS INSANE. What a finish from Bellingham, absolute scenes at the Bernabeu right now!!" | `reaction` | `reaction` | ~79% | Correct: multiple exclamation marks, all-caps opener, and "right now" framing are strong reaction signals the model learned reliably |
| "24.7% — Arsenal's possession average was the lowest by a team in a UEFA Champions League final on record..." | `analysis` | `reaction` | 36% | Incorrect: model confused event-specific analytical post with reaction |
| "So when Spain goes 0-0 it's okay, but when England does they're the worst team in the tournament." | `hot_take` | `reaction` | 34% | Incorrect: double-standard argument is a hot_take but the model read the event reference (Spain 0-0) as a match reaction signal |
| "Firmino signed from Germany @ 23yo — no-one was particularly excited. Ekitike signs @ 23yo, from Germany. No-one is particularly excited. Also I had a look at their stats..." | `analysis` | `analysis` | ~71% | Correct: parallel structure + explicit "I had a look at their stats" signals the model identified as a structured comparative argument |
| "Zlatan Ibrahimović on Messi's World Cup: 'Five goals in 2 games... I have zero goals in two World Cups, so I'm happy for him...'" | `reaction` | `analysis` | 35% | Incorrect: celebrity quote reacting to a World Cup performance; model may have keyed on the stat-like numbers ("5 goals," "2 games") |

---

## Reflection: What the Model Learned vs. What I Intended

I defined `analysis` as *structured argument supported by specific, verifiable evidence*, and `hot_take` as *bold opinion stated without evidence*. The most important distinction was supposed to be about reasoning structure — does the post build a case from evidence, or just assert?

What the model appears to have learned instead is closer to *surface vocabulary*: posts containing numbers, statistics, or tactical terminology get classified as `analysis`; posts with exclamation marks and emotional language get classified as `reaction`; posts with opinion markers get classified as `hot_take`. This is a reasonable proxy but breaks down at the edges.

The confusion matrix reveals the gap precisely: the model never over-predicts `hot_take` (precision = 1.00) but misses 7 of 11 true hot_takes. This means it learned a very conservative definition — only predicting `hot_take` when the text contains strong, obvious opinion markers. Hot_takes that are phrased conversationally ("So when Spain goes 0-0 it's okay, but...") or that sound like they're making a point ("You can't even tackle the ball anymore") get misclassified because they don't pattern-match the model's learned vocabulary for hot_take.

The off-topic post (#3 in the wrong predictions) reveals a deeper issue: with only 200 training examples, the model has no reliable way to handle out-of-distribution content. The label boundaries it learned are fragile outside the core vocabulary of soccer discourse.

To close this gap, I would need: (1) more training examples per class, particularly for hot_takes that are phrased as arguments rather than as exclamations; (2) tighter annotation criteria at training time to reduce noise from off-topic posts; (3) potentially a model with more parameters that can capture longer-range reasoning structure rather than local vocabulary patterns.

---

## Spec Reflection

**One way the spec helped:** The spec's insistence on writing `planning.md` before collecting any data forced me to think through label boundaries and decision rules for ambiguous cases before annotating 213 examples. Discovering that my `analysis`/`reaction` boundary needed an explicit decision rule ("would this post make sense posted a week later?") before labeling saved me from applying it inconsistently across the full dataset.

**One way implementation diverged:** The spec assumed the Groq baseline would be straightforward to run. In practice, Groq's free-tier daily token limit (100,000 tokens/day) was exhausted during data collection and prelabeling, requiring a switch to `llama-3.1-8b-instant` with a separate quota. This means the baseline uses a smaller model than the 70B originally specified, which likely explains the baseline's unusually low hot_take recall (0.09) — the 8B model is less capable at distinguishing subtle label boundaries from a zero-shot prompt. The comparison is still valid (zero-shot vs. fine-tuned on the same test set) but the baseline model differs from what the spec recommended.

---

## AI Usage

**Instance 1 — Heuristic prelabeling:** I used a rule-based script (`scripts/heuristic_label.py`) to prelabel ~2,400 raw posts using regex pattern matching against known analysis, hot_take, and reaction signals. The script assigned labels without any LLM call. I then manually reviewed every row, corrected mislabeled examples (changing `notes` to `CORRECTED`), deleted off-topic content, and selected the best 70 examples per label. The heuristic accuracy was roughly 70% — meaning I corrected approximately 30% of the AI-assigned labels during review.

**Instance 2 — Groq baseline classification:** Groq `llama-3.1-8b-instant` classified all 32 test examples zero-shot using the label definitions from `planning.md`. I used the output directly without modification — the baseline numbers reflect exactly what the model produced, including its strong bias toward predicting `analysis` (recall=1.00) and its near-total failure on `hot_take` (recall=0.09).

**Instance 3 — Error pattern analysis:** After reviewing the 10 wrong predictions, I identified three distinct failure patterns: (1) `hot_take` posts with argument-like surface structure misclassified as `analysis`; (2) analytical posts about specific events misclassified as `reaction`; (3) off-topic content that the model can't handle because it was never trained to reject out-of-scope inputs. Claude (this tool) helped surface the vocabulary-vs-reasoning gap as the underlying explanation — the model learned surface vocabulary proxies rather than the structural reasoning distinction I intended.

---

## Demo Video

[Watch the TakeMeter demo on Google Drive](https://drive.google.com/file/d/1QOMIA3TOKV5N-n3Cn9TngKU1qtSpdFSJ/view?usp=sharing)

---

## How to Run

```bash
# Install dependencies
pip install requests beautifulsoup4 groq

# 1. Collect raw posts from r/soccer (no API key needed)
python3 scripts/collect_data.py
python3 scripts/collect_supplement.py

# 2. Heuristic prelabeling (no API needed)
python3 scripts/heuristic_label.py

# 3. Review heuristic_labeled.csv manually, then merge
python3 scripts/merge_labeled.py
python3 scripts/check_balance.py data/soccer_labeled.csv

# 4. Fine-tune and evaluate: open Colab notebook
#    Upload data/soccer_labeled.csv
#    Paste colab/section1_label_map.py into Section 1
#    Paste colab/section5_groq_prompt.py into Section 5
#    Run all sections in order
```
