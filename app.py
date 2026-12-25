"""ReqBreak: change one requirement and see what breaks.

    streamlit run app.py
"""
from pathlib import Path

import requests
import streamlit as st

from reqbreak import project as ops
from reqbreak.csv_import import import_budgets
from reqbreak.engine import edit_budget, evaluate
from reqbreak.extract.model import OLLAMA_URL
from reqbreak.extract.pdf import ExtractionError, suggest_from_pdf
from reqbreak.graph import dependency_graph
from reqbreak.report import project_report, result_row
from reqbreak.sample import load_sample
from reqbreak.schema import Budget, Project

OPS = ["<=", "<", ">=", ">", "=="]
RULES = {"<=": "at most (<=)", "<": "less than (<)", ">=": "at least (>=)", ">": "more than (>)", "==": "is (==)"}
MODELS = ["qwen3:8b", "qwen3:4b"]
PAGE_SIZE = 10

st.set_page_config(page_title="ReqBreak", page_icon=str(Path(__file__).parent / "docs/icon.png"), layout="wide")


def use_project(project, message=""):
    """Swap in another project and forget half-typed form values."""
    st.session_state.project = project
    st.session_state.saved = ops.save_text(project)
    st.session_state.version = st.session_state.get("version", 0) + 1
    st.session_state.log = []
    if message:
        st.session_state.note = message


def done(message):
    st.session_state.note = message
    st.rerun()


def mark_saved():
    st.session_state.saved = ops.save_text(st.session_state.project)


@st.cache_data(ttl=15, show_spinner=False)
def installed_models():
    """Names of the downloaded models, or None if Ollama is not running."""
    try:
        return [m["name"] for m in requests.get(f"{OLLAMA_URL}/api/tags", timeout=2).json()["models"]]
    except (requests.RequestException, ValueError, KeyError):
        return None


if "project" not in st.session_state:
    use_project(Project())
elif not isinstance(st.session_state.project, Project):  # the code was edited while the app was open
    st.session_state.project = ops.open_text(st.session_state.project.model_dump_json())
project: Project = st.session_state.project
version = st.session_state.version
if note := st.session_state.pop("note", None):
    st.toast(note)
items = {i.id: i for i in project.items}
accepted = [i for i in project.items if i.status == "accepted"]
waiting = [i for i in project.items if i.status == "suggested"]


def label(item_id):
    item = items.get(item_id)
    return f"{item.name}: {item.op} {item.value} {item.unit} ({item.id})" if item else f"{item_id} (missing)"


def origin(item):
    if item.source == "pdf":
        return f"{item.doc}, page {item.page}"
    return "Added by hand" if item.source == "manual" else "From CSV"


def formula(budget):
    names = [items[t].name if t in items else t for t in budget.terms]
    limit = items.get(budget.limit)
    return " + ".join(names) + (f" {limit.op} {limit.name}" if limit else f" ? {budget.limit}")


def show_result(result):
    row = result_row(result)
    text = {"ok": st.success, "break": st.error, "incomplete": st.info, "error": st.warning}[row.status]
    title = {"ok": "OK", "break": "BREAKS", "incomplete": "Not checked", "error": "Cannot calculate"}[row.status]
    text(f"**{title}:** {row.message}")
    if row.total:
        a, b, c = st.columns(3)
        a.metric("Total", row.total)
        b.metric("Limit", row.limit)
        c.metric("Margin", row.margin)
        st.caption(f"Calculation: `{result.calculation}`")


# ---------- sidebar ----------
with st.sidebar:
    st.title("ReqBreak")
    st.write("Change one requirement and see what breaks.")
    unsaved = ops.save_text(project) != st.session_state.saved
    if unsaved:
        st.warning("You have unsaved changes. Refreshing the page loses them.")
    replace = not unsaved or st.checkbox("Replace my unsaved work")
    if st.button("Load sample", type="primary" if not project.items else "secondary", width="stretch",
                 disabled=not replace):
        try:
            use_project(load_sample(), "Sample loaded")
            st.rerun()
        except (OSError, ValueError) as error:
            st.error(ops.explain(error))
    st.download_button("Save project", ops.save_text(project), "project.reqbreak.json", "application/json",
                       disabled=not project.items, width="stretch", on_click=mark_saved,
                       type="primary" if unsaved else "secondary")
    with st.expander("Open a saved project"):
        saved = st.file_uploader("Project file", type="json", key=f"open-{version}")
        if st.button("Open", disabled=saved is None or not replace):
            try:
                use_project(ops.open_text(saved.getvalue()), "Project opened")
                st.rerun()
            except ValueError as error:
                st.error(str(error))
    if project.items:
        with st.expander("Start again"):
            st.write("This clears everything you have not saved.")
            if st.button("Clear project"):
                use_project(Project(), "Project cleared")
                st.rerun()
    st.divider()
    st.caption("The model only suggests. You confirm. Plain code does the maths. "
               "Files stay on this computer.")

