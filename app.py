"""ReqBreak: change one requirement and see what breaks.

    streamlit run app.py

This file is only the screen. The maths is in reqbreak/engine, and edits are in reqbreak/edit.py.
"""
import requests
import streamlit as st

from reqbreak import edit
from reqbreak.csv_import import import_budgets
from reqbreak.engine import edit_budget, evaluate
from reqbreak.extract.model import OLLAMA_URL
from reqbreak.extract.pdf import ExtractionError, suggest_from_pdf
from reqbreak.graph import to_dot
from reqbreak.report import project_report, result_row
from reqbreak.sample import load_sample
from reqbreak.schema import Budget, Project

OPS = {"<=": "at most (<=)", "<": "less than (<)", ">=": "at least (>=)", ">": "more than (>)", "==": "is exactly (=)"}
MODELS = {"qwen3:8b": "qwen3:8b (8 GB GPU)", "qwen3:4b": "qwen3:4b (no GPU, slow)"}
PER_PAGE = 10

st.set_page_config(page_title="ReqBreak", page_icon=":material/account_tree:", layout="wide")
state = st.session_state
if "project" not in state:
    state.project, state.saved, state.round, state.notes, state.log = Project(), Project().model_dump_json(), 0, [], []
if not isinstance(state.project, Project):  # the code was edited while the app was open
    state.project = Project.model_validate_json(state.project.model_dump_json())
project = state.project


# ---------- helpers ----------

def plain(text):
    """Show text from a PDF or a person as it is, not as Markdown."""
    return "".join("\\" + c if c in "\\`*_{}[]()#+-.!|~$:<>" else c for c in " ".join(str(text).split()))


def finish(message=None):
    """Redraw the page and show the message as a pop-up."""
    if message:
        state.notes.append(message)
    st.rerun()


def replace_project(new, message):
    state.project, state.saved, state.log = new, new.model_dump_json(), []
    state.round += 1  # new widget keys, so no old text stays in the boxes
    state.pop("shown", None)
    finish(message)


def mark_saved():
    state.saved = state.project.model_dump_json()


def rule(item):
    return f"{OPS[item.op].partition(' (')[0]} {item.value} {item.unit}"


def source(item):
    if item.source == "pdf":
        return f"{item.doc}, page {item.page}"
    return "Added by hand" if item.source == "manual" else "CSV import"


def label(item):
    return f"{item.id}: {item.name} ({rule(item)})"


def show_result(result):
    row = result_row(result)
    text = {"ok": "OK", "break": "BREAKS", "incomplete": "Incomplete", "error": "Cannot calculate"}[row.status]
    box = {"ok": st.success, "break": st.error, "incomplete": st.info, "error": st.warning}[row.status]
    box(f"**{text}:** {plain(row.message)}")
    if result.calculation:
        st.code(result.calculation, language=None, wrap_lines=True)


@st.cache_data(ttl=15, show_spinner=False)
def installed_models():
    try:
        found = requests.get(f"{OLLAMA_URL}/api/tags", timeout=2).json()["models"]
        return [m["name"] for m in found]
    except (requests.RequestException, ValueError, KeyError):
        return None


items = {i.id: i for i in project.items}
changes = evaluate(project)

# ---------- sidebar ----------

with st.sidebar:
    st.title("ReqBreak")
    st.caption("Change one requirement and see what breaks. Your files stay on this laptop.")
    current = project.model_dump_json()
    unsaved = current != state.saved

    st.download_button("Save project", project.model_dump_json(indent=2), "project.reqbreak.json",
                       "application/json", icon=":material/save:", width="stretch", on_click=mark_saved,
                       type="primary" if unsaved else "secondary", disabled=not project.items)
    st.download_button("Download report", project_report(project), "reqbreak-report.md", "text/markdown",
                       icon=":material/description:", width="stretch", disabled=not project.budgets)
    if unsaved:
        st.caption(":material/warning: You have unsaved changes. Refreshing the page loses them.")

    st.divider()
    st.subheader("Open")
    sure = not unsaved or st.checkbox("Replace my unsaved work")
    if st.button("Load sample", icon=":material/science:", width="stretch", disabled=not sure):
        try:
            replace_project(load_sample(), "Sample loaded. Go to **What-if** and change the sensor latency to 7 ms.")
        except (OSError, ValueError) as error:
            st.error(f"Could not load the sample: {error}")
    saved_file = st.file_uploader("Saved project", type="json", key=f"open-{state.round}")
    if saved_file and st.button("Open this project", width="stretch", disabled=not sure):
        try:
            replace_project(edit.open_project(saved_file.getvalue()), "Project opened.")
        except ValueError as error:
            st.error(str(error))

