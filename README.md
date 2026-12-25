# ReqBreak

**Change one requirement and see what breaks, by how much, with the calculation and source page.**

![Changing sensor latency from 5 ms to 7 ms breaks the 20 ms limit by 1 ms](docs/demo.gif)

Engineering specs are full of numbers that depend on each other. If a sensor gets slower, is the whole system still within its limit? ReqBreak reads the numbers from your PDF, lets you confirm them, and does the maths.

> Sensor 5 ms + processing 8 ms + actuator 6 ms = 19 ms, within the 20 ms limit.
> Change the sensor to 7 ms: **21 ms, over by 1 ms.**

- **Nothing counts until you accept it.** Code finds the numbers, a local model names them, and every value shows its page and quote.
- **Plain code does the maths.** Exact numbers, mixed units, no rounding.
- **It runs on your computer.** Your documents are never uploaded.

## Install

You need [Python 3.11 or newer](https://www.python.org/downloads/) and [Git](https://git-scm.com/downloads).

```
git clone https://github.com/SudeeptiSagar/ReqBreak.git
cd ReqBreak
python -m venv .venv
```

Then, on Windows:

```
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m streamlit run app.py
```

On macOS or Linux:

```
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

Your browser opens the app. Click **Load sample** to try it straight away. The sample needs no PDF and no model.

### To read your own PDFs

Install [Ollama](https://ollama.com/download), then download a model once:

| Your computer | Command | Download |
|---|---|---|
| GPU with 8 GB or more | `ollama pull qwen3:8b` | 5.2 GB |
| No GPU | `ollama pull qwen3:4b` (about 5 seconds per sentence) | 2.5 GB |

After that, ReqBreak works with the internet off.

## How to use it

1. **Add:** upload a PDF with selectable text, type items by hand, or import a CSV.
2. **Review:** check each suggestion against its quote. Accept, edit or reject it.
3. **Budgets:** use a suggested formula, or choose the parts and the limit yourself. Then confirm it.
4. **What-if:** try a new number. See the total, the margin and the graph. Broken budgets turn red.
5. **Report:** download everything as Markdown, with sources.

Use **Save project** to keep your work. It is not saved automatically.

## Results

Measured on 25 December 2026 on a laptop with an RTX 5060 (8 GB). Details are in [docs/results.md](docs/results.md).

| Test | Result |
|---|---|
| Budget engine against known answers | 10,000 of 10,000 |
| 50 budget calculations: ReqBreak | 50 of 50 right |
| The same 50, asking `qwen3:8b` to do the maths | 42 of 50 right |
| Our own 3-page sample PDF | 8 of 8 requirements read correctly |
| 50 sentences from [real documents](https://zenodo.org/records/7118517) | 93% of values found, 84% of suggestions right |
| The same 50 with the smaller `qwen3:4b` | 93% found, 85% right |

**About the accuracy test:** the correct answers were labelled by an AI (Claude), not a person, and nobody has checked them. The same AI wrote the extraction code. Treat 93% and 84% as a first estimate.

The sample PDF is one we wrote, so it is an easy case.

## Known limits

- PDFs need selectable text. Scans do not work.
- Only numbers followed by a known unit are found. Numbers written as words, and counts such as "1000 users", are missed.
- The checks prove that a number is in the PDF, not that its name or rule (at least, at most) is right. Always review.
- Budgets are sums or single limits. Temperatures in °C and °F work only as single limits.
- Months and years use average lengths when converted.
- It helps an engineer check a spec. It does not replace a safety review.

## For developers

```
python -m pytest
python scripts/overnight_cpu.py --engine-only
```

The first runs all tests, and the second checks 10,000 budgets. The code is in `reqbreak/`: `extract/` reads PDFs, `engine/` does the maths, and `schema.py` is the data format. See [PRD.md](PRD.md) for the design and [docs/extraction.md](docs/extraction.md) for the extraction runs.

## Licence

[MIT](LICENSE). The PURE documents belong to their owners and are not included here.
