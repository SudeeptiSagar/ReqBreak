"""The ReqBreak web server.

It keeps no projects: each project lives in the visitor's browser and is sent along when something
must be calculated. That makes it safe to run for one person or for many.
"""
import base64
import hashlib
import json
import os
import re
import zlib
from pathlib import Path

import requests
from pydantic import ValidationError
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.middleware import Middleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from reqbreak import project as ops
from reqbreak.analysis import analyse, evaluate_views
from reqbreak.chain import chain
from reqbreak.compare import compare
from reqbreak.csv_import import import_budgets
from reqbreak.extract.document import EMBEDDER, embed, group_statements, models_ready, read_pages
from reqbreak.extract.model import ModelError
from reqbreak.extract.pdf import ExtractionError
from reqbreak.fixes import fixes
from reqbreak.links import judge, questions, written
from reqbreak.report import project_report
from reqbreak.sample import SAMPLES, load_sample
from reqbreak.schema import Project, Requirement, Statement

from .jobs import Jobs

STATIC = Path(__file__).parent / "static"
MODELS = ["qwen3:8b", "qwen3:4b"]
# On a public server there is no local model. Set REQBREAK_NO_MODEL=1 to say so. Vercel sets VERCEL itself.
# The visitor's browser then reads the PDF and sends only its text, so nothing is kept between requests.
NO_MODEL = os.environ.get("REQBREAK_NO_MODEL") == "1" or "VERCEL" in os.environ
MOST_MB = int(os.environ.get("REQBREAK_MAX_MB", "50"))


def _own_scripts():
    """The built page starts itself with a few inline scripts. Only those exact ones may run."""
    page = STATIC / "index.html"
    found = re.findall(r"<script(?![^>]*\ssrc=)[^>]*>(.*?)</script>", page.read_text(encoding="utf-8"), re.S) if page.exists() else []
    return " ".join(f"'sha256-{base64.b64encode(hashlib.sha256(x.encode()).digest()).decode()}'" for x in dict.fromkeys(found))


HEADERS = [
    (b"content-security-policy", b"default-src 'self'; script-src 'self' " + _own_scripts().encode()
                                 + b" 'wasm-unsafe-eval'"  # for the PDF reader in the browser
                                 b"; img-src 'self' data:; "
                                 b"style-src 'self' 'unsafe-inline'; "
                                 b"object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'self'"),
    (b"x-content-type-options", b"nosniff"), (b"referrer-policy", b"no-referrer")]
FOREVER = b"public, max-age=31536000, s-maxage=31536000, immutable"
jobs = Jobs()


