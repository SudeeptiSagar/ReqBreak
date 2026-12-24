# Measured results

Measured on 25 Dec 2026 on a laptop with an RTX 5060 (8 GB). These are ready to copy into the README. **Extraction accuracy is not here yet: it needs the labels.**

| Measure | Result |
|---|---|
| Engine against known answers | 10,000 of 10,000 budgets (`scripts/overnight_cpu.py --engine-only`) |
| Our own `demo.pdf`, whole PDF to suggestions | 8 of 8 requirements correct. We wrote this file, so it is an easy case |
| Install and all tests from a fresh clone | Passed, about 1 minute to install |
| `qwen3:8b` on PURE | 856 candidates from 50 documents, 0 failures, 1.3 s each on average |
| Suggestions kept / dropped by the code checks | 667 / 214 |
| Precision and recall on the reported 50 | **To do after labelling** |
| `qwen3:8b` against `qwen3:4b` | **To do after the CPU run and labelling** |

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

## Which prompt

Counts on candidates 101-400, not accuracy scores.

| Prompt | Items found | Note |
|---|---|---|
| v1 (used) | 252 | Loses the minus sign on some temperature ranges; the checks then drop those items |
| v2 | 161 | Skipped many real requirements |
| v3 | 212 | Fewer items, and turned "minimum period of 13 months" into a maximum |

## Known limits

- Only sentences with a number directly followed by a known unit are read. Tables, numbers written as words ("eight hours") and values like "10 users" are missed.
- The checks prove that a number and unit are in the PDF. They do not prove that the name or the rule (at least, at most) is right. That is why a person reviews every item.
- Sentences in PDFs can pick up a nearby heading or page header.
- Months and years use average lengths when converted to other units.