add_tab, review_tab, budget_tab, what_if_tab, report_tab = st.tabs([
    "1. Add", "2. Review", "3. Budgets", "4. What-if", "5. Report"])  # fixed names: a changed name resets the tab

# ---------- add ----------
with add_tab:
    st.header("Add requirements")
    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("From a PDF")
        upload = st.file_uploader("PDF with selectable text", type="pdf", key=f"pdf-{version}")
        have = installed_models()
        ready = [m for m in MODELS if m in (have or [])]
        model = st.selectbox("Local model", MODELS, MODELS.index(ready[0]) if ready else 0,
                             help="qwen3:4b is for laptops without a GPU.")
        if have is None:
            st.warning("Ollama is not running. Start it to read PDFs. Adding by hand still works.")
        elif model not in have:
            st.warning(f"{model} is not downloaded. Run: `ollama pull {model}`")
        if st.button("Find requirements", type="primary", disabled=upload is None or model not in (have or [])):
            # Streamlit stops the current run on any click, and everything read so far would be lost.
            wait = "Do not click anything until it finishes."
            bar = st.progress(0.0, f"Reading the PDF. {wait}")
            try:
                found, log = suggest_from_pdf(
                    upload.getvalue(), upload.name, model=model,
                    progress=lambda n, total: bar.progress(n / total, f"Sentence {n} of {total}. {wait}"))
            except ExtractionError as error:
                bar.empty()
                st.error(str(error))
            else:
                added = ops.add_new_items(project, found)
                st.session_state.log = log
                done(f"{added} suggestions added. Check them under Review." if added
                     else "No new requirements found in this PDF.")
        if st.session_state.log:
            with st.expander(f"Suggestions the checks threw away ({len(st.session_state.log)})"):
                st.dataframe([{"Page": x["page"], "Why": x["why"], "Sentence": x["sentence"]}
                              for x in st.session_state.log], hide_index=True)
    with right:
        st.subheader("By hand")
        with st.form(f"manual-{version}", clear_on_submit=False):
            name = st.text_input("Name", placeholder="sensor latency")
            op = st.selectbox("Rule", OPS, format_func=RULES.get)
            a, b = st.columns(2)
            value = a.text_input("Number", placeholder="5")
            unit = b.text_input("Unit", placeholder="ms")
            if st.form_submit_button("Add item"):
                try:
                    item = ops.manual_item(project, name, op, value, unit)
                except ValueError as error:
                    st.error(ops.explain(error))
                else:
                    project.items = [*project.items, item]
                    done(f"Added {item.name}")
        with st.expander("Import budgets from CSV"):
            st.caption("Columns: budget, role (term or limit), name, op, value, unit")
            sheet = st.file_uploader("CSV file", type="csv", key=f"csv-{version}")
            if st.button("Import", disabled=sheet is None):
                try:
                    new_items, new_budgets = import_budgets(
                        sheet.getvalue(), ops.next_number(project.items), ops.next_number(project.budgets))
                except ValueError as error:
                    st.error(ops.explain(error))
                else:
                    project.items = [*project.items, *new_items]
                    project.budgets = [*project.budgets, *new_budgets]
                    done(f"{len(new_items)} items imported. Accept them, then confirm the budgets.")

