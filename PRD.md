# ReqBreak: 24-hour PRD

**Start:** Thu 24 Dec, 23:20 IST. **Deadline:** Fri 25 Dec, 23:20 IST. **Feature freeze:** Fri 19:00.

## 1. What we are building

Change one requirement and see what breaks, by how much, with the calculation and source page.

**User:** an engineer who has a requirements PDF and must work out what a changed number affects.

**The one flow that must work:**

1. Upload a PDF.
2. A local model suggests values, limits and units, each with its page and exact quote.
3. The user accepts, edits or rejects each one, and can add missing ones by hand.
4. The user confirms a budget, such as `sensor + processing + actuator <= response limit`.
5. The user changes sensor from 5 ms to 7 ms.
6. ReqBreak shows: total 21 ms, limit 20 ms, **over by 1 ms**, with sources.
7. The dependency graph shows the broken budget and its limit in red.
8. The user downloads a report and saves the project.

**Main rule:** the model only suggests. A person confirms. Plain code does all the maths.

**How it runs:** on your own laptop, including the model. Files never leave the machine.

## 2. Scope

| Must have | Only if done by 17:00 | Not in this version |
|---|---|---|
| PDFs with selectable text | CSV budget import | Scanned PDFs, Word, Excel, Jira |
| Value, limit, unit, page and quote extraction | Suggested budgets | Automatic formula approval |
| Accept / edit / reject screen | ReqLens comparison | Solver-based conflicts |
| Manual entry | | Version compare |
| Sum budgets and single limits | | Suggested fixes, linked tests |
| What-if changes and margin | | Duplicate and vague-wording checks |
| Dependency graph, broken items in red | | Accounts, chatbot |
| Save and reopen a project | | Online demo |
| "Load sample" button | | Fine-tuning |
| Markdown report | | |
| Measured results in the README | | |

## 3. Who does what

| | Person 1: 8 GB GPU | Person 2: no GPU, 16 GB RAM |
|---|---|---|
| Owns | PDF reading, extraction, model prompts, "Load sample", report | Engine, units, UI, manual entry, graph, save / reopen, sample files |
| Files | `reqbreak/extract/`, `reqbreak/sample.py`, `reqbreak/report.py`, `scripts/overnight_gpu.py` | `reqbreak/engine/`, `reqbreak/graph.py`, `app.py`, `samples/`, `scripts/overnight_cpu.py` |
| Overnight | Large extraction run, `qwen3:8b` | Engine stress test, then small-model CPU run, `qwen3:4b` |
| Branch | `p1-extract` | `p2-engine` |

`reqbreak/schema.py` is shared. Agree on it first, and change it only when both say yes. The only thing the overnight jobs share is Person 1's small candidate filter file. Person 2's Stage A can start without it.

Person 1 writes "Load sample" and the report as plain functions. Person 2 adds their buttons to `app.py`, so only one person edits that file.

**Sample files, made by Person 2 tonight:**

- `samples/demo.pdf`: 1 to 3 pages we write ourselves, with selectable text, containing the 5 + 8 + 6 <= 20 ms example.
- `samples/demo.json`: the same example as a saved project, with items accepted and the budget confirmed.

## 4. Shared data format

Freeze this by **23:50**. Both sides build against it.

**Requirement item**

The model returns a **list of zero or more items** for each candidate. "Sensor 5 ms and processing 8 ms" gives two items. A sentence with no requirement gives an empty list.

```json
{
  "id": "REQ-001",
  "name": "sensor latency",
  "kind": "limit",
  "op": "<=",
  "value": "5",
  "unit": "ms",
  "source": "pdf",
  "doc": "demo.pdf",
  "page": 3,
  "quote": "The sensor shall respond within 5 ms.",
  "original_value": "5",
  "original_unit": "ms",
  "status": "suggested"
}
```

- `kind`: `value` (a stated number) or `limit` (a bound). A `value` always uses `==`. A `limit` uses one of the other operators.
- `op`: `==`, `<`, `<=`, `>` or `>=`. "Less than" is `<`. "Within", "at most" and "no more than" are `<=`.
- `value`: the plain number, always as text, so `"5.1"` never becomes a raw float. "1,000" is stored as `"1000"`.
- `unit`: the standard form, such as `ms`.
- `source`: `pdf`, `manual` or `csv`. Only `pdf` items need `doc`, `page` and `quote`. For other sources these are `null`.
- `original_value`, `original_unit`: copied exactly as first written or typed, such as "1,000" and "milliseconds". Code, not the model, turns these into `value` and `unit`. Edits change `value` and `unit`, never these.
- `status`: `suggested`, `accepted` or `rejected`. Manual items start as `accepted`, because a person typed them.

