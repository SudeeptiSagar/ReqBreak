# Clean install and no-GPU test

Tested on 25 Dec 2026 on the second laptop: Intel i7-10610U, 16 GB RAM, no NVIDIA GPU, Windows 11, Python 3.14. Each branch was cloned fresh from GitHub and installed with only the README steps. **The laptop was on battery for these tests**, except the overnight run, which was on the charger.

## Clean install

| | `main` (3beb6c7) | `dashboard` (b31163d) |
|---|---|---|
| Install, with both installing at once | Passed, 209 s | Passed, 91 s |
| All tests | 203 passed | 227 passed |
| 10,000 budgets against known answers | 0 mismatches | 0 mismatches |

## Using the dashboard from the fresh install

| Check | Result |
|---|---|
| `demo.pdf`, values shown | 0.13 s, 8 of 8 right (we wrote this file) |
| `drone.pdf`, values shown | 0.42 s, 551 requirements |
| `1999 - tcs.pdf` read (PURE, 1,167 statements) | 1.0 s |
| Change the sensor from 5 ms to 7 ms | 21 ms, over by 1 ms, on the budget, the map and the report |
| Refresh the page | Project and trial value kept |
| Open a saved project; refuse a damaged one, a damaged PDF and a non-PDF | Passed, with clear messages |
| Web addresses outside this computer used by the pages | None found |

## Working offline

We ran `app.py` with every connection and name lookup outside this computer refused and logged. The sample project, a budget, the map, the requirements table, the font and comparing two versions all worked. The app tried to reach only `127.0.0.1`, and the browser asked only this computer for files. The laptop's own Wi-Fi stayed on, and Ollama was not covered by the block.

## Speed of the model

Naming with `qwen3:4b` runs in the background. It took about 10 s for each of 8 short sentences, and 13 to 16 s for each of 3 longer ones. `1999 - tcs.pdf` has 102 sentences with a value, so its names would take roughly 25 minutes. The values can be reviewed straight away.

## The current version on this laptop

After the merge we ran the current version with `qwen3:4b` on positions 51-100. All 50 sentences finished with no failures.

| Test | Precision | Recall |
|---|---|---|
| Positions 51-100 | 83% (45 of 54) | 94% (45 of 48) |

- Scored against `labels/claude.json`, which an AI made and nobody has checked.
- This is not a new accuracy test. These sentences had been read before the code was written, and the odd ones were used to improve it. It shows that the current version also works on a laptop with no GPU.
- The model was needed for 47 of the 50 sentences. Those took 16 s on average, 13 s in the middle and 47 s at most. The laptop was also running installs and tests, and was on battery for at least part of the run.

## The overnight run: `qwen3:4b` doing everything

This used the first version (prompt v1), where the model read the number, the unit and the rule by itself. 854 of 856 sentences finished, at 20.2 s each on average. Two answers were cut off.

| Test | Precision | Recall |
|---|---|---|
| Fresh 50 | 36% (16 of 45) | 29% (16 of 56) |
| Reported 50 (49 finished) | 23% (10 of 43) | 18% (10 of 56) |
| Tuning 50 | 45% (14 of 31) | 23% (14 of 60) |

In the fresh 50, 20 of the 29 wrong suggestions had the right number and the wrong rule, such as "at least 10 min" for "10 minute average". With the current version, where code reads the number and the rule, the same model scores 85% and 93% on the fresh 50 (see [results.md](results.md)).

The labels were made by an AI and nobody has checked them, so all of these scores are first estimates.

## Problems found, all fixed

1. The README said `qwen3:4b` takes about 5 seconds per sentence without a GPU. That was measured on the gaming laptop with its GPU turned off. It now gives the range from both laptops: 5 to 16 seconds.
2. The map did not draw the limit as a box, which the PRD asks for. It does now, and the box turns red when the limit breaks.
3. If the `PORT` environment variable was set, `app.py` opened to the whole network. Now only `--host 0.0.0.0` does that.

After fixes 2 and 3 were merged, a fresh clone of `main` (a6e17f1) installed in 71 s, passed all 233 tests and got all 10,000 budgets right.
