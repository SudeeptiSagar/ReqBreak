# Measured results

Measured on 25 Dec 2026 on a laptop with an RTX 5060 (8 GB).

| Measure | Result |
|---|---|
| Engine against known answers | 10,000 of 10,000 budgets (`scripts/overnight_cpu.py --engine-only`) |
| Our own `demo.pdf`, whole PDF to suggestions | 8 of 8 requirements correct. We wrote this file, so it is an easy case |
| `qwen3:8b` on PURE, first version (prompt v1) | 856 sentences from 50 documents, 0 failures, 1.3 s each on average |
| `qwen3:4b` with the GPU turned off, on the same laptop | About 5 s per sentence (11 sentences timed) |

## Reading real documents

Each test is 50 sentences from PURE. A suggestion is right only if its number, unit and rule (at most, at least, is) all match the label. Names are not scored.

| Test | Version | Precision | Recall |
|---|---|---|---|
| **Fresh 50** (positions 601-650) | **Current, `qwen3:8b`** | **84%** (52 of 62) | **93%** (52 of 56) |
| | Current, `qwen3:4b` | 85% (52 of 61) | 93% (52 of 56) |
| | Old prompt v1, `qwen3:8b` | 83% (29 of 35) | 52% (29 of 56) |
| Reported 50 (even positions 2-100) | Current, `qwen3:8b` | 80% (49 of 61) | 88% (49 of 56) |
| | Current, `qwen3:4b` | 80% (49 of 61) | 88% (49 of 56) |
| | Old prompt v1, `qwen3:8b` | 97% (32 of 33) | 57% (32 of 56) |
| Tuning 50 (odd positions 1-99) | Current, `qwen3:8b` | 94% (59 of 63) | 98% (59 of 60) |

Precision: how many suggestions were right. Recall: how many labelled items were found.

**Read these with care:**

- **An AI made the labels, not a person.** Claude Opus 5.6 labelled the sentences and also wrote the extraction code. Nobody has checked the labels, and they may share its blind spots.
- The labels for the fresh 50 were made after the extraction code was committed. That makes it the cleanest test. The other 100 sentences had been read before the code was written, and the tuning 50 were used to improve it.
- Small code fixes came later (powers such as `10^-1`). All three tests were run again on the final code with `qwen3:8b`, and the scores did not change.
- The fresh labels leave out three pixel values by mistake (positions 612 and 630). We noticed after scoring and did not change them, so a correct suggestion there counts as wrong.
- 50 sentences is a small test. A few answers either way move a score by several points.
- Recall covers only sentences that were looked at. See the next section for what never gets that far.

## Requirements the filter misses

Five random pages were read in full. They hold 12 requirements with a number.

| | Found |
|---|---|
| Before | 3 of 12 |
| Now | 9 of 12 |

- The first version silently dropped any piece of text over 600 characters, which lost whole bullet lists. The app now cuts long text into pieces. Across PURE it reads 1,176 sentences, up from 876.
- The 3 still missed use units ReqBreak does not know, such as "1000 customers" and "200 products per second".
- The accuracy tests above still use the first sentence list, so they stay comparable.

## How the current version works

1. Code finds every number with a known unit.
2. Code reads the rule from the words around it ("within", "no more than", "at least").
3. The model names each number and says whether it is really about the system.

The first version asked the model for all of it. It missed many numbers, and misread some, such as 8,000 ft as 8 ft. This is also why the small and large models now score almost the same.

## Long documents

Measured in the browser on the same laptop, from choosing the file to seeing the results.

| Document | Pages | Requirements | Shown after | Table opens | Accept every value |
|---|---|---|---|---|---|
| `1999 - tcs.pdf` (PURE) | 148 | 1,167 | 0.8 s | 32 ms | 164 in 0.12 s |
| 62 PURE documents merged into one | 2,833 | 10,220 | 5.0 s | 26 ms | 1,259 in 0.41 s |

- The model's better names arrive in the background, at a little over a second per sentence that has a value. Reviewing can start before that.
- Our drone sample has 551 requirements with 84 planted wording problems and one planted conflict. ReqBreak finds all of them and flags nothing else. We wrote both the sample and the rules, so this shows the code works. It does not show how good the flags are on real documents.
- Comparing the drone sample with its second issue finds the 2 changed values, 11 reworded, 14 added and 3 removed requirements, and the 2 budgets that break.

## Doing the maths: ReqBreak against the model alone