**Budget**

```json
{
  "id": "BUD-001",
  "name": "end-to-end response",
  "terms": ["REQ-001", "REQ-002", "REQ-003"],
  "limit": "REQ-004",
  "confirmed": true
}
```

A single limit check is a budget with one term.

**What-if change**

```json
{"req_id": "REQ-001", "new_value": "7", "unit": "ms"}
```

**Saved project**

```json
{"schema_version": 1, "items": [], "budgets": [], "what_if": []}
```

**Engine rules**

- Use only accepted items and confirmed budgets. If any term or the limit is not accepted, show the budget as incomplete and give no total.
- `limit` must point to an item of kind `limit`.
- Terms can be limits as well as values, because specs often say "sensor shall respond within 5 ms". The total is then the worst case:

| Budget limit | Allowed terms | Margin | Breaks when |
|---|---|---|---|
| `<=` | `==`, `<`, `<=` | limit - total | margin < 0 |
| `<` | `==`, `<`, `<=` | limit - total | margin <= 0 |
| `>=` | `==`, `>`, `>=` | total - limit | margin < 0 |
| `>` | `==`, `>`, `>=` | total - limit | margin <= 0 |

- Refuse any other term, with a clear error. When any term is `<`, a `<` budget at margin 0 is technically safe, but we still flag it. That is the cautious answer.
- Convert units before adding. Refuse mismatched kinds, such as ms + W, with a clear error.
- °C and °F work only in single-limit checks. Refuse them in sums, with a clear error.
- Use decimal arithmetic, not raw floats.
- Changing which items a budget uses as terms or limit sets `confirmed` back to `false`. The user must confirm it again. What-if changes do not do this.
- What-if never edits the saved value. It can change a term or the limit.

**Extraction checks, done by code on `pdf` items before review**

- The quote must appear on the stated page, ignoring spacing.
- `original_value` and `original_unit` must appear in the quote.
- The original unit must convert to a known standard unit.
- Anything that fails is dropped and logged.
- A later edit by the user does not re-run these checks. The screen and report show both the original and the edited value.

## 5. Timeline

| Time (IST) | Person 1 | Person 2 |
|---|---|---|
| **23:20-23:50** | Together: agree on the schema, add collaborator, make branches, add an MIT `LICENSE` and `.gitignore` | Together. Start model downloads now |
| 23:50-00:40 | Check Ollama and `qwen3:8b`, get PURE, write GPU script. Send the filter file first | Write engine, tests and CPU script; check `qwen3:4b` |
| 00:40-01:00 | 20-candidate pilot; fix failures | 20-case pilot; fix failures; make the sample files |
| **01:00** | **Start the GPU run** | **Start the CPU run** |
| 01:00-08:00 | Sleep | Sleep |
| 08:00-09:00 | Check run summary and failure log | Check run summary and failures |
| **09:00** | Together: go / no-go (section 7) | Together |
| 09:00-11:00 | Label 50 candidates, then check 25 of Person 2's | Label 50 candidates, then check 25 of Person 1's |
| 11:00-14:00 | PDF-to-suggestions function; improve the prompt | Review screen with manual entry, budget screen, save / reopen |
| 14:00-15:00 | **Merge 1:** PDF to review screen works | **Merge 1** |
| **15:00** | **Behind? Start cutting (section 10)** | **Same check** |
| 15:00-17:00 | Final extraction scores, "Load sample", report | What-if screen, dependency graph |
| 17:00-19:00 | **Merge 2:** full flow on both laptops | **Merge 2** |
| **19:00** | **Feature freeze** | **Feature freeze** |
| 19:00-21:30 | Bugs, results table | Bugs, README, screenshots |
| 21:30-22:30 | Clean install test; record the demo | Clean install test on the no-GPU laptop |
| 22:30-23:20 | Buffer and final push | Buffer and final push |

If the sample files are not done by 01:00, start the overnight run anyway and make them at 08:00.

## 6. Overnight runs

