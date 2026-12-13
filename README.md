# Dukaan Analyst

Ask questions about your shop's sales in English or Roman Urdu. No formulas needed.

![Ask a question](docs/screenshot.png)
![Insights](docs/insights.png)

## Run it

    pip install -r requirements.txt
    streamlit run app.py

Click **Try it with sample shop data**, or upload a CSV with one row per sale
(for example `date, product, city, quantity, sales`). The sample data is made up.

## How it works

    question -> planner -> plan (JSON) -> validation -> Pandas -> answer and chart

The language model only chooses *what* to calculate. It never runs code, and every
number comes from Pandas. Plans are checked with Pydantic against your file's columns.

There are two planners:

- **Ollama** (used when it is running): `ollama pull qwen2.5:3b`, or set `OLLAMA_MODEL`.
  An invalid plan is sent back to the model for one retry.
- **Built-in keyword rules** (used otherwise): no model needed, so the app can be hosted
  for free.

## Insights

- **What changed** compares two finished months: the effect of the number of orders and of
  order size (these add up to the total change), and the biggest changes by product and city.
  It shows where sales changed, not the real-world cause.
- **Forecast** tries simple methods on past months, picks the one with the smallest error and
  estimates the next 3 months with a range. The shown error is from the same tests used to
  pick the method, so real error may be higher. The sample data is random, so it
  demonstrates the feature but says nothing about real forecasting accuracy.

## Evaluation

    python evaluate.py          # built-in rules
    python evaluate.py --llm    # your Ollama model

| Planner | Correct plans (of 50) |
|---|---|
| Built-in rules | 41 |
| Ollama `qwen2.5:3b` | not measured yet |

The 50 questions in `tests/questions.json` were written for this project, and one rules
fix was made after seeing the first run (40/50). Treat the score as a baseline and add
questions from real users.

## Limitations

- One CSV at a time, up to what fits in memory.
- No follow-up questions ("now only 2025") or multi-step questions yet.
- Relative dates such as "last year" are not handled by the built-in rules.
- "Unusual" means far above the typical order (interquartile range rule).
- The PDF report uses Latin characters only.

## Tests

    python -m pytest
