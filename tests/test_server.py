"""The server and its rules: nothing outside this computer, clear errors, no lost work."""
import base64
import gzip
import hashlib
import json
import re
import socket
import time

import pytest
from starlette.testclient import TestClient

from reqbreak.extract import document
from reqbreak.sample import SAMPLES
from reqbreak.web import server


@pytest.fixture(autouse=True)
def no_internet(monkeypatch):
    real = socket.socket.connect

    def local_only(self, address):
        if isinstance(address, tuple) and address[0] not in ("127.0.0.1", "::1", "localhost"):
            raise AssertionError(f"tried to reach {address}")
        return real(self, address)
    monkeypatch.setattr(socket.socket, "connect", local_only)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(server, "models_ready", lambda: None)  # no model unless a test adds one
    with TestClient(server.app) as c:
        yield c


def read(client, data, **fields):
    job = client.post("/api/jobs", files={"file": ("spec.pdf", data)}, data=fields).json()
    for _ in range(200):
        job = client.get(f"/api/jobs/{job['id']}").json()
        if job["stage"] in ("done", "failed"):
            return job
        time.sleep(.05)
    raise AssertionError("still reading")


def test_pages_and_every_file_they_load(client):
    page = client.get("/")
    assert page.status_code == 200 and "default-src 'self'" in page.headers["content-security-policy"]
    paths = re.findall(r'(?:src|href)="(/static/[^"]+)"', page.text)
    assert len(paths) > 3
    for path in paths:
        assert client.get(path).status_code == 200, path
    # Every inline script in the page must be one the security rule allows, and nothing else may run.
    policy = page.headers["content-security-policy"]
    inline = re.findall(r"<script(?![^>]*\ssrc=)[^>]*>(.*?)</script>", page.text, re.S)
    assert inline and "'unsafe-eval'" not in policy and "'unsafe-inline'" not in policy.split("script-src")[1].split(";")[0]
    for script in inline:
        assert base64.b64encode(hashlib.sha256(script.encode()).digest()).decode() in policy
    # Only names inside React, Next, core-js and the PDF reader: help pages in error messages, a licence, and pretend
    # addresses without a dot. None is ever opened, and the security rule above would stop it anyway.
    known = r"https?://(www\.w3\.org/|react\.dev/errors|nextjs\.org/docs/|github\.com/zloirock/core-js|emscripten\.org/docs/|[^./]+(/|$))"
    for file in server.STATIC.rglob("*"):
        if file.suffix in (".js", ".css", ".html"):
            found = re.findall(r"https?://[^\s\"'`)<\\]*", file.read_text(encoding="utf-8"))
            assert not [u for u in found if not re.match(known, u)], f"{file.name} mentions an outside address"


def test_change_one_number(client):
    project = client.get("/api/sample?name=demo").json()
    view = client.post("/api/analyse", json=project).json()["budgets"][0]
    assert view["message"] == "1 ms to spare"
    change = client.post("/api/change", json={"req_id": "REQ-001", "value": "7000", "unit": "us"}).json()
    view = client.post("/api/evaluate", json={**project, "what_if": [change]}).json()["budgets"][0]
    assert view["message"] == "over by 1 ms" and view["newly_broken"] and view["before"]["message"] == "1 ms to spare"
    assert "over by 1 ms" in client.post("/api/report", json={**project, "what_if": [change]}).text


def test_reads_a_pdf_without_any_model(client):
    job = read(client, (SAMPLES / "drone.pdf").read_bytes(), model="qwen3:8b", statement="100", item="50")
    assert job["stage"] == "done" and len(job["found"]["statements"]) == 551 and len(job["found"]["groups"]) == 15
    assert job["found"]["statements"][0]["id"] == "S-0100" and job["found"]["items"][0]["id"] == "REQ-050"


def test_names_from_the_model_arrive_later_and_a_stopped_model_loses_nothing(client, monkeypatch):
    monkeypatch.setattr(document, "OLLAMA_URL", "http://127.0.0.1:9")  # never the real one, which may be slow to wake
    monkeypatch.setattr(server, "models_ready", lambda: ["qwen3:8b"])
    monkeypatch.setattr(document, "suggest", lambda text, before, after, model: [
        {"name": "better name", "value": q.value, "unit": q.unit, "op": q.op, "keep": True}
        for q in document.find_quantities(text)])
    job = read(client, (SAMPLES / "demo.pdf").read_bytes(), model="qwen3:8b")
    assert job["stage"] == "done" and any(u.get("name") == "better name" for u in job["updates"])

    def stopped(*_):
        raise document.ModelError("no answer")
    monkeypatch.setattr(document, "suggest", stopped)
    job = read(client, (SAMPLES / "demo.pdf").read_bytes(), model="qwen3:8b")
    assert job["stage"] == "done" and job["found"]["items"]


@pytest.mark.parametrize("data, message", [
    (b"hello", "not a PDF"), (b"%PDF-1.7 broken", "Cannot open"), (b"", "not a PDF")])
def test_bad_files_get_a_clear_message(client, data, message):
    reply = client.post("/api/jobs", files={"file": ("x.pdf", data)}).json()
    if "id" in reply:
        reply = read(client, data)
    assert message in reply["error"]


