"""Read documents in the background. Results are kept in memory for an hour, never on disk."""
import secrets
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import requests

from reqbreak.extract import document
from reqbreak.extract.pdf import ExtractionError

KEEP_SECONDS = 3600
MOST_JOBS = 40


class Job:
    def __init__(self):
        self.id = secrets.token_urlsafe(18)
        self.made = time.time()
        self.stage, self.done, self.total = "waiting", 0, 0
        self.error = self.note = None
        self.found = None  # statements, items and groups, once the document is read
        self.updates = []
        self.stop = threading.Event()

    def progress(self, stage, done, total):
        self.stage, self.done, self.total = stage, done, total

    def view(self, after=0, want_found=True):
        return {"id": self.id, "stage": self.stage, "done": self.done, "total": self.total, "error": self.error,
                "note": self.note, "ready": self.found is not None,
                "found": self.found if want_found else None, "updates": self.updates[after:], "next": len(self.updates)}


class Jobs:
    def __init__(self, workers=2):
        self.pool = ThreadPoolExecutor(workers, thread_name_prefix="read")
        self.jobs, self.lock = {}, threading.Lock()

    def start(self, data, doc, model, first_statement, first_item, group_prefix):
        with self.lock:
            now = time.time()
            for key in [k for k, j in self.jobs.items() if now - j.made > KEEP_SECONDS]:
                self.jobs.pop(key).stop.set()
            if len(self.jobs) >= MOST_JOBS:
                raise ExtractionError("Too many documents are being read right now. Try again in a few minutes.")
            job = Job()
            self.jobs[job.id] = job
        self.pool.submit(self._run, job, data, doc, model, first_statement, first_item, group_prefix)
        return job

    def get(self, job_id):
        return self.jobs.get(job_id)

    def cancel(self, job_id):
        with self.lock:
            job = self.jobs.pop(job_id, None)
        if job:
            job.stop.set()
        return job is not None

    @staticmethod
    def _run(job, data, doc, model, first_statement, first_item, group_prefix):
        try:
            statements, items, sections, titles = document.read_document(
                data, doc, first_statement, first_item, job.stop.is_set,
                lambda n, total: job.progress("reading", n, total))
            if job.stop.is_set():
                return
            job.progress("grouping", 0, 0)
            groups = document.group_statements(statements, sections, titles, None, group_prefix)
            job.found = {"statements": [s.model_dump() for s in statements], "items": [i.model_dump() for i in items],
                         "groups": [g.model_dump() for g in groups]}
            if model and not document.has_sections(sections, titles) and not job.stop.is_set():
                # The document has no usable chapters. The model takes a while, so its groups arrive later.
                groups = document.group_statements(statements, sections, titles, model, group_prefix + "M")
                job.updates.append({"groups": [g.model_dump() for g in groups],
                                    "assign": {s.id: s.group for s in statements}})
            if model and items:
                job.progress("naming", 0, len(items))
                try:
                    for done, updates in document.improve_names(statements, items, model, job.stop.is_set):
                        job.updates += updates
                        job.progress("naming", done, len(items))
                except requests.RequestException:
                    job.note = "The local model stopped, so some names are rough. Everything else is complete."
            job.stage = "done"
        except ExtractionError as error:
            job.error, job.stage = str(error), "failed"
        except Exception:  # a broken PDF must not take the server down or show internals
            job.error, job.stage = f"{doc} could not be read.", "failed"
            raise
