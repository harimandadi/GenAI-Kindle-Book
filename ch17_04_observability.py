"""Request IDs, JSON logs, metrics and trace settings."""
import json
import logging
import re
import time
import uuid
from contextvars import ContextVar
from langchain_core.tracers.langchain import LangChainTracer
from prometheus_client import Counter, Histogram
from ch14_03_redact import safe_client

request_id = ContextVar("request_id", default="-")
GOOD_ID = re.compile(rb"[A-Za-z0-9-]{8,64}")
REQUESTS = Counter("loan_requests_total", "HTTP requests",
                   ["route", "status"])
SECONDS = Histogram("loan_request_seconds", "Request time",
                    ["route"])
log = logging.getLogger("loan")

class JsonLines(logging.Formatter):
    def format(self, record):
        line = {"level": record.levelname, "msg": record.getMessage(),
                "request_id": request_id.get(),
                **getattr(record, "fields", {})}
        if record.exc_info:     # the type only: no customer data
            line["error"] = record.exc_info[0].__name__
        return json.dumps(line)

def setup_logging():
    handler = logging.StreamHandler()
    handler.setFormatter(JsonLines())
    log.handlers, log.propagate = [handler], False
    log.setLevel(logging.INFO)

class Observe:
    """ASGI middleware: one ID, one log line, two metrics."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        given = dict(scope["headers"]).get(b"x-request-id", b"")
        rid = (given.decode() if GOOD_ID.fullmatch(given)
               else uuid.uuid4().hex)
        request_id.set(rid)
        started, status = time.perf_counter(), [500]

        async def reply(message):
            if message["type"] == "http.response.start":
                status[0] = message["status"]
                message["headers"] = [
                    *message.get("headers", []),
                    (b"x-request-id", rid.encode()),
                    (b"x-content-type-options", b"nosniff")]
            await send(message)

        try:
            await self.app(scope, receive, reply)
        finally:
            route = getattr(scope.get("route"), "path", "unmatched")
            seconds = time.perf_counter() - started
            REQUESTS.labels(route, status[0]).inc()
            SECONDS.labels(route).observe(seconds)
            log.info("request", extra={"fields": {
                "route": route, "status": status[0],
                "ms": round(seconds * 1000)}})

def tracer_for(settings, client=None):
    """One redacting tracer, or none when tracing is off."""
    if not settings.tracing:
        return []
    return [LangChainTracer(client=client or safe_client(),
                            project_name=settings.project)]

def run_config(thread_id, user, run_name, callbacks):
    return {
        "configurable": {"thread_id": thread_id},
        "callbacks": callbacks,
        "run_name": run_name,
        "tags": ["api", user.role],
        "metadata": {"thread_id": thread_id, "user_id": user.id,
                     "request_id": request_id.get(),
                     "app_version": "1.7.0"},
    }
