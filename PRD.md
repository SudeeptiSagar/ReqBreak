# ReqBreak: 24-hour PRD

**Start:** Thu 24 Dec, 23:20 IST. **Deadline:** Fri 25 Dec, 23:20 IST. **Feature freeze:** Fri 19:00.

## 1. What we are building

Change one requirement and see what breaks, by how much, with the calculation and source page.

**User:** an engineer who has a requirements PDF and must work out what a changed number affects.

**The one flow that must work:**

1. Upload a PDF.
2. A local model suggests values, limits and units, each with its page and exact quote.
3. The user accepts, edits or rejects each one.
4. The user confirms a budget, such as `sensor + processing + actuator <= response limit`.
5. The user changes sensor from 5 ms to 7 ms.
6. ReqBreak shows: total 21 ms, limit 20 ms, **over by 1 ms**, with sources.
7. The user downloads a report.

**Main rule:** the model only suggests. A person confirms. Plain code does all the maths.

## 2. Scope

| Must have | Only if done by 17:00 | Not in this version |
|---|---|---|
| PDFs with selectable text | CSV budget import | Scanned PDFs, Word, Jira |
| Value, limit, unit, page and quote extraction | Simple graph view | Automatic formula approval |
| Accept / edit / reject screen | Suggested budgets | Solver-based conflicts |
| Sum budgets and single limits | ReqLens comparison | Version compare |
| What-if changes and margin | | Accounts, hosting, chatbot |
| Markdown report | | Fine-tuning |
| Measured results in the README | | |

## 3. Who does what

| | Person 1: 8 GB GPU | Person 2: no GPU, 16 GB RAM |
|---|---|---|
| Owns | PDF reading, extraction, model prompts | Engine, units, UI, report |
| Files | `reqbreak/extract/`, `scripts/overnight_gpu.py` | `reqbreak/engine/`, `app.py`, `scripts/overnight_cpu.py` |
| Overnight | Large extraction run, `qwen3:8b` | Engine stress test, then small-model CPU run, `qwen3:4b` |
| Branch | `p1-extract` | `p2-engine` |

`reqbreak/schema.py` is shared. Agree on it first, and change it only when both say yes. The only thing the overnight jobs share is Person 1's small candidate filter file. Person 2's Stage A can start without it.

## 4. Shared data format

Freeze this by **23:50**. Both sides build against it.

```json
{
  "id": "REQ-001",
  "name": "sensor latency",
  "kind": "value",
  "op": "==",
  "value": 5,
  "unit": "ms",
  "doc": "demo.pdf",
  "page": 3,
  "quote": "The sensor shall respond in 5 ms.",
  "status": "suggested"
}
```

- `kind`: `value` or `limit`
- `op`: `==`, `<=` or `>=`
- `status`: `suggested`, `accepted` or `rejected`

```json
{
  "id": "BUD-001",
  "name": "end-to-end response",
  "terms": ["REQ-001", "REQ-002", "REQ-003"],
  "limit": "REQ-004",
  "confirmed": true
}
```

**Engine rules**

- Use only accepted items and confirmed budgets.
- Convert units before adding. Refuse mismatched kinds, such as ms + W, with a clear error.
- Use decimal arithmetic, not raw floats.
- For a `<=` limit, margin = limit - total. For `>=`, margin = total - limit. A negative margin is a break.
- What-if never edits the original value.

**Extraction checks, done by code**

- The quote must appear on the stated page, ignoring spacing.
- The number and unit must appear in the quote.
- Anything that fails is dropped and logged.

## 5. Timeline

| Time (IST) | Person 1 | Person 2 |
|---|---|---|
| **23:20-23:50** | Together: agree on the schema, add collaborator, make branches | Together |
| 23:50-00:40 | Install Ollama, pull `qwen3:8b`, get PURE, write GPU script | Write engine, tests and CPU script; pull `qwen3:4b` |
| 00:40-01:00 | 20-candidate pilot; fix failures | 20-case pilot; fix failures |
| **01:00** | **Start the GPU run** | **Start the CPU run** |
| 01:00-08:00 | Sleep | Sleep |
| 08:00-09:00 | Check results and failure log | Check results and failures |
| **09:00** | Together: go / no-go (section 7) | Together |
| 09:00-11:00 | Label 50 candidates, then check 25 of Person 2's | Label 50 candidates, then check 25 of Person 1's |
| 11:00-14:00 | PDF-to-suggestions function; improve the prompt | Review screen and budget screen |
| 14:00-15:00 | **Merge 1:** PDF to review screen works | **Merge 1** |
| 15:00-17:00 | Final extraction scores | What-if screen and report |
| 17:00-19:00 | **Merge 2:** full flow on both laptops | **Merge 2** |
| **19:00** | **Feature freeze** | **Feature freeze** |
| 19:00-21:30 | Bugs, results table | Bugs, README, screenshots |
| 21:30-22:30 | Clean install test; record the demo | Clean install test on the no-GPU laptop |
| 22:30-23:20 | Buffer and final push | Buffer and final push |

## 6. Overnight runs

### Rules for both

