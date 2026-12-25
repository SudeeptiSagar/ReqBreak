# ReqBreak

**Change one requirement and see what breaks, by how much, with the calculation and source page.**

**[Try it online: reqbreak.vercel.app](https://reqbreak.vercel.app)**

![Changing the flight computer from 6 ms to 14 ms puts the response time over its limit by 6 ms](docs/demo.gif)

Engineering specs are full of numbers that depend on each other. If a sensor gets slower, is the whole system still within its limit? ReqBreak reads the numbers from your PDF, lets you confirm them, and does the maths.

> Sensor 5 ms + processing 8 ms + actuator 6 ms = 19 ms, within the 20 ms limit.
> Change the sensor to 7 ms: **21 ms, over by 1 ms.**

- **Nothing counts until you accept it.** Code finds the numbers, a local model names them, and every value shows its page and quote.
- **Plain code does the maths.** Exact numbers, mixed units, no rounding.
- **It follows the change.** If a budget breaks, ReqBreak shows which limit would have to move, which budgets that reaches, and which linked requirements to read again.
- **It suggests repairs.** Small number changes that bring a broken budget back within its limit. Each one is checked by the same maths before you see it.
- **It shows the real page.** Open the PDF page with the sentence marked, on a computer or a phone.
- **It handles long documents.** 1,167 requirements open in about a second, and no chart draws more than a screenful.
- **It flags wording nobody can test,** such as "faster", "easy" or "TBD", and asks the question you need to answer.
- **It runs on your computer.** When you run it yourself, your documents never leave it.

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
.venv\Scripts\python app.py
```

On macOS or Linux:

```
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

Your browser opens the app. Click **Open the drone example** to try it straight away: 551 requirements, 36 budgets, one of them broken.

### Better names with a local model (optional)

ReqBreak reads PDFs without any model, but the names it gives to values are rougher. For better names, install [Ollama](https://ollama.com/download), then download a model once:

| Your computer | Command | Download |
|---|---|---|
| GPU with 8 GB or more | `ollama pull qwen3:8b` | 5.2 GB |
| No GPU | `ollama pull qwen3:4b` (5 to 16 seconds per sentence, in the background) | 2.5 GB |

For documents without numbered chapters, `ollama pull all-minilm` (46 MB) also gives better groups. After that, ReqBreak works with the internet off.

## How to use it

1. **Add a PDF** with selectable text. You can also type values by hand or import a CSV.
2. **Requirements:** check each value against its sentence, then accept, edit or reject it. Unclear wording is marked. Keys: `j` and `k` move, `a` accepts, `r` rejects, `x` selects, `/` searches.
   **See it on page** opens the PDF at the marked sentence. **Type** is a guess from our own small model, and you can change it.
3. **Budgets:** use a suggested formula, or choose the parts and the limit yourself. Type another number to see at once what breaks, how far the change travels, and **ways to fix it**.
4. **Map:** see which parts feed which budgets, and the limit each one must meet. **Linked requirements** shows which requirements need each other. Press **Find links** to get suggestions, then accept or reject them. References such as "see SRS-159" and repeated sentences are found without a model. The rest need Ollama.
5. **Compare:** add a newer version of the PDF to see what changed and which budgets it would break.
6. **File:** save the project, or download a report with every calculation and source.

Your work is kept in your browser between visits. Use **Save project file** to back it up or share it.

## Results

Measured on 25 December 2026 on a laptop with an RTX 5060 (8 GB). Details are in [docs/results.md](docs/results.md). We also tested a clean install on a [laptop with no GPU](docs/no-gpu-test.md).

| Test | Result |
|---|---|
| Budget engine against known answers | 10,000 of 10,000 |
| 50 budget calculations: ReqBreak | 50 of 50 right |
| The same 50, asking `qwen3:8b` to do the maths | 42 of 50 right |
| Our 551-requirement drone PDF: requirements read, and planted wording problems found | 551 of 551, and 84 of 84 with no false alarms |
| A [real 1999 specification](https://zenodo.org/records/7118517), 1,167 requirements | shown in 0.8 seconds |
| 62 real documents merged into one, 2,833 pages and 10,220 requirements | shown in 5 seconds |
| Our own 3-page sample PDF | 8 of 8 requirements read correctly |
| Links between requirements in real documents | 26 of 30 suggestions right, but only 27% of the links the authors wrote were found |
| Requirement types, on projects the model had never seen | 70% right, and 78% when it is sure enough to show one. `qwen3:8b` gets 59% |
| 50 sentences from [real documents](https://zenodo.org/records/7118517) | 93% of values found, 84% of suggestions right |
| The same 50 with the smaller `qwen3:4b` | 93% found, 85% right |
| The same 50 with `qwen3:4b` reading the numbers itself, our first version | 29% found, 36% right |

**About the accuracy test:** the correct answers were labelled by an AI (Claude), not a person, and nobody has checked them. The same AI wrote the extraction code. Treat 93% and 84% as a first estimate. It also judged the link suggestions, without seeing which design made them.

We wrote both sample PDFs, so they are easy cases. We have not measured how good the wording flags are on real documents.

## Known limits

- Links are suggestions. Some are wrong and many are missed, so check them, and add your own. Which of the two needs the other is often a guess, and **Swap** turns it round. Only accepted ones count.
- The online version has no model, so there it only finds links the authors wrote themselves and repeated sentences. You can always add a link by hand.
- Repairs know the numbers, not the engineering. A 2% lighter camera may not exist.
- Marked pages need the PDF in this browser. If you open a saved project somewhere else, choose the PDF again.

- PDFs need selectable text. Scans do not work.
- Only numbers followed by a known unit are found. Numbers written as words, and counts such as "1000 users", are missed.
- Wording flags come from a list of words and patterns. They miss some problems, and some flagged words are fine in context. You can dismiss them.
- The checks prove that a number is in the PDF, not that its name or rule (at least, at most) is right. Always review.
- Budgets are sums or single limits. Temperatures in °C and °F work only as single limits.
- Months and years use average lengths when converted.
- It helps an engineer check a spec. It does not replace a safety review.

## Put it on a server

The public site, [reqbreak.vercel.app](https://reqbreak.vercel.app), runs on Vercel. To update it, run `npx vercel login` once in this folder, then `npx vercel --prod`. On a hosted site your browser reads the PDF itself, so the PDF never leaves your device: only its text is sent, and it is not kept. There is no local model there, so names are rougher.

The `Dockerfile` runs ReqBreak without a model. To host it another way, add `--host 0.0.0.0`: without that, only the computer it runs on can open it. Uploaded PDFs are read in memory, kept for at most an hour, and never written to disk. There are no accounts: each person's project stays in their own browser.

## For developers

```
python -m pip install -r requirements-dev.txt
python -m pytest
python scripts/overnight_cpu.py --engine-only
```

The last two run all tests and check 10,000 budgets. The code is in `reqbreak/`: `extract/` reads PDFs, `engine/` does the maths, `links.py`, `chain.py`, `fixes.py` and `types.py` are the links, chain reaction, repairs and requirement types, `web/` is the server and the finished screens, and `schema.py` is the data format. See [PRD.md](PRD.md) for the design and [docs/extraction.md](docs/extraction.md) for the extraction runs.

The screens are written in `frontend/` with Next.js, anime.js and React Bits, and the built files are kept in `reqbreak/web/static/`, so you only need Node to change them:

```
cd frontend
npm install
npm run build
```

## Licence

[MIT](LICENSE). The PURE documents belong to their owners and are not included here. The requirement type model was trained on the [PROMISE NFR data set](https://doi.org/10.5281/zenodo.268542) (CC BY 4.0).
