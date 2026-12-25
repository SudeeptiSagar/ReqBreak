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

## Known limits

- Only numbers directly followed by a known unit are read. Numbers written as words ("eight hours") and values like "10 users" are missed.
- The rule comes from nearby words, so unusual wording can give the wrong one. "Maximum wind gust during the preceding 10 min" becomes "at most 10 min".
- The checks prove that a number and unit are in the PDF. They do not prove that the name or rule is right. That is why a person reviews every item.
- Sentences in PDFs can pick up a nearby heading or page header.
- Months and years use average lengths when converted to other units.