- Plug in the charger. Put the laptop on a hard, open surface.
- Turn off sleep while plugged in, and leave the lid open. Turn it back on tomorrow.
- Save each result as soon as it finishes, one JSON line at a time.
- Restarting must skip finished items.
- One failed item gets logged and skipped. It must not stop the run.
- Stop by itself at 07:45.
- **Do not start the full run until the pilot passes and restart has been tested.**

### Person 1: GPU run

**Input:** the PURE PDFs, about 34 MB: https://zenodo.org/records/7118517

1. Read each page's text. Log PDFs with no selectable text.
2. Keep only sentences containing a number and a unit. This plain-code filter keeps the job small.
3. Shuffle with a fixed seed, so a partial run still covers many documents.
4. Send each candidate, plus the sentences on either side, to `qwen3:8b` (5.2 GB download). Use thinking off, temperature 0, JSON-schema output, 4096 context and one request at a time.
5. Run the extraction checks from section 4.
6. If time remains, repeat the first 300 candidates with a second prompt for comparison.

**Sizing:** `candidates to run = seconds until 07:45 / average pilot seconds x 0.8`

**Output:** `runs/gpu/results.jsonl`, `errors.jsonl`, `summary.json`

**If it runs out of GPU memory:** close games and browsers, lower context to 2048, then switch to `qwen3:4b`.

### Person 2: CPU run

**Stage A: engine stress test.** Generate 10,000 budgets with known answers: mixed units, exact-limit cases, tiny overruns, missing values, incompatible units and what-if changes. The generator must work out the expected answer separately and not call the engine. Save every mismatch with its seed.

**Stage B: no-GPU extraction.** Use the remaining hours to run `qwen3:4b` (2.5 GB download) on the CPU, using the same candidate rule, seed, prompt and checks as Person 1. This will be slow, so size it with the same formula. It tells us whether ReqBreak is usable without a GPU.

**Output:** `runs/cpu/engine.json`, `results.jsonl`, `errors.jsonl`, `summary.json`

Person 1 sends Person 2 the candidate filter file before the pilots, so both runs see the same sentences. If it is late, start Stage A alone and add Stage B when it arrives.

### Optional: Claude Code overnight

On Person 2's laptop, let Claude Code build the review screen on its own branch, using made-up data in the shared format. Keep its permission checks on. It may stop at a usage limit or a permission prompt, so **nothing in this plan depends on it**.

## 7. 09:00 go / no-go

Look at 50 random GPU results together.

| What we see | What we do |
|---|---|
| Useful values, and some documents have parts that add up to a limit | Continue as planned |
| Useful values, but almost no linked budgets | Keep PDF extraction; the user builds budgets by hand; demo on our own sample spec |
| Mostly wrong values | Manual entry and CSV become the main input; PDF extraction is marked experimental |

The engine, what-if and report survive in all three cases, so there is always something to ship.

## 8. How we measure it

**Labelled set:** 100 candidates from PURE, picked at random *before* looking at model output. Tune the prompt on 50 and report scores on the other 50. If a candidate was used to fix the prompt, it cannot be in the reported 50.

| Measure | Target |
|---|---|
| Engine matches known answers | 100% |
| Accepted results with a valid page and quote | 100% |
| Extraction precision (value, unit and limit type all correct) | 80% or more |
| Extraction recall | Report whatever we get |
| `qwen3:8b` compared with `qwen3:4b` | Report accuracy and seconds per item |
| ReqBreak compared with asking the model to do the maths itself | Report on 50 generated budgets |

Targets are goals, not results. Publish the real numbers, including bad ones, and state that the test set is small.

## 9. Done means

- [ ] The 5 + 8 + 6 ms example passes, and 7 ms reports "over by 1 ms"
- [ ] Mixed units work, and incompatible units give a clear error
- [ ] The full flow works from a PDF on both laptops
- [ ] Every extracted value shows its page and quote
- [ ] Nothing unaccepted reaches the engine
- [ ] The report downloads and matches the screen
- [ ] The app works with the internet off, after models are downloaded
- [ ] A fresh clone installs using only the README
- [ ] The README has a demo GIF, real results and known limits

## 10. If we fall behind

Cut in this order: ReqLens comparison, graph view, suggested budgets, CSV import, second prompt, UI polish.

Never cut: the engine tests, the review step, source quotes or the clean install test.

## 11. Tech

Python 3.12, Streamlit, PyMuPDF, Pint, Pydantic, pytest, Ollama. A project is saved as one JSON file. No database, no Docker, no LangChain.

## 12. Risks

| Risk | Plan |
|---|---|
| Overnight job dies | Pilot first, save every item, restartable |
| Model invents values | Quote, number and unit checks, then human review |
| Few natural budgets in PURE | 09:00 decision; our own sample spec |
| Merge conflicts | Separate folders, frozen schema, two merge points |
| PDF rights | Do not commit PURE PDFs. The Zenodo record is marked CC BY 4.0, but the documents come from many owners |
| Library licence | PyMuPDF is AGPL or commercial. Swap to `pypdf` if we want a plain MIT project |
| Hackathon ownership | Check the rules before promoting a public repo |