### Rules for both

- Plug in the charger. Put the laptop on a hard, open surface.
- Turn off sleep while plugged in, and leave the lid open. Turn it back on tomorrow.
- Check free disk space first. Ollama stores models on drive C by default.
- Save each result as soon as it finishes, one JSON line at a time.
- Restarting must skip finished items.
- One failed item gets logged and skipped. It must not stop the run.
- Stop by itself at 07:45.
- **Do not start the full run until the pilot passes and restart has been tested.**

### Candidate order, same for both

Shuffle all candidates once with a fixed seed. Both runs go through the list from the start.

| Position in the list | Used for |
|---|---|
| 1-100 | Labelled set. **Nobody looks at model output for these until labelling is done** |
| 101 onwards | Go / no-go samples and free inspection |
| Last 20 | Pilots |

### Person 1: GPU run

**Input:** the PURE PDFs, about 34 MB: https://zenodo.org/records/7118517

1. Read each page's text. Log PDFs with no selectable text.
2. Keep only sentences containing a number and a unit. This plain-code filter keeps the job small.
3. Shuffle with the fixed seed, so a partial run still covers many documents.
4. Send each candidate, plus the sentences on either side, to `qwen3:8b` (5.2 GB download). Use thinking off, temperature 0, JSON-schema output, 4096 context and one request at a time.
5. Run the extraction checks from section 4.
6. If time remains, run 300 candidates from position 101 onwards with a second prompt for comparison.

**Sizing:** `candidates to run = seconds until 07:45 / average pilot seconds x 0.8`

**Output:** `runs/gpu/results.jsonl`, `errors.jsonl`, `summary.json`

**If it runs out of GPU memory:** close games and browsers, lower context to 2048, then switch to `qwen3:4b`.

### Person 2: CPU run

**Stage A: engine stress test.** Generate 10,000 budgets with known answers: mixed units, exact-limit cases for all four limit operators, limits used as terms, refused terms, tiny overruns, missing values, incompatible units, temperatures (single limits pass, sums are refused) and what-if changes. The generator must work out the expected answer separately and not call the engine. Save every mismatch with its seed.

**Stage B: no-GPU extraction.** Use the remaining hours to run `qwen3:4b` (2.5 GB download) on the CPU, using the same candidate order, prompt and checks as Person 1. This will be slow, so size it with the same formula. It tells us whether ReqBreak is usable without a GPU.

**Output:** `runs/cpu/engine.json`, `results.jsonl`, `errors.jsonl`, `summary.json`

Person 1 sends Person 2 the candidate filter file before the pilots, so both runs see the same sentences. If it is late, start Stage A alone and add Stage B when it arrives.

### Optional: Claude Code overnight

On Person 2's laptop, let Claude Code build the review screen on its own branch, using made-up data in the shared format. Keep its permission checks on. It may stop at a usage limit or a permission prompt, so **nothing in this plan depends on it**.

## 7. 09:00 go / no-go

Look at 50 random GPU results together, taken only from position 101 onwards.

| What we see | What we do |
|---|---|
| Useful values, and some documents have parts that add up to a limit | Continue as planned |
| Useful values, but almost no linked budgets | Keep PDF extraction; the user builds budgets by hand; demo on our own sample spec |
| Mostly wrong values | Manual entry becomes the main input, plus CSV if there is time; PDF extraction is marked experimental |

The engine, what-if, graph and report survive in all three cases, so there is always something to ship.

## 8. How we measure it

**Labelled set:** candidates 1-100 from the shuffled PURE list, labelled *before* anyone sees model output for them. Odd positions are for tuning the prompt. Even positions are the reported 50, and are never used to change it.

After the prompt is final, run both models again on the reported 50 and use those scores. If the CPU cannot finish in time, report how many it completed and compare both models on those only.

| Measure | Target |
|---|---|
| Engine matches known answers | 100% |
| Accepted `pdf` items with a valid page and quote | 100% |
| Extraction precision (value, unit and limit type all correct) | 80% or more |
| Extraction recall **on filtered candidates** | Report whatever we get |
| Requirements missed by the filter | Check 5 full pages by hand and report the count |
| `qwen3:8b` compared with `qwen3:4b` | Report accuracy and seconds per item |
| ReqBreak compared with asking the model to do the maths itself | Report on 50 generated budgets |

