# TakeMeter — planning.md

> Written before data collection. Updated before any stretch features.

---

## Community

**Chosen community:** r/soccer (Reddit, ~5.4 million members)

**Why this community:** r/soccer generates constant text-heavy discourse around matches, transfers, tactics, and player/team quality. The spectrum from raw emotional reactions to detailed tactical breakdowns is wide and clearly distinguishable to anyone familiar with the space. Soccer fans in this community frequently debate what counts as a "real" take versus noise — making the analysis/hot_take/reaction distinction meaningful to actual community members, not just to a classifier designer. The volume of posts makes collecting 200+ examples from one source entirely feasible.

---

## Label Taxonomy

### `analysis`
**Definition:** A post that presents a structured argument supported by specific, verifiable evidence — statistics, tactical observations, historical comparisons, or performance data — where the primary purpose is to reason toward a conclusion, not to express a feeling.

**Decision test:** Would this post make sense if posted a week after the relevant match or event, stripped of emotional context? If yes, it's `analysis`. If it only makes sense in the heat of the moment, it's `reaction`.

**Example 1 (clear):**
> "City's press has genuinely collapsed this season. Their PPDA has dropped from 8.3 to 11.2 — they're allowing opponents nearly 3 more build-up passes per defensive action than last year. The xG conceded from open play is up 0.4 per game. This isn't noise."

**Example 2 (clear):**
> "People keep sleeping on how crucial Salah's position has changed under Slot. He's playing 10-15m narrower compared to under Klopp, which is why his crossing numbers are down but his shot-creating actions are up 2.3 per 90. He's a half-space runner now, not a winger."

**Uncertain example:**
> "That was a tactical disaster. Arteta played too high a line and paid the price — we got carved open every single time they played over the top."

→ This *could* be analysis (tactical observation) or reaction (emotional response to a specific result). See decision rule in Hard Edge Cases.

---

### `hot_take`
**Definition:** A bold, confident opinion stated without supporting evidence, where the post asserts a claim rather than argues for it — often provocative, absolute, or using superlatives, but making no attempt to reason from data.

**Decision test:** Does the post make a specific verifiable claim and then use it as evidence in a chain of reasoning? If not — if it just states the opinion — it's `hot_take`.

**Example 1 (clear):**
> "Mbappe will never win a Ballon d'Or. He doesn't have the football intelligence Messi and Ronaldo had at the same age. He's just fast — the game doesn't flow through him."

**Example 2 (clear):**
> "The Premier League is the most overrated top-division league in the world. The tactical quality is embarrassing compared to La Liga or the Bundesliga. Elite managers would rather stay in Europe."

**Uncertain example:**
> "VAR has ruined football. Every big moment gets killed by a 3-minute review. The game used to be about emotion."

→ Bold claim, no evidence, clearly assertive — `hot_take`. The phrase "used to be" isn't evidence, it's nostalgia framing.

---

### `reaction`
**Definition:** An immediate emotional response to a specific in-progress or just-concluded event — a goal, result, transfer announcement, injury, or red card — where the primary purpose is expressing a feeling, not analyzing or arguing.

**Decision test:** Does the post reference a specific real-time or very-recent event as its trigger, and is the dominant register emotional rather than argumentative? If yes, it's `reaction`.

**Example 1 (clear):**
> "YESSSS THAT GOAL WAS INSANE. What a finish from Bellingham, absolute scenes at the Bernabeu right now!! Champions League magic 🔥"

**Example 2 (clear):**
> "Can't believe we just threw that away in the 94th minute. Three points completely bottled. Same old United. I'm genuinely done caring."

**Uncertain example:**
> "That was a total disgrace. The referee gave three soft penalties and completely ruined what should've been a classic match."

→ Reaction to a specific event (the match), emotional, no argument constructed → `reaction`.

---

## Hard Edge Cases

### Case 1: Emotional reaction that includes a tactical observation

**Example:** *"That was a total tactical failure. Arteta set up way too narrow and left the flanks completely exposed — that's why we conceded three times."*

**Why it's hard:** The post makes a tactical point (too narrow, exposed flanks) but is clearly venting about a specific result. Two annotators might split between `reaction` and `analysis`.

**Decision rule:** Label it **`reaction`** if the tactical claim is used as a reason to vent and the post doesn't build a case with evidence. Label it **`analysis`** only if the post provides evidence (stats, formations, specific examples) and argues a point that holds independently of the emotional moment. The test: would you forward this post to a tactics podcast as an interesting argument? If no — it's `reaction`.

---

### Case 2: Opinion post backed by exactly one cherry-picked statistic

**Example:** *"Messi is overrated — he only won 1 World Cup in his whole career while carrying all those squad players."*

**Why it's hard:** There's a "fact" cited (one World Cup), but it's decorative rather than part of a chain of reasoning. This looks like it could be `analysis`.

**Decision rule:** Label it **`hot_take`** unless the post uses multiple pieces of specific evidence assembled into a coherent argument. A single stat selected for effect — especially one that frames a bold claim rather than genuinely exploring the question — stays `hot_take`. The rule: evidence has to do work in the argument, not just decorate an opinion.

---

### Case 3: Long reaction post that also contains analysis

**Example:** *"Full-time whistle. Absolutely gutted. That said — watching back the second half, Guardiola's decision to play without a striker really did cost us. They had no one to hold up play when we needed to relieve pressure, and the midfield ended up doing tracking runs they had no energy for."*

**Why it's hard:** The post opens as `reaction` but shifts into a tactical observation.

