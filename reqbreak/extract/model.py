"""Local model calls through Ollama. The model only suggests; code checks."""
import json

import requests

from reqbreak.schema import number_text

from .normalize import standard_unit
from .quantities import find_quantities, quote_around

OLLAMA_URL = "http://127.0.0.1:11434"
OPS = ["==", "<", "<=", ">", ">="]

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {"items": {"type": "array", "maxItems": 12, "items": {
        "type": "object",
        "properties": {
            "quote": {"type": "string"},
            "name": {"type": "string"},
            "op": {"type": "string", "enum": OPS},
            "value": {"type": "string"},
            "unit": {"type": "string"},
        },
        "required": ["quote", "name", "op", "value", "unit"],
    }}},
    "required": ["items"],
}

_RULES = """You extract numeric requirements from engineering documents.
Read only the TARGET sentence. BEFORE and AFTER are context to help you name things.
Return one item for every number in TARGET that has a physical or digital unit and describes the system.

- quote: copy the exact words from TARGET that contain the number and its unit. Never change them.
- name: 2 to 6 words saying what is measured, such as "sensor response time".
- value: the whole number exactly as written, without the unit. Keep decimals and minus signs: 2.5, 0.5, -20.
- unit: the unit exactly as written in TARGET.
- op: "<=" for within, at most, maximum, up to, no more than, shall not exceed.
      "<" for less than, under, below. ">=" for at least, minimum, no less than.
      ">" for more than, greater than, above, exceeds. "==" when it simply states a value.

For a range such as "5 to 8 seconds", return two items: ">=" with the lower number and "<=" with the upper number.

Skip dates, version numbers, section numbers, page numbers and requirement IDs.
Never calculate, convert or guess. If nothing fits, return {"items": []}."""

_EXAMPLES = """

Examples:
TARGET: The sensor shall respond within 5 ms.
{"items":[{"quote":"The sensor shall respond within 5 ms","name":"sensor response time","op":"<=","value":"5","unit":"ms"}]}
TARGET: The pump runs at 24 V and shall draw less than 1.5 A.
{"items":[{"quote":"The pump runs at 24 V","name":"pump supply voltage","op":"==","value":"24","unit":"V"},{"quote":"shall draw less than 1.5 A","name":"pump current draw","op":"<","value":"1.5","unit":"A"}]}
TARGET: Storage temperature is -10 to 40 \u00b0C.
{"items":[{"quote":"Storage temperature is -10 to 40 \u00b0C","name":"storage temperature","op":">=","value":"-10","unit":"\u00b0C"},{"quote":"Storage temperature is -10 to 40 \u00b0C","name":"storage temperature","op":"<=","value":"40","unit":"\u00b0C"}]}
TARGET: Section 3.2 was revised on 5 May 2004.
{"items":[]}"""

_V3 = _RULES.replace("Never calculate,", """Table rows, stated figures and short fragments count too. A person reviews every item, so include it when unsure.
Never calculate,""") + """

Examples:
TARGET: Section 3.2 was revised on 5 May 2004.
{"items":[]}
TARGET: Storage temperature is -10 to 40 \u00b0C.
{"items":[{"quote":"Storage temperature is -10 to 40 \u00b0C","name":"storage temperature","op":">=","value":"-10","unit":"\u00b0C"},{"quote":"Storage temperature is -10 to 40 \u00b0C","name":"storage temperature","op":"<=","value":"40","unit":"\u00b0C"}]}
TARGET: Backup link 64 kbps M O O
{"items":[{"quote":"Backup link 64 kbps","name":"backup link rate","op":"==","value":"64","unit":"kbps"}]}
TARGET: The pump runs at 24 V and shall start within 1.5 seconds.
{"items":[{"quote":"The pump runs at 24 V","name":"pump supply voltage","op":"==","value":"24","unit":"V"},{"quote":"shall start within 1.5 seconds","name":"pump start time","op":"<=","value":"1.5","unit":"seconds"}]}"""

