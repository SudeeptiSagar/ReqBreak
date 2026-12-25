"""Compare two ways of finding linked requirements, on links that the documents' own authors wrote.

Real requirements often say "as defined in SRS-015". We hide those references and see which method still
finds the pair. The authors made the answers, so no AI decided what is right.

A: ReqBreak. Shortlist by meaning and rare words, then judge each requirement with its 8 likely partners, pair by pair.
B: our earlier hackathon design. Embeddings, clusters, one model pass inside each cluster, then a second pass
   across clusters. Rebuilt from its written description, with the same embedder.

    python scripts/link_test.py collect data/pure     (makes runs/links/pages.json)
    python scripts/link_test.py run A qwen3:8b        (or B, and any model; add tuning for the 2 tuning documents)
    python scripts/link_test.py score
"""
import json
import random
import re
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np  # noqa: E402

from reqbreak import links  # noqa: E402
from reqbreak.extract.document import embed, read_document  # noqa: E402
from reqbreak.extract.model import ModelError, _chat  # noqa: E402
from reqbreak.schema import Statement  # noqa: E402

OUT = ROOT / "runs/links"
MOST = 90  # requirements per document, so every method can finish
_NOT_A_NUMBER = re.compile(r"^(?:V |Windows|Use-Case|FR-P3P)")  # versions and names that only look like one


def _read(path):
    try:
        return path.name, read_document(path.read_bytes(), path.name)[0]
    except Exception:
        return path.name, []


def collect(folder):
    """Documents with at least 2 written references. The references are hidden in the text that is kept."""
    pick, kept = random.Random(7), []
    with ProcessPoolExecutor(6) as pool:
        for name, statements in pool.map(_read, sorted(Path(folder).rglob("*.pdf"))):
            found = [x for x in links.written(statements) if x.found_by == "reference" and not _NOT_A_NUMBER.match(x.quote)]
            if len(found) < 2:
                continue
            by = {s.id: s for s in statements}
            pick.shuffle(found)
            need = []
            for x in found:  # keep both ends of up to 30 links, then fill up with other requirements
                if len({*need, x.a, x.b}) <= 60:
                    need += [x.a, x.b]
            rest = [s.id for s in statements if s.id not in need]
            keep = {*need, *pick.sample(rest, min(len(rest), MOST - len(set(need))))}
            quotes = {}
            for x in found:
                quotes.setdefault(x.a, []).append(x.quote)
            rows = []
            for s in statements:
                if s.id in keep:
                    text = links.body(by[s.id])
                    for m in sorted(set(quotes.get(s.id, [])) | set(links._MENTION.findall(text)), key=len, reverse=True):
                        text = text.replace(m, "[...]")
                    rows.append({"id": s.id, "text": text})
            kept.append({"doc": name, "rows": rows, "links": sorted({(x.a, x.b) for x in found if x.a in keep and x.b in keep})})
            print(name, len(rows), "requirements,", len(kept[-1]["links"]), "links")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "pages.json").write_text(json.dumps(kept, indent=1), encoding="utf-8")


def ours(rows, model, say):
    statements = [Statement(id=r["id"], doc="x", page=1, text=r["text"]) for r in rows]
    found = links.written(statements)
    pairs = links.questions(statements, embed([s.text for s in statements]), found)
    found = [(x, 1) for x in found] + links.judge([(statements[n], statements[k]) for n, k in pairs], model)
    return [(x.a, x.b, x.kind, x.quote, sure) for x, sure in found], len(pairs)


# ---------- the earlier design ----------
_PAIR = {"type": "object", "properties": {"from": {"type": "string"}, "to": {"type": "string"},
                                          "type": {"type": "string", "enum": ["depends", "conflict", "duplicate"]},
                                          "reason": {"type": "string"}}, "required": ["from", "to", "type", "reason"]}
_ANSWER = {"type": "object", "properties": {"items": {"type": "array", "maxItems": 15, "items": _PAIR}}, "required": ["items"]}
_INSIDE = """You are a requirements engineer. These requirements were grouped because they are related.
Analyse them and list every dependency, conflict or duplicate between two of them. "from" depends on "to".
Use the ids exactly as given. If there are none, return {"items": []}."""
_ACROSS = """You are a requirements engineer. Below are groups of requirements from one document, with the links already found inside each group.
List every dependency, conflict or duplicate between requirements in DIFFERENT groups. "from" depends on "to".
Use the ids exactly as given. If there are none, return {"items": []}."""


