"""The loan assistant as a web service."""
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Annotated, Any
import jwt
from fastapi import Depends, FastAPI, HTTPException, Path, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.sse import EventSourceResponse, ServerSentEvent
from langgraph.types import Command
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, Field
import loan_records as records
from ch11_04_loan_graph import start
from ch14_03_redact import RULES
from ch17_02_identity import User, may_decide, may_view, read_token
from ch17_04_observability import (
    Observe, log, request_id, run_config, setup_logging, tracer_for)
from ch18_02_locks import Busy
from ch19_02_guard import TooMany
from langsmith.anonymizer import create_anonymizer

clean = create_anonymizer(RULES)   # data minimisation at the door

@dataclass
class Services:
    settings: Any
    policy: Any          # the agentic RAG graph (Chapter 12)
    cases: Any           # the loan graph (Chapter 11)
    locks: Any           # one run per thread (Chapter 18)
    limiter: Any         # requests per user (Chapter 19)
    audit: Any           # who decided what (Chapter 19)
    trace_client: Any = None
    checks: list = field(default_factory=list)   # readiness
    closers: list = field(default_factory=list)  # shutdown

class Question(BaseModel):
    text: str = Field(min_length=3, max_length=500)
    conversation_id: str = Field(pattern=r"^[A-Za-z0-9-]{1,40}$")

class Review(BaseModel):
    message: str = Field(default="", max_length=500)

class Decision(BaseModel):
    approved: bool

ApplicationId = Annotated[str, Path(pattern=r"^APP-\d{4}-\d{3}$")]

def create_app(services):
    bearer = HTTPBearer(auto_error=False)

    def current_user(
            sent: HTTPAuthorizationCredentials = Depends(bearer)):
        try:
            if sent is None:
                raise jwt.InvalidTokenError("no token")
            user = read_token(sent.credentials, services.settings)
        except jwt.PyJWTError:
            raise HTTPException(
                401, "Sign in again",
                headers={"WWW-Authenticate": "Bearer"})
        try:
            services.limiter.spend(user.id)
        except TooMany as limit:
            raise HTTPException(
                429, "Too many requests",
                headers={"Retry-After": str(limit.seconds)})
        return user

    Caller = Annotated[User, Depends(current_user)]

    def visible(application_id: ApplicationId, user: Caller):
        if not may_view(user, application_id):
            # 404, so nobody can test which IDs exist
            raise HTTPException(404, "No such application")
        return application_id

    Visible = Annotated[str, Depends(visible)]

    def held(thread_id):
        try:
            with services.locks.hold(thread_id):
                yield thread_id
        except Busy:
            raise HTTPException(409, "Still working on your last one")

    def conversation(question: Question, user: Caller):
        yield from held(f"{user.id}:{question.conversation_id}")

    def case(application_id: Visible):
        yield from held(application_id)

    def config(thread_id, user, name):
        callbacks = tracer_for(services.settings,
                               services.trace_client)
        return run_config(thread_id, user, name, callbacks)

    @asynccontextmanager
    async def lifespan(app):
        setup_logging()
        yield
        for callback in tracer_for(services.settings,
                                   services.trace_client):
            callback.client.flush()    # do not lose last traces
        for close in services.closers:
            close()

    app = FastAPI(title="Loan Assistant", version="1.7.0",
                  lifespan=lifespan)
    app.add_middleware(Observe)

    @app.get("/healthz")            # is the process alive?
    def healthz():
        return {"status": "ok"}

    @app.get("/readyz")             # can it serve requests?
    def readyz():
        try:
            for check in services.checks:
                check()
        except Exception:
            log.exception("not ready")
            raise HTTPException(503, "not ready")
        return {"status": "ready"}

    @app.get("/metrics", include_in_schema=False)  # keep private
    def metrics():
        return Response(generate_latest(),
                        media_type=CONTENT_TYPE_LATEST)

    @app.post("/v1/questions")
    def ask(question: Question, user: Caller,
            thread: str = Depends(conversation)):
        result = services.policy.invoke(
            {"question": clean(question.text)},
            config(thread, user, "policy_question"))
        return {"answer": result["answer"],
                "sources": result["sources"]}

    @app.post("/v1/questions/stream",
              response_class=EventSourceResponse)
    def ask_stream(question: Question, user: Caller,
                   thread: str = Depends(conversation)):
        settings = config(thread, user, "policy_question")
        rid = request_id.get()
        try:
            for step in services.policy.stream(
                    {"question": clean(question.text)}, settings,
                    stream_mode="updates"):
                for node, update in step.items():
                    yield ServerSentEvent(
                        event="progress", data={"step": node})
                    if "answer" in (update or {}):
                        yield ServerSentEvent(event="answer", data={
                            "answer": update["answer"],
                            "sources": update["sources"]})
        except Exception:
            log.exception("stream failed")
            yield ServerSentEvent(
                event="error", data={"request_id": rid})

    @app.get("/v1/applications/{application_id}")
    def status(application_id: Visible, user: Caller):
        state, note = records.get_status(application_id)
        if user.role == "customer" and state == "REFERRED":
            note = "A loan officer will contact you."
        return {"status": state, "note": note}

    @app.post("/v1/applications/{application_id}/review")
    def review(body: Review, user: Caller,
               application_id: str = Depends(case)):
        result = start(
            services.cases.with_config(
                config(application_id, user, "loan_review")),
            application_id, clean(body.message))
        if result.get("__interrupt__"):
            return {"status": "WAITING"}
        return {"status": result["status"]}

    @app.post("/v1/applications/{application_id}/decision")
    def decision(body: Decision, user: Caller,
                 application_id: str = Depends(case)):
        if not may_decide(user):
            raise HTTPException(403, "Managers only")
        settings = config(application_id, user, "loan_decision")
        if not services.cases.get_state(settings).interrupts:
            raise HTTPException(409, "Nothing is waiting")
        word = "approve" if body.approved else "reject"
        services.audit.add(user.id, f"loan.{word}", application_id,
                           request_id.get())   # written first
        done = services.cases.invoke(Command(resume={
            "approved": body.approved, "approver": user.id}),
            settings)
        services.audit.add("system", f"loan.{done['status']}",
                           application_id, request_id.get())
        return {"status": done["status"]}

    return app