# v2 skipped many real items on candidates 101-400, so it is kept only for comparison.
PROMPTS = {"v1": _RULES, "v2": _RULES + _EXAMPLES, "v3": _V3}


# The better way: code finds each number and its rule, the model says what it means.
JUDGE = """You read engineering documents. Code has already found every number with a unit in the TARGET sentence.
Answer for every numbered quantity in the list, in order.

- name: 2 to 6 words saying what is measured, such as "sensor response time". Use words from the sentence.
- keep: true if the sentence states this quantity about the system, its use or the project. Estimates, settings, percentages, short table rows and fragments all count.
  false only if it is part of a name, a document, table or section number, a unit definition, or general background that is not about this system."""


class ModelError(Exception):
    """The model answered, but the answer is unusable."""


def _chat(model, system, user, schema, num_ctx, timeout):
    response = requests.post(f"{OLLAMA_URL}/api/chat", timeout=timeout, json={
        "model": model, "stream": False, "think": False, "format": schema, "keep_alive": "30m",
        "options": {"temperature": 0, "num_ctx": num_ctx, "num_predict": 1200, "seed": 1},
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    })
    response.raise_for_status()
    body = response.json()
    if body.get("done_reason") == "length":
        raise ModelError("answer cut off")
    try:
        return json.loads(body["message"]["content"])["items"]
    except (KeyError, TypeError, ValueError) as error:
        raise ModelError(f"bad answer: {error}") from None


def _judge(sentence, before, after, model, num_ctx, timeout):
    found = find_quantities(sentence)
    if not found:
        return []
    schema = {"type": "object", "properties": {"items": {
        "type": "array", "minItems": len(found), "maxItems": len(found), "items": {
            "type": "object",
            "properties": {"number": {"type": "integer"}, "name": {"type": "string"},
                           "keep": {"type": "boolean"}},
            "required": ["number", "name", "keep"]}}}, "required": ["items"]}
    # Show a few words of context, because the same number can appear twice.
    listed = "\n".join(f"{n}. {q.value} {q.unit}   in: ...{sentence[max(0, q.start - 40):q.end + 25]}..."
                       for n, q in enumerate(found, 1))
    answers = _chat(model, JUDGE, f"BEFORE: {before}\nTARGET: {sentence}\nAFTER: {after}\n\nQUANTITIES:\n{listed}",
                    schema, num_ctx, timeout)
    by_number = {a["number"]: a for a in answers}
    if set(by_number) != set(range(1, len(found) + 1)):
        raise ModelError("the model did not answer for every number")
    return [{"quote": quote_around(sentence, q), "name": by_number[n]["name"], "op": q.op,
             "value": q.value, "unit": q.unit, "keep": by_number[n]["keep"] and not q.is_name}
            for n, q in enumerate(found, 1)]


def suggest(sentence, before="", after="", model="qwen3:8b", prompt="judge", num_ctx=4096, timeout=180):
    """Raw suggestions for one sentence. Raises requests errors or ModelError.

    prompt "judge": code finds the numbers and rules, and the model explains them.
    "v1" to "v3": the model does both.
    """
    if prompt == "judge":
        return _judge(sentence, before, after, model, num_ctx, timeout)
    return _chat(model, PROMPTS[prompt], f"BEFORE: {before}\nTARGET: {sentence}\nAFTER: {after}",
                 RESPONSE_SCHEMA, num_ctx, timeout)


def clean(raw):
    """Turn a raw suggestion into PRD fields. Raises ValueError on a bad number or unit.

    The model copies text; code decides kind, the plain number and the standard unit.
    """
    return {
        "name": raw["name"].strip() or "unnamed",
        "kind": "value" if raw["op"] == "==" else "limit",
        "op": raw["op"],
        "value": number_text(raw["value"]),
        "unit": standard_unit(raw["unit"]),
        "original_value": raw["value"].strip(),
        "original_unit": raw["unit"].strip(),
        "quote": raw["quote"],
    }
