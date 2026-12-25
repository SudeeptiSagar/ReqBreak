# Extraction, sample and report: how to use them

For Person 2, so `app.py` and `scripts/overnight_cpu.py` can plug in. Everything here is on `p1-extract`.

## Setup

1. `pip install -r requirements.txt`
2. Unzip PURE (https://zenodo.org/records/7118517) so the PDFs sit directly in `data/pure/`.
3. Run a script below. It must print fingerprint **`5fb3ea5e11895c5c`** and 876 candidates. A different code means the two laptops have different lists: check the PDFs and the `pypdfium2` version.

## CPU run

`scripts/overnight_cpu.py` can reuse the same runner, prompt, checks and order:

```python
from reqbreak.extract.run import main
main(default_model="qwen3:4b", default_out="runs/cpu")
```

The default `--prompt judge` lets code find the numbers and rules, and the model names them. `v1` to `v3` are the older prompts.

Useful options: `--pilot`, `--limit 200`, `--prompt v1`, `--stop 07:45`, `--subset reported`. Restart with the same command. Do not open results for positions 1-100 until they are labelled.

## In the app

```python
from reqbreak.extract.pdf import ExtractionError, suggest_from_pdf
from reqbreak.report import project_report, result_row
from reqbreak.sample import load_sample

items, log = suggest_from_pdf(uploaded.getvalue(), uploaded.name, first_id=next_number, progress=show)
project = load_sample()                       # reads samples/demo.json
text = project_report(project)                # runs the engine; Markdown for st.download_button
```

- `ExtractionError` messages are safe to show on screen. Manual entry still works when it is raised.
- `log` lists dropped suggestions and why.
- `result_row(change.after)` gives the total, limit, margin and message as text. Show these on screen, so the report always matches it.
- `reqbreak.extract.normalize.standard_unit("milliseconds")` gives `"ms"`. Use it for typed units too, so manual and PDF items match.

## Labelling (09:00)

- `streamlit run scripts/label_app.py`, then commit your file in `labels/`.
- `python scripts/score.py runs/gpu --split tuning`

## CSV budgets (optional)

```python
from reqbreak.csv_import import import_budgets
items, budgets = import_budgets(uploaded.getvalue(), first_item=next_item, first_budget=next_budget)
```

Columns: `budget, role, name, op, value, unit`, where `role` is `term` or `limit`. Items arrive as `suggested` and budgets as not confirmed. A `ValueError` message is safe to show on screen.
