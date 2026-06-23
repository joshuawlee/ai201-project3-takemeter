# ─────────────────────────────────────────────────────────────
# COLAB SECTION 5 — Groq Zero-Shot Baseline
# Copy-paste the SYSTEM_PROMPT and USER_PROMPT_TEMPLATE variables
# into the Groq classification cell in the starter notebook.
# ─────────────────────────────────────────────────────────────
#
# The notebook's parsing logic expects the model to output
# ONLY the label name (e.g. "analysis"), nothing else.
# LABEL_MAP must already be defined (from Section 1).

# Add your Groq API key via Colab Secrets (key name: GROQ_API_KEY)
# or paste it directly (never commit it to GitHub).
from google.colab import userdata  # noqa: F401 — only works in Colab
GROQ_API_KEY = userdata.get("GROQ_API_KEY")  # or: GROQ_API_KEY = "your_key_here"

SYSTEM_PROMPT = """You are a precise text classifier for a soccer discussion forum (r/soccer).
Classify each post into exactly one category.
Respond with ONLY the label — no explanation, no punctuation, no extra text.
Valid responses (output exactly one): analysis  hot_take  reaction"""

USER_PROMPT_TEMPLATE = """Classify this r/soccer post into exactly one label.

LABEL DEFINITIONS:

analysis — The post presents a structured argument supported by specific, verifiable evidence: statistics, tactical observations, historical comparisons, or performance data. The primary purpose is to reason toward a conclusion, not express a feeling. KEY TEST: would this make sense posted a week after the relevant event, without the emotional context?

hot_take — A bold, confident opinion stated without supporting evidence. The post asserts a claim rather than argues for it — often provocative, absolute, or using superlatives. A single cherry-picked stat used to decorate an opinion is still hot_take, not analysis.

reaction — An immediate emotional response to a specific in-progress or just-concluded event (goal, result, transfer announcement, red card, injury). The dominant register is emotional, not argumentative. Tactical language used to vent about a specific event is still reaction.

DECISION RULES FOR HARD CASES:
- Emotional post + one tactical observation → reaction (if venting about a specific event)
- Opinion + one cherry-picked stat → hot_take (unless multiple pieces of evidence build a real argument)
- Post that is partly emotional, partly analytical → label by where the majority of the text falls

POST TO CLASSIFY:
{text}

Respond with exactly one word: analysis, hot_take, or reaction"""

# ── Groq classification function (paste as-is into the notebook cell) ────────

from groq import Groq
import time

_groq_client = Groq(api_key=GROQ_API_KEY)

def classify_with_groq(text):
    """
    Used by the notebook's Section 5 loop.
    Returns the label string or 'PARSE_ERROR'.
    """
    prompt = USER_PROMPT_TEMPLATE.format(text=str(text)[:800])
    try:
        completion = _groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user",   "content": prompt},
            ],
            temperature=0.0,
            max_tokens=10,
        )
        label = completion.choices[0].message.content.strip().lower()
        label = label.replace(" ", "_").replace("-", "_")
        if label in LABEL_MAP:
            return label
        return "PARSE_ERROR"
    except Exception as e:
        print(f"  Groq error: {e}")
        return "PARSE_ERROR"