# Pop-ups, because a message above the tabs would move the page and lose clicks when it goes away.
for message in state.notes:
    st.toast(message, duration="long")
state.notes = []

requirements_tab, budgets_tab, what_if_tab = st.tabs(["1. Requirements", "2. Budgets", "3. What-if"])

# ---------- 1. requirements ----------


def read_pdf(upload, model):
    # Streamlit stops the current run on any click, and everything read so far would be lost.
    wait = "Do not click anything until it finishes."
    bar = st.progress(0.0, f"Reading the PDF. {wait}")
    try:
        found, state.log = suggest_from_pdf(
            upload.getvalue(), upload.name, model=model,
            progress=lambda done, total: bar.progress(done / total, f"Read {done} of {total} sentences. {wait}"))
    except ExtractionError as error:
        bar.empty()
        st.error(str(error))
        return
    fresh = edit.new_only(project, found)
    project.items = [*project.items, *fresh]
    if fresh:
        state.shown = "suggested"
        finish(f"{len(fresh)} suggestions from {plain(upload.name)}. Check each one below.")
    finish("No new requirements found in this PDF. You can add them by hand.")


def item_card(item):
    # The key changes with the saved item, so the boxes always start from what is saved.
    key = f"{state.round}-{item.id}-{item.name}-{item.op}-{item.value}-{item.unit}-{item.status}"
    with st.form(key, border=True):
        st.caption(f"{item.id} · {plain(source(item))} · {item.status}")
        if item.quote:
            st.markdown(f"“{plain(item.quote)}”")
        a, b, c, d = st.columns([4, 2.4, 1.6, 1.6])
        name = a.text_input("Name", item.name, key=f"{key}-name")
        op = b.selectbox("Rule", list(OPS), list(OPS).index(item.op), format_func=OPS.get, key=f"{key}-op")
        value = c.text_input("Value", item.value, key=f"{key}-value")
        unit = d.text_input("Unit", item.unit, key=f"{key}-unit")
        if (item.value, item.unit) != (item.original_value, item.original_unit):
            st.caption(f"First written as: {plain(item.original_value)} {plain(item.original_unit)}")
        yes, no, _ = st.columns([1, 1, 3])
        accept = yes.form_submit_button("Save" if item.status == "accepted" else "Accept", type="primary",
                                        width="stretch")
        reject = item.status != "rejected" and no.form_submit_button("Reject", width="stretch")
    if accept or reject:
        try:
            new = item.model_copy(update={"status": "rejected"}) if reject else edit.changed_item(
                item, name, op, value, unit, "accepted")
        except ValueError as error:
            st.error(str(error))
            return
        project.items = [new if i.id == item.id else i for i in project.items]
        finish()


