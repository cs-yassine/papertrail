"""The demo API. ``create_app`` takes its answerer and paper source, so tests inject fakes;
``app_from_settings`` builds the real wiring (``make run-api``).

Errors always have the shape ``{"error": {"kind", "message", "request_id"}}``: never a stack
trace. A refusal is a normal 200 answer with ``confidence="refused"``, not an error.

``POST /ask`` answers with JSON, or with server-sent events when the client accepts
``text/event-stream`` (api/stream.py). A bad request is refused before either starts.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping, Sequence
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from neo4j import AsyncDriver, AsyncGraphDatabase
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from starlette.exceptions import HTTPException as StarletteHTTPException

from papertrail import catalog
from papertrail.api.answerers import (
    AnswerFailed,
    DemoAnswerer,
    FakeDemoAnswerer,
    LiveDemoAnswerer,
    LoggedAnswerer,
    respond,
)
from papertrail.api.papers import GraphPapers, PaperSource
from papertrail.api.schemas import (
    AskRequest,
    AskResponse,
    ErrorBody,
    ErrorDetail,
    Health,
    PaperResponse,
)
from papertrail.api.stream import EVENT_STREAM, answer_events
from papertrail.config import Settings, get_settings
from papertrail.domain.failures import QuotaExhaustedError
from papertrail.observability.tracing import OFF, Tracing, tracing_from_settings

log = logging.getLogger(__name__)


class ApiError(Exception):
    def __init__(self, status: int, kind: str, message: str) -> None:
        super().__init__(message)
        self.status, self.kind, self.message = status, kind, message


def ask_error(exc: Exception) -> ApiError:
    """What the reader is told when answering fails. The cause is logged, never sent."""
    if isinstance(exc, QuotaExhaustedError):
        message = "The free model quota is used up. Try again later."
        return ApiError(503, "quota_exhausted", message)
    if isinstance(exc, AnswerFailed):
        return ApiError(503, "answer_failed", "No answer could be produced. Try again.")
    return ApiError(500, "internal", "Something went wrong on the server.")


def _request_id(request: Request) -> str:
    rid: str = getattr(request.state, "request_id", "") or uuid.uuid4().hex
    return rid


def _error(request: Request, status: int, kind: str, message: str) -> JSONResponse:
    rid = _request_id(request)
    body = ErrorBody(error=ErrorDetail(kind=kind, message=message, request_id=rid))
    return JSONResponse(body.model_dump(), status_code=status, headers={"X-Request-ID": rid})


def create_app(
    settings: Settings,
    answerer: DemoAnswerer,
    papers: PaperSource,
    positions: Mapping[str, tuple[str, str]],
    lifespan: Callable[[FastAPI], AsyncIterator[None]] | None = None,
    opt_in: Sequence[DemoAnswerer] = (),
    tracing: Tracing = OFF,
) -> FastAPI:
    """``answerer`` is the default engine; ``opt_in`` ones answer only when asked for by name."""
    engines = {a.kind: a for a in (answerer, *opt_in)}
    limiter = Limiter(key_func=get_remote_address)
    app = FastAPI(
        title="PaperTrail demo API",
        lifespan=asynccontextmanager(lifespan) if lifespan else None,
    )
    app.state.limiter = limiter
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.api_cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
        expose_headers=["X-Request-ID"],
    )

    @app.middleware("http")
    async def request_id(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request.state.request_id = uuid.uuid4().hex
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    @app.exception_handler(ApiError)
    async def api_error(request: Request, exc: ApiError) -> JSONResponse:
        return _error(request, exc.status, exc.kind, exc.message)

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError) -> JSONResponse:
        return _error(request, 422, "invalid_request", "The request body is not valid.")

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        return _error(request, exc.status_code, "http_error", str(exc.detail))

    @app.exception_handler(RateLimitExceeded)
    async def rate_limited(request: Request, exc: RateLimitExceeded) -> JSONResponse:
        return _error(request, 429, "rate_limited", "Too many questions. Wait a minute.")

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception) -> JSONResponse:
        log.exception("unhandled error, request_id=%s", _request_id(request))
        err = ask_error(exc)
        return _error(request, err.status, err.kind, err.message)

    @app.get("/health")
    async def health() -> Health:
        return Health(
            answerer=answerer.kind,
            engines=list(engines),
            fixture_answers=answerer.kind == "fake",
        )

    @app.post(
        "/ask",
        response_model=AskResponse,
        responses={
            200: {"content": {EVENT_STREAM: {}}},
            422: {"model": ErrorBody},
            503: {"model": ErrorBody},
        },
    )
    @limiter.limit(settings.api_ask_rate_limit)
    async def ask(request: Request, body: AskRequest) -> AskResponse | StreamingResponse:
        question = body.question.strip()
        if not question:
            raise ApiError(422, "invalid_request", "Ask a question.")
        if len(question) > settings.api_max_question_chars:
            raise ApiError(
                422,
                "question_too_long",
                f"Keep the question under {settings.api_max_question_chars} characters.",
            )
        engine = engines.get(body.engine or answerer.kind)
        if engine is None:
            raise ApiError(422, "engine_unavailable", "This server does not run that engine.")
        rid = _request_id(request)
        if EVENT_STREAM in request.headers.get("accept", ""):

            def failed(exc: Exception) -> ErrorBody:
                log.error("stream failed, request_id=%s", rid, exc_info=exc)
                err = ask_error(exc)
                return ErrorBody(
                    error=ErrorDetail(kind=err.kind, message=err.message, request_id=rid)
                )

            events = answer_events(
                lambda on_stage: respond(engine, question, rid, positions, on_stage, tracing),
                failed,
                request.is_disconnected,
                settings.api_stream_tick_s,
            )
            return StreamingResponse(
                events, media_type=EVENT_STREAM, headers={"Cache-Control": "no-cache"}
            )
        try:
            return await respond(engine, question, rid, positions, tracing=tracing)
        except (QuotaExhaustedError, AnswerFailed) as exc:
            raise ask_error(exc) from exc

    @app.get("/papers/{arxiv_id}", responses={404: {"model": ErrorBody}})
    async def paper(arxiv_id: str) -> PaperResponse:
        found = await papers.paper(arxiv_id)
        if found is None:
            raise ApiError(404, "not_found", f"No paper {arxiv_id} in this corpus.")
        return found

    return app


def app_from_settings() -> FastAPI:
    """``uvicorn --factory papertrail.api.app:app_from_settings``."""
    s = get_settings()
    topics = catalog.load_topics(s.topics_path)
    positions = {t: d.positions for t, d in topics.items()}
    driver = AsyncGraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    # Fixture answers are not worth a trace.
    tracing = OFF if s.demo_answerer == "fake" else tracing_from_settings(s)
    engines: list[DemoAnswerer] = (
        [FakeDemoAnswerer(s.demo_fake_fixture, s.demo_fake_stage_s)]
        if s.demo_answerer == "fake"
        else _live(s, driver, positions, tracing)
    )

    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        yield
        await driver.close()
        await asyncio.to_thread(tracing.close)

    return create_app(
        s,
        engines[0],
        GraphPapers(driver, s.neo4j_database),
        positions,
        lifespan=lifespan,
        opt_in=engines[1:],
        tracing=tracing,
    )


def _live(
    s: Settings,
    driver: AsyncDriver,
    positions: Mapping[str, tuple[str, str]],
    tracing: Tracing,
) -> list[DemoAnswerer]:
    """Both engines over one runtime, the default (``DEMO_ANSWERER``) first."""
    import dataclasses

    from papertrail.agent.answerer import build_agent
    from papertrail.agent.nodes.deps import AgentDeps
    from papertrail.agent.repo import SqliteQueryRepo
    from papertrail.answer.answerers import V05Answerer, answer_budget
    from papertrail.llm.callbacks import ListRecorder, LoggingRecorder, TeeRecorder
    from papertrail.llm.router import default_runtime
    from papertrail.retrieval.hybrid import retriever_from_settings

    calls = ListRecorder()
    runtime = dataclasses.replace(
        default_runtime(), recorder=TeeRecorder((LoggingRecorder(), calls, tracing))
    )
    retriever = retriever_from_settings(s, driver, runtime)
    topics = catalog.load_topics(s.topics_path)
    agent = build_agent(s, AgentDeps(runtime, retriever, topics), calls, strict=False)
    budget = answer_budget(
        s.answer_max_input_tokens,
        s.answer_max_output_tokens,
        s.answer_max_llm_calls,
        s.answer_max_cost_usd,
    )
    v05 = V05Answerer(
        retriever,
        topics,
        runtime=runtime,
        calls=calls,
        budget=budget,
    )
    logged = LoggedAnswerer(v05, SqliteQueryRepo(s.sqlite_path), calls, positions)
    lock = asyncio.Lock()  # one recorder, so one question at a time across both engines
    engines: list[DemoAnswerer] = [
        LiveDemoAnswerer(logged, calls, "v05", lock),
        LiveDemoAnswerer(agent, calls, "agent", lock),
    ]
    return sorted(engines, key=lambda e: e.kind != s.demo_answerer)
