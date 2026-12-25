"""The server and its rules: nothing outside this computer, clear errors, no lost work."""
import base64
import hashlib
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
    assert inline and "unsafe-eval" not in policy and "'unsafe-inline'" not in policy.split("script-src")[1].split(";")[0]
    for script in inline:
        assert base64.b64encode(hashlib.sha256(script.encode()).digest()).decode() in policy
    # Only names inside React, Next and core-js: help pages in error messages, a licence, and pretend
    # addresses without a dot. None is ever opened, and the security rule above would stop it anyway.
    known = r"https?://(www\.w3\.org/|react\.dev/errors|nextjs\.org/docs/|github\.com/zloirock/core-js|[^./]+(/|$))"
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