# ---------- review ----------
with review_tab:
    st.header("Review")
    st.write("Check each suggestion against its quote. Only accepted items are used in the maths.")
    if waiting:
        st.markdown(f"**{len(waiting)} left to review**")
    choice = st.segmented_control("Show", ["Suggested", "Accepted", "Rejected", "All"], default="Suggested",
                                  key=f"show-{version}") or "All"
    shown = [i for i in project.items if choice == "All" or i.status == choice.lower()]
    if not shown:
        if not project.items:
            st.info("No requirements yet. Add a PDF, or load the sample.")
        elif choice == "Suggested":
            st.success("Everything is reviewed. Next: build a budget.")
        else:
            st.info(f"No {choice.lower()} items.")
    pages = max(1, -(-len(shown) // PAGE_SIZE))
    page = st.number_input(f"Page (of {pages})", 1, pages) if pages > 1 else 1
    for item in shown[(page - 1) * PAGE_SIZE: page * PAGE_SIZE]:
        with st.container(border=True), st.form(f"item-{version}-{item.id}", border=False):
            st.markdown(f"**{item.id}** · {item.status} · {origin(item)}")
            if item.quote:
                st.text(f"\u201c{item.quote}\u201d")
            a, b, c, d = st.columns([3, 2, 1, 1])
            name = a.text_input("Name", item.name)
            op = b.selectbox("Rule", OPS, OPS.index(item.op), format_func=RULES.get)
            value = c.text_input("Number", item.value)
            unit = d.text_input("Unit", item.unit)
            if (item.value, item.unit) != (item.original_value, item.original_unit):
                st.caption(f"First written as: {item.original_value} {item.original_unit}")
            yes, no, _ = st.columns([1, 1, 4])
            accept = yes.form_submit_button("Save" if item.status == "accepted" else "Accept", type="primary",
                                            width="stretch")
            reject = no.form_submit_button("Reject", disabled=item.status == "rejected", width="stretch")
            if accept or reject:
                try:
                    changed = (ops.revise(item, name, op, value, unit, "accepted") if accept
                               else item.model_copy(update={"status": "rejected"}))
                except ValueError as error:
                    st.error(ops.explain(error))
                else:
                    ops.replace_item(project, changed)
                    done(f"{item.id} {changed.status}")

# ---------- budgets ----------
with budget_tab:
    st.header("Budgets")
    st.write("A budget adds up its parts and checks the total against a limit. One part makes a single limit check.")
    limits = [i.id for i in accepted if i.kind == "limit"]
    if not limits or len(accepted) < 2:
        st.info("Accept at least two items first. One of them must be a limit, such as \u201cat most 20 ms\u201d.")
    else:
        for parts, limit in ops.budget_ideas(project):
            with st.container(border=True):
                st.markdown("**Possible budget.** These look like parts of one limit. Is that right?")
                st.code(formula(Budget(id="idea", name="idea", terms=parts, limit=limit)), language=None, wrap_lines=True)
                if st.button("Use this formula", key=f"idea-{version}-{limit}"):
                    number = ops.next_number(project.budgets)
                    project.budgets = [*project.budgets, Budget(id=f"BUD-{number:03d}", name=items[limit].name,
                                                                terms=parts, limit=limit)]
                    done("Budget created. Check the formula, then confirm it.")
        with st.expander("New budget", expanded=not project.budgets), st.form(f"budget-{version}-{len(project.budgets)}"):
            name = st.text_input("Name", placeholder="end-to-end response")
            terms = st.multiselect("Parts to add up", [i.id for i in accepted], format_func=label)
            limit = st.selectbox("Limit", limits, index=None, format_func=label, placeholder="Choose the limit")
            if st.form_submit_button("Create budget", type="primary"):
                if not name.strip() or not terms or not limit:
                    st.error("Give it a name, at least one part and a limit.")
                elif limit in terms:
                    st.error("The limit cannot also be one of the parts.")
                else:
                    number = ops.next_number(project.budgets)
                    project.budgets = [*project.budgets, Budget(id=f"BUD-{number:03d}", name=name.strip(),
                                                                terms=terms, limit=limit)]
                    done("Budget created. Check the formula, then confirm it.")
    for change in evaluate(project):
        budget = next(b for b in project.budgets if b.id == change.before.budget_id)
        with st.container(border=True):
            st.subheader(budget.name)
            st.code(formula(budget), language=None, wrap_lines=True)
            if not budget.confirmed:
                st.write("Is this formula right?")
                if st.button("Confirm budget", key=f"confirm-{version}-{budget.id}", type="primary"):
                    project.budgets = [b.model_copy(update={"confirmed": True}) if b.id == budget.id else b
                                       for b in project.budgets]
                    done("Budget confirmed")
            else:
                show_result(change.before)
            with st.expander("Edit or delete"):
                known = list(dict.fromkeys([*budget.terms, *(i.id for i in accepted)]))
                known_limits = list(dict.fromkeys([budget.limit, *limits]))
                terms = st.multiselect("Parts", known, budget.terms, format_func=label,
                                       key=f"terms-{version}-{budget.id}")
                limit = st.selectbox("Limit", known_limits, format_func=label, key=f"limit-{version}-{budget.id}")
                st.caption("Changing the parts or the limit means you confirm the budget again.")
                a, b, _ = st.columns([1, 1, 4])
                if a.button("Save changes", key=f"save-{version}-{budget.id}", width="stretch"):
                    if not terms or limit in terms:
                        st.error("Choose at least one part. The limit cannot also be a part.")
                    else:
                        edited = edit_budget(budget, terms=terms, limit=limit)
                        project.budgets = [edited if x.id == budget.id else x for x in project.budgets]
                        done("Budget saved")
                if b.button("Delete", key=f"delete-{version}-{budget.id}", width="stretch"):
                    project.budgets = [x for x in project.budgets if x.id != budget.id]
                    done("Budget deleted")

# ---------- what-if ----------
with what_if_tab:
    st.header("What if?")
    st.write("Try a new number and see what breaks. Your saved values do not change.")
    used = list(dict.fromkeys(i for b in project.budgets for i in [*b.terms, b.limit] if i in items))
    if not used:
        st.info("Create and confirm a budget first, or load the sample.")
    else:
        with st.container(border=True):
            a, b, c, d = st.columns([4, 1, 1, 1], vertical_alignment="bottom")
            target = a.selectbox("Change", used, format_func=label, key=f"target-{version}")
            current = next((w for w in project.what_if if w.req_id == target), None)
            value = b.text_input("New number", current.new_value if current else items[target].value,
                                 key=f"new-{version}-{target}")
            unit = c.text_input("Unit", current.unit if current else items[target].unit,
                                key=f"unit-{version}-{target}")
            if d.button("Try it", type="primary", width="stretch"):
                try:
                    ops.set_what_if(project, target, value, unit)
                    st.rerun()
                except ValueError as error:
                    st.error(ops.explain(error))
            for w in project.what_if:
                a, b = st.columns([6, 1], vertical_alignment="center")
                a.markdown(f"**{items[w.req_id].name}:** {items[w.req_id].value} {items[w.req_id].unit} "
                           f"\u2192 **{w.new_value} {w.unit}**")
                if b.button("Undo", key=f"undo-{version}-{w.req_id}", width="stretch"):
                    project.what_if = [x for x in project.what_if if x.req_id != w.req_id]
                    st.rerun()
        changes = evaluate(project)
        newly = [c for c in changes if c.newly_broken]
        if project.what_if:
            st.subheader(f"{len(newly)} budget{'' if len(newly) == 1 else 's'} would newly break" if newly
                         else "Nothing new breaks")
        # Affected budgets first, broken ones at the top.
        for change in sorted(changes, key=lambda c: (not c.newly_broken, not c.after.changed)):
            budget = next(b for b in project.budgets if b.id == change.after.budget_id)
            with st.container(border=True):
                st.markdown(f"#### {budget.name}")
                show_result(change.after)
                if change.after.changed or project.what_if and change.before != change.after:
                    st.caption(f"Before the change: {change.before.message}")
                with st.expander("Sources"):
                    for i in [*budget.terms, budget.limit]:
                        if i in items:
                            st.markdown(f"**{label(i)}**, {origin(items[i])}")
                            if items[i].quote:
                                st.text(f"\u201c{items[i].quote}\u201d")
        st.subheader("Dependency graph")
        st.caption("Requirement \u2192 budget \u2192 limit. Red means broken. A thick border means you changed it.")
        st.graphviz_chart(dependency_graph(project), width="stretch")

# ---------- report ----------
with report_tab:
    st.header("Report")
    if not project.budgets:
        st.info("Create a budget first, or load the sample.")
    else:
        text = project_report(project)
        st.download_button("Download report", text, "reqbreak-report.md", "text/markdown", type="primary")
        with st.container(border=True):
            st.markdown(text)