Recall on filtered candidates does not count anything the number filter dropped. Always say so next to the score.

Targets are goals, not results. Publish the real numbers, including bad ones, and state that the test set is small.

## 9. Done means

- [ ] The 5 + 8 + 6 ms example passes, and 7 ms reports "over by 1 ms"
- [ ] A total of exactly 20 ms passes `<= 20 ms` and breaks `< 20 ms`
- [ ] Limits work as budget terms, and wrong-direction terms are refused
- [ ] Mixed units work, and incompatible units give a clear error
- [ ] Temperatures work in single-limit checks and are refused in sums
- [ ] One sentence with two values gives two items
- [ ] Changing a budget's terms or limit asks for confirmation again
- [ ] The full flow works from a PDF on both laptops
- [ ] Every item from a PDF shows its page and quote; manual items are marked as manual
- [ ] Nothing unaccepted reaches the engine
- [ ] The graph shows requirement -> budget -> limit, and turns red when a what-if breaks it
- [ ] A saved project reopens with the same items, budgets and results
- [ ] "Load sample" works without a PDF or a model
- [ ] The report downloads and matches the screen
- [ ] The app works with the internet off, after models are downloaded
- [ ] A fresh clone installs using only the README
- [ ] The README has a demo GIF, real results and known limits

## 10. If we fall behind

Cut in this order: ReqLens comparison, suggested budgets, CSV import, second prompt, UI polish.

Never cut: the engine tests, the review step, manual entry, the dependency graph, source quotes or the clean install test.

## 11. Tech

**Changed on 25 December 2026:** the Streamlit screens were replaced by a small Starlette server and plain HTML, CSS and JavaScript (`reqbreak/web/`), so long documents stay fast and readable. Mentions of Streamlit and `reqbreak/graph.py` elsewhere in this plan describe the first version.

**Also changed on 25 December 2026:** those screens were rebuilt with Next.js, anime.js and React Bits (`frontend/`). They are exported as plain files into `reqbreak/web/static/`, so running ReqBreak still needs only Python.

**Added on 25 December 2026, after the first version was finished.** The rule is the same: a model suggests, a person confirms, plain code calculates.

| Feature | How it works | Code |
|---|---|---|
| Links between requirements | Written references and repeated sentences are found by code. For the rest, shared rare words and meaning vectors pick 8 likely partners, the local model rates each pair, and code drops any link whose quoted words are not in the text | `links.py` |
| Chain reaction | A broken limit that is part of another budget is moved, and that budget is checked too. Accepted links are followed in the same way | `chain.py` |
| Repairs | Exact maths, rounded to the safe side, then checked by the engine | `fixes.py` |
| Real PDF page | The browser draws the page and marks the sentence. The PDF stays in the browser | `frontend/lib/page.worker.js` |
| Requirement types | A small model we trained on the PROMISE NFR data set. It stays silent when it is not sure | `types.py` |

These need two additions to the shared data format. Both are optional, so older projects still open: `links` in the project (`a` needs `b`, or they conflict or repeat, with `quote`, `found_by` and `status`), and `type` in a statement, set only when a person chooses it. Person 2 should check both.

**Hosting:** the public version runs on Vercel, which limits uploads to 4.5 MB and keeps nothing between requests. So there the browser reads the PDF with PDFium and sends only the packed text to `/api/read`, which answers in one go.

Python 3.11 or newer, Starlette, pypdfium2, Pint, Pydantic, pytest, Ollama. A project is saved as one JSON file. No database, no LangChain. Docker is only for hosting.

- **Map:** drawn as SVG from the confirmed budgets, at most 12 boxes in a column.
- **Licence:** MIT.
- **`.gitignore`:** `runs/`, `data/` (where the PURE PDFs go), virtual environments and saved projects. `samples/` is committed.

## 12. Risks

| Risk | Plan |
|---|---|
| Overnight job dies | Pilot first, save every item, restartable |
| Model invents values | Quote, number and unit checks, then human review |
| Few natural budgets in PURE | 09:00 decision; our own sample spec |
| Too much for one day | Behind-schedule check at 15:00, and the cut order in section 10 |
| Merge conflicts | Separate folders, frozen schema, two merge points |
| PDF rights | Do not commit PURE PDFs. The Zenodo record is marked CC BY 4.0, but the documents come from many owners |
