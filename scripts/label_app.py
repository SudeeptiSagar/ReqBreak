"""Label candidates 1-100 without seeing any model output.

    streamlit run scripts/label_app.py

Person 1 labels 1-50, Person 2 labels 51-100, then each checks 25 of the other's.
Files in labels/ hold no PDF text, so they are safe to commit.
"""
import json
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from reqbreak.extract.candidates import build_candidates, fingerprint  # noqa: E402
from reqbreak.extract.score import parse_label  # noqa: E402

PLAN = {
    "Person 1: label 1-50": ("person1", range(1, 51), None),
    "Person 2: label 51-100": ("person2", range(51, 101), None),
    "Person 1: check 51-75": ("check1", range(51, 76), "person2"),
    "Person 2: check 1-25": ("check2", range(1, 26), "person1"),
}


@st.cache_data
def load():
    rows, _ = build_candidates(ROOT / "data/pure")
    return [c.to_dict() for c in rows[:100]], fingerprint(rows)


def read(name):
    path = ROOT / "labels" / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


st.title("Label candidates")
rows, mark = load()
st.caption(f"Candidate list {mark}. Both laptops must show the same code.")
task = st.selectbox("Task", list(PLAN))
name, positions, other = PLAN[task]
mine, theirs = read(name), read(other) if other else {}
left = [p for p in positions if str(p) not in mine]
st.progress(1 - len(left) / len(positions), f"{len(positions) - len(left)} of {len(positions)} done")
position = st.number_input("Position", positions[0], positions[-1], left[0] if left else positions[0])
row = rows[position - 1]
st.write(f"**{row['doc']}, page {row['page']}**")
st.text(row["before"])
st.info(row["sentence"])
st.text(row["after"])
st.caption("One item per line, such as `<= 5 ms` or `== 1.5 A`. Leave empty if nothing fits. "
           "Copy the number and unit as written. For a range, write two lines: `>= 5 s` and `<= 8 s`.")
start = mine.get(str(position), theirs.get(str(position), []))
text = st.text_area("Items", "\n".join(start), key=f"{name}-{position}")
if st.button("Save and next", type="primary"):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    try:
        for line in lines:
            parse_label(line)
    except ValueError as error:
        st.error(str(error))
    else:
        mine[str(position)] = lines
        (ROOT / "labels").mkdir(exist_ok=True)
        (ROOT / "labels" / f"{name}.json").write_text(json.dumps(mine, indent=1, ensure_ascii=False),
                                                      encoding="utf-8")
        st.rerun()