**Decision rule:** Label by **primary register and purpose**. If the post opens emotionally and uses the match as a springboard to say something worth arguing, look at where the bulk of the text falls. A 1-sentence reaction + 3-sentence tactical case → `analysis`. A 3-sentence emotional vent + 1-sentence observation → `reaction`. When split evenly, default to `reaction` (it's the safer label if you can't clearly identify an argument being constructed).

---

## Data Collection Plan

**Source:** r/soccer (public Reddit JSON API — no authentication required)

**Collection method:** Python script (`scripts/collect_data.py`) that fetches posts and top-level comments from multiple endpoints. No Reddit account or API key needed.

**Target distribution:**
| Label | Target count |
|-------|-------------|
| `analysis` | 70 |
| `hot_take` | 70 |
| `reaction` | 70 |
| **Total** | **~210** |

**What to collect per label:**
- **`reaction`**: Comments from match threads (search "match thread"), posts with score-related flairs during live events, title posts reacting to transfer announcements or injuries.
- **`hot_take`**: Self-post titles with opinion framings, posts tagged "Discussion" where the title states a bold claim without evidence, comments that assert without arguing.
- **`analysis`**: Posts referencing xG, PPDA, formations, or tactical breakdowns; comments in "Tactical" or "Analysis" flaired threads; long-form comments with specific stats.

**If a label is underrepresented after 200 examples:**
Run targeted searches: for `analysis`, search "xG OR tactics OR formation OR statistics"; for `hot_take`, search "unpopular opinion OR change my mind OR fight me"; for `reaction`, search any live match thread from the past 7 days.

**Annotation process:**
1. Run collection script → `data/raw_posts.csv` (~300-400 raw posts, unlabeled).
2. Run pre-labeling script → `data/prelabeled_posts.csv` (Groq applies labels I then review).
3. Review every single label manually, correct errors, document difficult cases.
4. Final labeled dataset → `data/soccer_labeled.csv` (200+ examples, one label each).

**AI-assisted pre-labeling disclosure:** Groq `llama-3.3-70b-versatile` will be used to pre-label examples using the label definitions from this document. Every AI-assigned label will be personally reviewed and corrected. Pre-labeled examples that I changed will be tracked in the `notes` column.

---

## Evaluation Metrics

**Primary metric: macro-averaged F1**

Accuracy alone is insufficient for this task because:
1. If one label is slightly more common than the others, a model that just predicts the majority class could get acceptable accuracy while failing on two of three labels entirely.
2. Macro-F1 weights each class equally — it penalizes a model that ignores a minority class, which matters here since each label distinction is equally meaningful in the community context.

**Additional metrics I will report:**
- **Per-class precision, recall, F1**: tells me exactly which label boundaries the model struggles with.
- **Confusion matrix**: shows the *direction* of errors (does the model confuse `hot_take` with `analysis`, or `hot_take` with `reaction`? These have very different implications for what went wrong).
- **Overall accuracy**: reported for comparability with the zero-shot baseline.

**Why not just accuracy:** A model that gets 66% accuracy might be predicting `reaction` for 2/3 of examples and never predicting `analysis` at all. Per-class metrics reveal this immediately; accuracy hides it.

---

## Definition of Success

**Threshold for "genuinely useful":** Macro-averaged F1 ≥ 0.70 across all three classes, with no single class F1 below 0.55.

**Why these numbers:** 0.70 macro-F1 means the model is reliably distinguishing all three types of discourse — not just one or two. A floor of 0.55 per class ensures no label is being essentially ignored. For a 3-class problem with inherently subjective labels (even I struggled on some examples), this is a realistic threshold that indicates real learning.

**Minimum acceptable for deployment:** Macro-F1 ≥ 0.65, with the baseline zero-shot model clearly below this. If fine-tuning adds less than 5 percentage points over the baseline, it's worth investigating why (data quality, label inconsistency, or genuinely easy task).

**What I would accept as "good enough":** Macro-F1 ≥ 0.65 with the fine-tuned model beating the zero-shot baseline by ≥ 0.10. This means fine-tuning genuinely learned something the general model couldn't do without task-specific training.

---

## AI Tool Plan

### 1. Label stress-testing (done before data collection)
Give Claude the label definitions and edge case rules above, and ask it to generate 10-15 posts that sit at the boundary between two labels — especially the `reaction`/`analysis` border and the `hot_take`/`analysis` border. If any generated posts can't be cleanly labeled using my decision rules, tighten the definition before annotating 200 examples. This is cheaper to fix now than after labeling.

### 2. Annotation assistance
Use Groq `llama-3.3-70b-versatile` to pre-label the raw collected posts using the label definitions verbatim from this document. Track which examples were pre-labeled in the `notes` column of the CSV. Manually review and correct every single label — particularly any example where the Groq label and my intuition diverge, because those are the edge cases worth documenting. Target review time: 1-2 seconds per obvious example, up to 30 seconds per uncertain one.

### 3. Failure analysis (post-training)
After running the fine-tuned model evaluation, paste all misclassified examples into Claude and ask: "What patterns do you see in these wrong predictions? Look for: common label pair confused, post length, use of sarcasm, presence of one specific stat, emotional language in otherwise analytical posts." Verify every pattern Claude identifies by rereading the examples myself. Patterns I can't personally confirm by reading don't go in the evaluation report.

---

## Stretch Features (update before starting)

*Will update this section if pursuing stretch features.*

- [ ] Inter-annotator reliability
- [ ] Confidence calibration
- [ ] Error pattern analysis
- [ ] Deployed interface