@pytest.mark.parametrize("path, body", [
    ("/api/analyse", b"{"), ("/api/analyse", b"[]"), ("/api/analyse", b'{"items": [{"id": "REQ-1"}]}'),
    ("/api/item", b'{"name": "x", "op": "<=", "value": "five", "unit": "ms"}'),
    ("/api/item", b'{"name": "x", "op": "<=", "value": "5", "unit": "flurbs"}'),
    ("/api/change", b'{"req_id": "REQ-001", "value": "1e99999999", "unit": "ms"}')])
def test_bad_input_is_refused_politely(client, path, body):
    reply = client.post(path, content=body)
    assert reply.status_code == 400 and reply.json()["error"] and "Traceback" not in reply.text


def test_too_big_unknown_and_cancelled(client, monkeypatch):
    monkeypatch.setattr(server, "MOST_MB", 0)
    assert client.post("/api/analyse", content=b" " * (2 * 1024 * 1024)).status_code == 413
    assert client.get("/api/jobs/nope").status_code == 404
    assert client.get("/samples/..%2Frequirements.txt").status_code == 404
    assert client.get("/static/..%2Fserver.py").status_code == 404


def test_the_browser_can_read_the_pdf_and_send_only_its_text(client):
    data = (SAMPLES / "drone.pdf").read_bytes()
    pages = document._pages(data, lambda: False, lambda n, total: None)
    body = {"name": "drone.pdf", "pages": pages, "statement": 5, "item": 9, "group": "G2"}
    found = client.post("/api/read", json=body).json()
    job = read(client, data, statement="5", item="9", group="G2")["found"]
    for kind in ("statements", "items"):
        job[kind] = [{**x, "doc": "drone.pdf"} for x in job[kind]]
    assert found == job and len(found["statements"]) == 551
    packed = client.post("/api/read", content=gzip.compress(json.dumps(body).encode()))
    assert packed.json() == found
    # Everything that one visit sends or gets for this document must fit through Vercel's 4.5 MB.
    assert len(gzip.compress(json.dumps(body).encode())) < 100_000


@pytest.mark.parametrize("body, says", [
    (gzip.compress(b"{}")[:-6], "damaged"), (b"\x1f\x8bnonsense", "damaged"),
    (gzip.compress(b'{"pages": 5}'), "not valid"), (gzip.compress(b'{"pages": [1]}'), "not valid"),
    (gzip.compress(b'{"pages": [" "]}'), "no selectable text")])
def test_bad_packed_text_is_explained(client, body, says):
    reply = client.post("/api/read", content=body)
    assert reply.status_code == 400 and says in reply.json()["error"]


def test_a_small_packed_body_cannot_fill_the_memory(client, monkeypatch):
    monkeypatch.setattr(server, "MOST_MB", 1)
    assert client.post("/api/read", content=gzip.compress(b" " * 5_000_000)).status_code == 413


def test_built_files_are_kept_but_the_page_is_always_fresh(client):
    script = re.search(r'"(/static/_next/static/[^"]+\.js)"', client.get("/").text)[1]
    assert "immutable" in client.get(script).headers["cache-control"]
    for path in ("/", "/api/status", "/static/_next/static/missing.js"):
        assert client.get(path).headers["cache-control"] == "no-cache"


def test_vercel_finds_the_app():
    import app as launcher
    assert launcher.app is server.app


def test_links_fixes_and_chain(client, monkeypatch):
    drone = client.get("/api/sample?name=drone").json()
    broken = next(b for b in client.post("/api/evaluate", json=drone).json()["budgets"] if b["status"] == "break")
    way = client.post("/api/fixes", json={**drone, "budget": broken["id"], "fixed": []}).json()["fixes"][0]
    drone["what_if"] = [{k: c[k] for k in ("req_id", "new_value", "unit")} for c in way["changes"]]
    after = client.post("/api/evaluate", json=drone).json()
    assert next(b for b in after["budgets"] if b["id"] == broken["id"])["status"] == "ok" and after["chain"]["budgets"]
    assert client.post("/api/fixes", json={**drone, "budget": "nope"}).status_code == 400
    # Without a model, the links that code can find still come back.
    text = "The logger shall store every alarm message for ninety days."
    rows = [{"id": f"S-000{n}", "doc": "x.pdf", "page": 1, "text": text} for n in (1, 2)]
    found = client.post("/api/links", json={"statements": rows}).json()
    assert [x["kind"] for x in found["links"]] == ["duplicate"] and found["pairs"] == [] and found["model"] is None
    pair = [{"id": r["id"], "text": r["text"], "ref": None} for r in rows]
    assert client.post("/api/links/judge", json={"model": "other", "pairs": [pair]}).status_code == 400
    monkeypatch.setattr(server, "judge", lambda pairs, model: [])
    assert client.post("/api/links/judge", json={"model": server.MODELS[0], "pairs": [pair]}).json() == {"links": []}
    assert client.post("/api/links/judge", json={"model": server.MODELS[0], "pairs": [pair] * 41}).status_code == 400