50 generated budgets, 3 to 6 parts each, mixed us / ms / s. Half break their limit, often by a small amount.

| | Total right | Margin right | Verdict right | All three right |
|---|---|---|---|---|
| `qwen3:8b` alone | 46 | 42 | 46 | 42 of 50 |
| ReqBreak engine | 50 | 50 | 50 | 50 of 50 |

- All 4 wrong verdicts were false alarms: the model said a budget was broken when it was fine.
- The model was asked to show its working first, with thinking off and temperature 0. A larger model, or thinking on, may do better.
- ReqBreak was given the numbers directly. This compares the maths only, not reading a PDF.
- An earlier version of this test used text answer fields. The model often left them blank after correct working and scored 6 of 50. We judged that unfair, changed the fields to numbers and reran it.

## Links between requirements

Compared with a design we made earlier for a Honeywell problem: group similar requirements, then ask the model to list the links inside each group and across groups. We rebuilt it from its written description, so our version may differ from the original. Both used the same documents, embedder and models.

**The test:** 540 requirements from 6 PURE documents. Their authors wrote 82 references such as "see SSS551". We hid those references and counted how many of the links each design found again. Two other documents were used for tuning and are not counted here.

| | Hidden links found | Suggestions | Suggestions that are right | Time |
|---|---|---|---|---|
| **ReqBreak, `qwen3:8b`** | 22 of 82 (27%) | 154 | **26 of 30 (87%)** | 358 s |
| ReqBreak, `qwen2.5:7b` | 6 of 82 (7%) | 97 | 19 of 30 (63%) | 274 s |
| Earlier design, `qwen3:8b` | **29 of 82 (35%)** | 369 | 11 of 30 (37%) | 1,151 s |
| Earlier design, `qwen2.5:7b` | 29 of 82 (35%) | 247 | 10 of 30 (33%) | 938 s |

**The earlier design finds a few more of the hidden links. ReqBreak's suggestions are right far more often, and it takes about a third of the time.** A person has to check every suggestion, so we kept ReqBreak's way.

- **An AI judged which suggestions are right, not a person.** Claude read 30 random suggestions from each, shuffled, without seeing which design made them. "Right" means there is a direct link and its kind is correct. The same AI wrote ReqBreak's code.
- Both designs miss most hidden links. Many references are loose, and without the reference the text alone does not show the link.
- 36 of the 82 links come from one document (`1999 - tcs.pdf`), where one long sentence repeats many short ones. On the other five documents, ReqBreak found 7 of 46 and the earlier design 5 and 8.
- That document prints each number after its sentence. ReqBreak first read those numbers wrongly, which made the answers for it wrong too. We fixed the reader and ran that document again for the affected runs.
- **Direction is weaker, and is not part of these scores.** Which of the two needs the other decides which way a change travels. Asked once, the model always picked the same position, so ReqBreak asks both ways round and compares. That gave the right direction for 13 of 14 planted links in our drone sample, but only 22 of 39 in the two tuning documents. Check it, and use Swap when it is wrong.
- On the drone sample, the model finds 12 of the 14 links we planted and suggests 6 others. We wrote that file, so it is an easy case.
- To repeat it: `scripts/link_test.py`.

## Requirement types

Our own small model, trained on the 625 labelled sentences of the PROMISE NFR data set. Each of its 15 projects was tested with a model that had never seen that project (`scripts/train_types.py`).

| | Right |
|---|---|
| Our model, every sentence | 438 of 625 (70%) |
| Our model, only when it is sure enough to show a type | 302 of 388 (78%) |
| Always answering the most common type | 255 of 625 (41%) |
| `qwen3:8b`, asked to pick one of the seven types | 368 of 625 (59%) |

- `qwen3:8b` had no examples and one short description per type, so a better prompt may help it. It answers "function" too often, but it is much better at "Rules and law" (10 of 13).
- Our model never got "Rules and law" right: there are only 13 examples. Average F1 over the seven types is 0.58.
- The data set is mostly about business software, so expect it to do worse on hardware documents.

## Known limits

- Only numbers directly followed by a known unit are read. Numbers written as words ("eight hours") and values like "10 users" are missed.
- The rule comes from nearby words, so unusual wording can give the wrong one. "Maximum wind gust during the preceding 10 min" becomes "at most 10 min".
- The checks prove that a number and unit are in the PDF. They do not prove that the name or rule is right. That is why a person reviews every item.
- Sentences in PDFs can pick up a nearby heading or page header.
- Months and years use average lengths when converted to other units.