with requirements_tab:
    pdf_side, hand_side = st.columns(2)
    with pdf_side.expander("Read a PDF", icon=":material/picture_as_pdf:", expanded=not project.items):
        upload = st.file_uploader("Requirements PDF with selectable text", type="pdf", key=f"pdf-{state.round}")
        have = installed_models()
        ready = [m for m in MODELS if m in (have or [])]
        model = st.selectbox("Model", list(MODELS), list(MODELS).index(ready[0]) if ready else 0,
                             format_func=MODELS.get, key="model")
        if have is None:
            st.warning("Ollama is not running. Start it to read PDFs. Adding by hand still works.")
        elif model not in have:
            st.warning(f"{model} is not installed. Run: `ollama pull {model}`")
        if st.button("Find requirements", type="primary", disabled=not upload or model not in (have or [])):
            read_pdf(upload, model)
    with hand_side.expander("Add by hand", icon=":material/edit:", expanded=not project.items):
        # A new key after each success empties the boxes. After an error the text stays.
        key = f"add-{state.round}-{edit.next_number(project.items)}"
        with st.form(key, border=False):
            name = st.text_input("Name", placeholder="sensor latency", key=f"{key}-name")
            a, b, c = st.columns([5, 2, 2])
            op = a.selectbox("Rule", list(OPS), format_func=OPS.get, key=f"{key}-op")
            value = b.text_input("Value", placeholder="5", key=f"{key}-value")
            unit = c.text_input("Unit", placeholder="ms", key=f"{key}-unit")
            add = st.form_submit_button("Add requirement", type="primary")
        if add:
            try:
                project.items = [*project.items, edit.manual_item(project, name, op, value, unit)]
            except ValueError as error:
                st.error(str(error))
            else:
                finish(f"Added {plain(project.items[-1].name)}.")

    if state.log:
        with st.expander(f"{len(state.log)} suggestions or sentences were left out of the last PDF"):
            st.dataframe([{"Page": r["page"], "Why": r["why"], "Sentence": r["sentence"]} for r in state.log],
                         hide_index=True)

    if project.items:
        count = {s: sum(i.status == s for i in project.items) for s in ("suggested", "accepted", "rejected")}
        names = {"suggested": "To review", "accepted": "Accepted", "rejected": "Rejected"}
        if state.get("shown") is None:
            state.shown = "suggested" if count["suggested"] else "accepted"
        shown = st.segmented_control("Show", list(names), key="shown",
                                     format_func=lambda s: f"{names[s]} ({count[s]})") or "suggested"
        rows = [i for i in project.items if i.status == shown]
        if not rows:
            st.info({"suggested": "Nothing left to review.", "accepted": "Nothing accepted yet.",
                     "rejected": "Nothing rejected."}[shown])
        pages = max(1, -(-len(rows) // PER_PAGE))
        page = 1
        if pages > 1:
            if state.get(f"page-{shown}", 1) > pages:
                state[f"page-{shown}"] = pages
            page = st.number_input(f"Page (of {pages})", 1, pages, key=f"page-{shown}", width=160)
        for item in rows[(page - 1) * PER_PAGE:page * PER_PAGE]:
            item_card(item)

# ---------- 2. budgets ----------


def put_budget(new):
    project.budgets = [new if b.id == new.id else b for b in project.budgets]


def budget_card(budget, result):
    accepted = [i.id for i in project.items if i.status == "accepted"]
    limits = [i for i in accepted if items[i].kind == "limit"]
    with st.container(border=True):
        st.markdown(f"**{plain(budget.name)}**")
        terms = " + ".join(items[t].name if t in items else t for t in budget.terms)
        limit = items.get(budget.limit)
        st.write(f"{plain(terms)} must be **{plain(rule(limit)) if limit else '?'}** "
                 f"({plain(limit.name if limit else budget.limit)})")
        if budget.confirmed:
            show_result(result)
        else:
            st.info("Check the sum above, then confirm it. Nothing is calculated until you do.")
        first, second, _ = st.columns([1, 1, 3])
        if not budget.confirmed and first.button("Confirm", key=f"confirm-{state.round}-{budget.id}",
                                                 type="primary", width="stretch"):
            put_budget(budget.model_copy(update={"confirmed": True}))
            finish()
        if (first if budget.confirmed else second).button("Delete", key=f"delete-{state.round}-{budget.id}", width="stretch"):
            project.budgets = [b for b in project.budgets if b.id != budget.id]
            finish(f"Deleted {plain(budget.name)}.")
        with st.expander("Change the parts or limit"):
            # Keep parts that are no longer accepted in the list, so they are not dropped silently.
            key = f"{state.round}-{budget.id}-{budget.terms}-{budget.limit}"
            part_options = list(dict.fromkeys([*accepted, *budget.terms]))
            limit_options = list(dict.fromkeys([*limits, budget.limit]))

            def named(i):
                if i not in items:
                    return f"{i} (missing)"
                return label(items[i]) + ("" if items[i].status == "accepted" else f" [{items[i].status}]")

            new_terms = st.multiselect("Parts to add up", part_options, budget.terms, format_func=named,
                                       key=f"terms-{key}")
            new_limit = st.selectbox("Limit", limit_options, limit_options.index(budget.limit), format_func=named,
                                     key=f"limit-{key}")
            if st.button("Save changes", key=f"save-{key}"):
                if not new_terms or new_limit in new_terms:
                    st.error("Pick at least one part, and do not use the limit as a part.")
                else:
                    put_budget(edit_budget(budget, terms=new_terms, limit=new_limit))
                    finish()


with budgets_tab:
    st.caption("A budget adds up some parts and compares the total with a limit. Use one part to check a single limit.")
    accepted = [i.id for i in project.items if i.status == "accepted"]
    limits = [i for i in accepted if items[i].kind == "limit"]
    with st.expander("New budget", icon=":material/add:", expanded=not project.budgets):
        if len(accepted) < 2 or not limits:
            st.info("Accept at least two requirements first, one of them a limit.")
        else:
            key = f"new-{state.round}-{edit.next_number(project.budgets)}"
            with st.form(key, border=False):
                name = st.text_input("Name", placeholder="end-to-end response", key=f"{key}-name")
                terms = st.multiselect("Parts to add up", accepted, format_func=lambda i: label(items[i]),
                                       key=f"{key}-terms")
                limit = st.selectbox("Limit", limits, None, format_func=lambda i: label(items[i]),
                                     placeholder="Choose the limit", key=f"{key}-limit")
                make = st.form_submit_button("Add budget", type="primary")
            if make:
                if not name.strip() or not terms or not limit:
                    st.error("Enter a name, at least one part and a limit.")
                elif limit in terms:
                    st.error("The limit cannot also be one of the parts.")
                else:
                    project.budgets = [*project.budgets, Budget(
                        id=f"BUD-{edit.next_number(project.budgets):03d}", name=" ".join(name.split()),
                        terms=terms, limit=limit)]
                    finish("Budget added. Check it below, then confirm it.")
    with st.expander("Import budgets from CSV", icon=":material/table:"):
        st.caption("Columns: budget, role, name, op, value, unit. Role is `term` or `limit`.")
        csv_file = st.file_uploader("CSV file", type="csv", key=f"csv-{state.round}-{len(project.budgets)}")
        if csv_file and st.button("Import", type="primary"):
            try:
                new_items, new_budgets = import_budgets(csv_file.getvalue(), edit.next_number(project.items),
                                                        edit.next_number(project.budgets))
            except ValueError as error:
                st.error(str(error))
            else:
                project.items = [*project.items, *new_items]
                project.budgets = [*project.budgets, *new_budgets]
                finish(f"Imported {len(new_items)} requirements and {len(new_budgets)} budgets. "
                       "Accept the requirements, then confirm each budget.")
    for budget, change in zip(project.budgets, changes):
        budget_card(budget, change.before)

# ---------- 3. what-if ----------


def sources(budget):
    for item_id in [*budget.terms, budget.limit]:
        item = items.get(item_id)
        if item:
            quote = f": “{plain(item.quote)}”" if item.quote else ""
            st.markdown(f"- **{plain(item.name)}** ({item.id}), {plain(source(item))}{quote}")


with what_if_tab:
    used = [i for i in dict.fromkeys(i for b in project.budgets if b.confirmed for i in [*b.terms, b.limit])
            if i in items and items[i].status == "accepted"]
    if not used:
        st.info("Confirm a budget first, or load the sample from the sidebar.")
    else:
        st.caption("Try a different number. Your saved values never change here.")
        picked = st.selectbox("Requirement", used, format_func=lambda i: label(items[i]), key=f"pick-{state.round}")
        with st.form(f"try-{state.round}-{picked}", border=False):
            a, b, c = st.columns([2, 2, 1.5], vertical_alignment="bottom")
            value = a.text_input("New value", placeholder=items[picked].value, key=f"value-{state.round}-{picked}")
            unit = b.text_input("Unit", items[picked].unit, key=f"unit-{state.round}-{picked}")
            check = c.form_submit_button("See what breaks", type="primary", width="stretch")
        if check:
            try:
                new = edit.what_if(items[picked], value, unit)
            except ValueError as error:
                st.error(str(error))
            else:
                project.what_if = [*(w for w in project.what_if if w.req_id != picked), new]
                finish()

        for change in project.what_if:
            item = items[change.req_id]
            text, undo = st.columns([5, 1], vertical_alignment="center")
            text.markdown(f"**{plain(item.name)}**: {plain(item.value)} {plain(item.unit)} → "
                          f"**{plain(change.new_value)} {plain(change.unit)}**")
            if undo.button("Undo", key=f"undo-{state.round}-{change.req_id}", width="stretch"):
                project.what_if = [w for w in project.what_if if w.req_id != change.req_id]
                finish()

        confirmed = [(b, c) for b, c in zip(project.budgets, changes) if b.confirmed]
        broken = [b.name for b, c in confirmed if c.newly_broken]
        if project.what_if:
            if broken:
                st.error(f"This change breaks {len(broken)} of {len(confirmed)} budgets: "
                         f"**{plain(', '.join(broken))}**", icon=":material/error:")
            else:
                st.success("This change does not break any budget that was OK.", icon=":material/check_circle:")

        st.subheader("What depends on what", anchor=False)
        st.graphviz_chart(to_dot(project), width="stretch")
        st.caption("Red: broken. Blue: changed by you.")

        # Budgets touched by the change come first.
        for budget, change in sorted(confirmed, key=lambda pair: not pair[1].after.changed):
            with st.container(border=True):
                st.markdown(f"**{plain(budget.name)}**")
                if change.after.changed:
                    left, right = st.columns(2)
                    with left:
                        st.caption("Before")
                        show_result(change.before)
                    with right:
                        st.caption("After")
                        show_result(change.after)
                else:
                    show_result(change.after)
                with st.expander("Sources"):
                    sources(budget)