def clusters(vectors, size=9):
    """k-means on unit vectors. Clusters that are too big for one prompt are split again."""
    points = np.asarray(vectors, dtype=np.float32)
    points /= np.linalg.norm(points, axis=1, keepdims=True)
    rng = np.random.default_rng(1)

    def split(ids):
        k = -(-len(ids) // size)
        if k <= 1:
            return [ids]
        mine = points[ids]
        centres = mine[rng.choice(len(ids), k, replace=False)]
        for _ in range(40):
            label = (mine @ centres.T).argmax(1)
            centres = np.stack([mine[label == j].mean(0) if (label == j).any() else mine[rng.integers(len(ids))] for j in range(k)])
            centres /= np.linalg.norm(centres, axis=1, keepdims=True)
        parts = [ids[label == j] for j in range(k) if (label == j).any()]
        return [p for part in parts for p in (split(part) if len(part) > size * 1.7 and len(parts) > 1 else [part])]
    return [list(map(int, c)) for c in split(np.arange(len(points)))]


def earlier(rows, model, say):
    vectors = embed([r["text"] for r in rows])
    groups, ids, asked, found = clusters(vectors), {r["id"] for r in rows}, 0, []

    def ask(system, text):
        nonlocal asked
        asked += 1
        try:
            return [(x["from"], x["to"], x["type"], x["reason"]) for x in _chat(model, system, text, _ANSWER, 8192, 240)
                    if x["from"] in ids and x["to"] in ids and x["from"] != x["to"]]
        except ModelError as error:
            say(str(error))
            return []

    def listed(group):
        return "\n".join(f"{rows[n]['id']}: {rows[n]['text'][:400]}" for n in group)
    inside = []
    for group in groups:
        inside.append(ask(_INSIDE, listed(group)) if len(group) > 1 else [])
        found += inside[-1]
    for at in range(0, len(groups), 3):  # as many whole groups at a time as fit, each with the next ones
        some = [n % len(groups) for n in range(at, at + 5)]
        found += ask(_ACROSS, "\n\n".join(f"GROUP {n + 1}\n{listed(groups[n])}\nFound: " +
                                          (", ".join(f"{a}->{b}" for a, b, *_ in inside[n]) or "nothing") for n in dict.fromkeys(some)))
    return found, asked


TUNING = {"2005 - clarus low.pdf", "2006 - eirene sys 15.pdf"}  # the only two looked at while writing the prompts


def run(way, model, part="test", only=None):
    """only: run one document again and keep the earlier answers for the others."""
    file = OUT / f"{part}-{way}-{model.replace(':', '_')}.json"
    pages = [p for p in json.loads((OUT / "pages.json").read_text(encoding="utf-8")) if (p["doc"] in TUNING) == (part == "tuning") and p["doc"] == (only or p["doc"])]
    out = [r for r in json.loads(file.read_text(encoding="utf-8")) if r["doc"] != only] if only else []
    for page in pages:
        began, problems = time.time(), []
        found, asked = (ours if way == "A" else earlier)(page["rows"], model, problems.append)
        out.append({"doc": page["doc"], "found": found, "asked": asked, "seconds": time.time() - began, "problems": problems})
        print(way, model, page["doc"], len(found), "found,", asked, "questions,", round(out[-1]["seconds"]), "s", problems[:2], flush=True)
        file.write_text(json.dumps(out, indent=1), encoding="utf-8")


def score():
    pages = {p["doc"]: p for p in json.loads((OUT / "pages.json").read_text(encoding="utf-8"))}
    print(f"{sum(len(p['rows']) for p in pages.values())} requirements in {len(pages)} documents")
    for file in sorted(OUT.glob("t*-[AB]-*.json")):
        hit = total = given = asked = seconds = 0
        for r in json.loads(file.read_text(encoding="utf-8")):
            want = {frozenset(x) for x in pages[r["doc"]]["links"]}
            got = {frozenset(x[:2]) for x in r["found"]}
            hit, total, given = hit + len(want & got), total + len(want), given + len(got)
            asked, seconds = asked + r["asked"], seconds + r["seconds"]
        print(f"{file.stem}: finds {hit} of {total} written links ({hit / total:.0%}), {given} suggestions, {asked} questions, {seconds:.0f} s")


def upper():
    """How many written links even reach the model, for different shortlists."""
    for count in (3, 5, 8, 12):
        for name, use in (("words only", 0), ("words and meaning", 1)):
            hit = total = 0
            for p in json.loads((OUT / "pages.json").read_text(encoding="utf-8")):
                texts, ids = [r["text"] for r in p["rows"]], [r["id"] for r in p["rows"]]
                near = links.partners(texts, embed(texts) if use else None, count)
                pairs = {frozenset((ids[n], ids[k])) for n, ks in enumerate(near) for k in ks}
                want = {frozenset(x) for x in p["links"]}
                hit, total = hit + len(want & pairs), total + len(want)
            print(f"{count} partners, {name}: {hit} of {total}")


if __name__ == "__main__":
    {"collect": collect, "run": run, "score": score, "upper": upper}[sys.argv[1]](*sys.argv[2:])