class Problem(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


class SafeHeaders:
    """Headers for every answer, and a size limit for everything sent in."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        size, limit = 0, (MOST_MB + 1) * 1024 * 1024

        async def counted():
            nonlocal size
            message = await receive()
            size += len(message.get("body", b""))
            if size > limit:
                raise Problem(f"That is too big. The limit is {MOST_MB} MB.", 413)
            return message

        async def with_headers(message):
            if message["type"] == "http.response.start":
                # Built files have a new name whenever they change, so everyone may keep them.
                keep = scope["path"].startswith("/static/_next/static/") and message["status"] == 200
                message["headers"] = [*message["headers"], *HEADERS, (b"cache-control", FOREVER if keep else b"no-cache")]
            await send(message)
        await self.app(scope, counted, with_headers)


async def _body(request):
    """The body, unpacked if the browser packed it. Hosts limit what may be sent, and text packs well."""
    data = await request.body()
    if data[:2] != b"\x1f\x8b":
        return data
    most, unpack = MOST_MB * 1024 * 1024, zlib.decompressobj(31)
    try:
        data = unpack.decompress(data, most + 1)
    except zlib.error:
        raise Problem("The request arrived damaged. Try again.") from None
    if len(data) > most:
        raise Problem(f"That is too big. The limit is {MOST_MB} MB.", 413)
    if not unpack.eof:
        raise Problem("The request arrived damaged. Try again.")
    return data


async def _json(request):
    try:
        body = json.loads(await _body(request))
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise Problem("The request is not valid JSON.") from None
    if not isinstance(body, dict):
        raise Problem("The request is not valid.")
    return body


def _project(data):
    return ops.open_text(json.dumps(data))


async def _upload(request):
    form = await request.form(max_files=1, max_fields=10, max_part_size=1024 * 1024)
    file = form.get("file")
    if file is None or not hasattr(file, "read"):
        raise Problem("Choose a file first.")
    return form, file, await file.read()


def _count(form, key):
    value = str(form.get(key, "1"))
    return int(value) if re.fullmatch(r"\d{1,7}", value) else 1


# ---------- pages ----------
async def index(request):
    return FileResponse(STATIC / "index.html")


async def status(request):
    have = None if NO_MODEL else await run_in_threadpool(models_ready)
    return JSONResponse({"models": [m for m in MODELS if m in (have or [])], "running": have is not None,
                         "hosted": NO_MODEL, "max_mb": MOST_MB,
                         "embedder": any(m.split(":")[0] == EMBEDDER for m in have or [])})


async def sample(request):
    name = "drone.json" if request.query_params.get("name") == "drone" else "demo.json"
    return JSONResponse((await run_in_threadpool(load_sample, name)).model_dump())


async def sample_pdf(request):
    name = request.path_params["name"]
    if name not in ("demo.pdf", "drone.pdf", "drone_v2.pdf"):
        raise Problem("There is no such sample.", 404)
    return FileResponse(SAMPLES / name)


async def analyse_project(request):
    body = await _json(request)
    return JSONResponse(await run_in_threadpool(lambda: analyse(_project(body))))


async def evaluate_project(request):
    body = await _json(request)
    start = [str(i) for i in body.pop("start", [])][:50]  # requirements to follow even without a new number

    def work():
        project = _project(body)
        return {"budgets": evaluate_views(project), "chain": chain(project, start)}
    return JSONResponse(await run_in_threadpool(work))


async def fix_budget(request):
    body = await _json(request)
    budget, fixed = str(body.pop("budget", "")), [str(i) for i in body.pop("fixed", [])]
    return JSONResponse({"fixes": await run_in_threadpool(lambda: fixes(_project(body), budget, fixed))})


# ---------- links between requirements ----------
async def find_links(request):
    """What code can link by itself, and the pairs worth asking the model about."""
    body = await _json(request)
    have = [] if NO_MODEL else await run_in_threadpool(models_ready) or []
    model = next((m for m in MODELS if m in have), None)

    def work():
        project = _project(body)
        known = [*project.links, *(w for w in written(project.statements)
                                   if {w.a, w.b} not in [{x.a, x.b} for x in project.links])]
        pairs = []
        if model:
            ids = [s.id for s in project.statements]
            vectors = embed([s.text for s in project.statements]) if len(ids) > 1 else None
            pairs = [(ids[a], ids[b]) for a, b in questions(project.statements, vectors, known)]
        return {"links": [x.model_dump() for x in known[len(project.links):]], "pairs": pairs, "model": model}
    return JSONResponse(await run_in_threadpool(work))


async def judge_links(request):
    """A few pairs at a time, so the browser can show progress and stop at any moment."""
    body = await _json(request)
    if NO_MODEL:
        raise Problem("There is no local model here.")
    model, pairs = str(body.get("model", "")), body.get("pairs")
    if model not in MODELS or not isinstance(pairs, list) or len(pairs) > 40:
        raise Problem("The request is not valid.")
    texts = [tuple(Statement(id=str(s.get("id")), doc="-", page=1, text=str(s.get("text")), ref=s.get("ref")) for s in pair) for pair in pairs]
    try:
        found = await run_in_threadpool(judge, [p for p in texts if len(p) == 2], model)
    except requests.RequestException:
        raise Problem("The local model stopped answering. Start Ollama, then try again.") from None
    except ModelError as error:
        raise Problem(str(error)) from None
    return JSONResponse({"links": [{**x.model_dump(), "sure": round(sure, 3)} for x, sure in found]})


async def open_project(request):
    data = await _body(request)
    return JSONResponse((await run_in_threadpool(ops.open_text, data)).model_dump())


async def check_item(request):
    """Check a typed or edited item, and return it in standard form."""
    body = await _json(request)
    fields = [str(body.get(k, "")) for k in ("name", "op", "value", "unit")]
    if body.get("item"):
        item = ops.revise(Requirement(**body["item"]), *fields, "accepted")
    else:
        item = ops.manual_item(Project(), *fields)
    return JSONResponse(item.model_dump())


async def check_change(request):
    """Check a what-if number."""
    body = await _json(request)
    trial = Project()
    ops.set_what_if(trial, str(body.get("req_id", "")), str(body.get("value", "")), str(body.get("unit", "")))
    return JSONResponse(trial.what_if[0].model_dump())


async def report(request):
    body = await _json(request)
    return Response(await run_in_threadpool(lambda: project_report(_project(body))), media_type="text/markdown")


async def csv_file(request):
    form, _, data = await _upload(request)
    items, budgets = await run_in_threadpool(import_budgets, data, _count(form, "item"), _count(form, "budget"))
    return JSONResponse({"items": [i.model_dump() for i in items], "budgets": [b.model_dump() for b in budgets]})


async def compare_versions(request):
    body = await _json(request)
    def work():
        return compare(_project(body.get("project")), [Statement(**s) for s in body.get("statements", [])],
                       [Requirement(**i) for i in body.get("items", [])], body.get("doc"))
    return JSONResponse(await run_in_threadpool(work))


# ---------- reading documents ----------
def _name(name):
    return re.sub(r"[\x00-\x1f]", "", Path(str(name or "")).name)[:120] or "document.pdf"


async def read_text(request):
    """Find the requirements in page texts that the browser took from a PDF. One request, one answer."""
    body = await _json(request)
    pages, prefix = body.get("pages"), str(body.get("group", "G"))
    if not isinstance(pages, list) or not all(isinstance(p, str) for p in pages):
        raise Problem("The request is not valid.")

    def work():
        statements, items, sections, titles = read_pages(pages, _name(body.get("name")), _count(body, "statement"), _count(body, "item"))
        groups = group_statements(statements, sections, titles, None, prefix if re.fullmatch(r"G\d{0,5}", prefix) else "G")
        return {"statements": [s.model_dump() for s in statements], "items": [i.model_dump() for i in items],
                "groups": [g.model_dump() for g in groups]}
    return JSONResponse(await run_in_threadpool(work))


async def start_job(request):
    form, file, data = await _upload(request)
    if not data.startswith(b"%PDF") and b"%PDF" not in data[:1024]:
        raise Problem("That is not a PDF.")
    name = _name(file.filename)
    model = str(form.get("model", ""))
    have = [] if NO_MODEL else await run_in_threadpool(models_ready) or []
    prefix = str(form.get("group", "G"))
    job = jobs.start(data, name, model if model in MODELS and model in have else None, _count(form, "statement"),
                     _count(form, "item"), prefix if re.fullmatch(r"G\d{0,5}", prefix) else "G")
    return JSONResponse(job.view())


async def job_state(request):
    job = jobs.get(request.path_params["job"])
    if job is None:
        raise Problem("This upload is no longer on the server. Add the PDF again.", 404)
    after = request.query_params.get("after", "0")
    return JSONResponse(job.view(int(after) if after.isdigit() else 0, request.query_params.get("found") != "0"))


async def cancel_job(request):
    return JSONResponse({"cancelled": jobs.cancel(request.path_params["job"])})


async def _problem(request, error):
    return JSONResponse({"error": ops.explain(error)}, status_code=getattr(error, "status", 400))

app = Starlette(
    routes=[
        Route("/", index), Route("/api/status", status), Route("/api/sample", sample),
        Route("/samples/{name}", sample_pdf),
        Route("/api/analyse", analyse_project, methods=["POST"]),
        Route("/api/evaluate", evaluate_project, methods=["POST"]),
        Route("/api/fixes", fix_budget, methods=["POST"]), Route("/api/links", find_links, methods=["POST"]),
        Route("/api/links/judge", judge_links, methods=["POST"]),
        Route("/api/open", open_project, methods=["POST"]), Route("/api/item", check_item, methods=["POST"]),
        Route("/api/change", check_change, methods=["POST"]), Route("/api/report", report, methods=["POST"]),
        Route("/api/csv", csv_file, methods=["POST"]), Route("/api/compare", compare_versions, methods=["POST"]),
        Route("/api/read", read_text, methods=["POST"]),
        Route("/api/jobs", start_job, methods=["POST"]), Route("/api/jobs/{job}", job_state),
        Route("/api/jobs/{job}", cancel_job, methods=["DELETE"]),
        Mount("/static", StaticFiles(directory=STATIC)),
    ],
    middleware=[Middleware(SafeHeaders), Middleware(GZipMiddleware, minimum_size=1000)],
    exception_handlers={Problem: _problem, ExtractionError: _problem, ValidationError: _problem, ValueError: _problem})
