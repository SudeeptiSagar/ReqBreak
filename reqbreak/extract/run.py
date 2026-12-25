"""Restartable extraction run used by the overnight scripts."""
import argparse
import json
import time
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

import requests

from .candidates import LABELLED_SIZE, PILOT_SIZE, build_candidates, fingerprint, page_texts
from .checks import exact_quote, problem_with
from .model import OLLAMA_URL, ModelError, clean, suggest


def next_time(clock):
    hour, minute = map(int, clock.split(":"))
    now = datetime.now()
    stop = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return stop if stop > now else stop + timedelta(days=1)


def read_lines(path):
    """Read JSON lines, ignoring a half-written last line after a crash."""
    rows = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                rows.append(json.loads(line))
            except ValueError:
                pass
    return rows


def append_line(path, row):
    # Start on a fresh line if a crash left a partial one.
    broken = path.exists() and path.stat().st_size and path.read_bytes()[-1:] != b"\n"
    with path.open("a", encoding="utf-8", newline="\n") as f:
        f.write(("\n" if broken else "") + json.dumps(row, ensure_ascii=False) + "\n")
        f.flush()


def model_ready():
    try:
        return requests.get(f"{OLLAMA_URL}/api/tags", timeout=10).ok
    except requests.RequestException:
        return False


def process(candidate, page_text, model, prompt, num_ctx):
    kept, dropped = [], []
    for raw in suggest(candidate.sentence, candidate.before, candidate.after, model, prompt, num_ctx):
        try:
            problem = (problem_with(raw, page_text, candidate.sentence) if raw.get("keep", True)
                       else "not a statement about this system")
            item = None if problem else clean({**raw, "quote": exact_quote(raw["quote"], candidate.sentence)})
        except (KeyError, ValueError) as error:
            problem = f"bad item: {error}"
        if problem:
            dropped.append({"why": problem, "item": raw})
        elif item not in kept:
            kept.append(item)
    return kept, dropped


def summarise(out, info):
    results, errors = read_lines(out / "results.jsonl"), read_lines(out / "errors.jsonl")
    done = {r["id"] for r in results}
    seconds = [r["seconds"] for r in results]
    summary = {
        **info,
        "finished": len(results),
        "still_failing": len({e["id"] for e in errors} - done),
        "items_kept": sum(len(r["items"]) for r in results),
        "items_dropped": sum(len(r["dropped"]) for r in results),
        "drop_reasons": dict(Counter(d["why"] for r in results for d in r["dropped"])),
        "average_seconds": round(sum(seconds) / len(seconds), 3) if seconds else None,
        "updated": datetime.now().isoformat(timespec="seconds"),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main(default_model, default_out):
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdfs", default="data/pure")
    parser.add_argument("--out", default=default_out)
    parser.add_argument("--model", default=default_model)
    parser.add_argument("--prompt", default="judge")
    parser.add_argument("--num-ctx", type=int, default=4096)
    parser.add_argument("--stop", default="07:45", help="HH:MM, or 'never'")
    parser.add_argument("--start-at", type=int, default=1, help="first position")
    parser.add_argument("--limit", type=int, help="how many candidates")
    parser.add_argument("--pilot", action="store_true", help=f"only the last {PILOT_SIZE} candidates")
    parser.add_argument("--subset", choices=["tuning", "reported"], help="odd or even labelled positions")
    args = parser.parse_args()

    stop = None if args.stop == "never" else next_time(args.stop)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    candidates, problems = build_candidates(args.pdfs)
    info = {"model": args.model, "prompt": args.prompt, "num_ctx": args.num_ctx,
            "candidates": len(candidates), "fingerprint": fingerprint(candidates), "pdf_problems": problems}
    if args.pilot:
        todo = candidates[-PILOT_SIZE:]
    elif args.subset:
        todo = candidates[0 if args.subset == "tuning" else 1:LABELLED_SIZE:2]
    else:
        todo = candidates[args.start_at - 1:-PILOT_SIZE]
        todo = todo[:args.limit] if args.limit else todo
    config = {k: info[k] for k in ("model", "prompt", "num_ctx", "fingerprint")}
    config_file = out / "config.json"
    if config_file.exists() and json.loads(config_file.read_text()) != config:
        raise SystemExit(f"{out} holds a run with other settings. Use another --out.")
    config_file.write_text(json.dumps(config))

    done = {r["id"] for r in read_lines(out / "results.jsonl")}
    fails = Counter(e["id"] for e in read_lines(out / "errors.jsonl"))
    todo = [c for c in todo if c.id not in done and fails[c.id] < 2]
    print(f"{len(candidates)} candidates, fingerprint {info['fingerprint']}, "
          f"{len(done)} done, {len(todo)} to do, stop {stop or 'never'}", flush=True)

    pages, state = {}, "finished"
    for count, c in enumerate(todo, 1):
        if stop and datetime.now() >= stop:
            state = "stopped at time limit"
            break
        if c.doc not in pages:
            pages[c.doc] = page_texts(Path(args.pdfs) / c.doc)
        started = time.perf_counter()
        try:
            kept, dropped = process(c, pages[c.doc][c.page - 1], args.model, args.prompt, args.num_ctx)
        except (requests.RequestException, ModelError) as error:
            append_line(out / "errors.jsonl", {"id": c.id, "position": c.position, "error": str(error)[:300]})
            waited = 0
            while not model_ready() and waited < 900:
                time.sleep(15)
                waited += 15
            if not model_ready():
                state = "stopped: Ollama is not responding"
                break
            continue
        append_line(out / "results.jsonl", {**c.to_dict(), "items": kept, "dropped": dropped,
                                            "seconds": round(time.perf_counter() - started, 3)})
        if count % 25 == 0:
            # Counts only: positions 1-100 must stay unseen until labelled.
            s = summarise(out, {**info, "state": "running"})
            print(f"{count}/{len(todo)} avg {s['average_seconds']}s failing {s['still_failing']}", flush=True)
    summary = summarise(out, {**info, "state": state})
    print(json.dumps(summary), flush=True)
    return 0 if state != "stopped: Ollama is not responding" else 1
