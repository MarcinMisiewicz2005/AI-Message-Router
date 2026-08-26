"""HTTP API: POST /api/v1/messages routes a request; docs live at /api/v1/docs."""

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic_ai.models import Model

from .agent import RoutingError, build_model, route_message
from .config import Settings, get_settings
from .departments import DESCRIPTIONS, Department
from .mailer import Mailer
from .schemas import (
    DepartmentInfo,
    ErrorResponse,
    HealthResponse,
    RoutingRequest,
    RoutingResponse,
)

logger = logging.getLogger(__name__)

# The body is buffered before validation runs, so its size is capped up front. Requests
# that do not declare a length cannot be capped and are refused.
MAX_BODY_BYTES = 64 * 1024
BODY_METHODS = frozenset({"POST", "PUT", "PATCH"})

DESCRIPTION = """\
Inteligentny router wiadomości. Endpoint `/api/v1/messages` przekazuje treść zgłoszenia
do agenta AI (Ollama, lokalnie), a ten samodzielnie klasyfikuje sprawę i wywołuje
narzędzie `send_email`, które wysyła wiadomość do skrzynki właściwego działu
z nagłówkiem `Reply-To` ustawionym na adres nadawcy.
"""

router = APIRouter(prefix="/api/v1")


def settings_dep(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


@router.post(
    "/messages",
    response_model=RoutingResponse,
    status_code=status.HTTP_200_OK,
    summary="Sklasyfikuj wiadomość i przekaż ją do właściwego działu",
    responses={
        411: {"model": ErrorResponse, "description": "Missing Content-Length header"},
        413: {"model": ErrorResponse, "description": "Request body too large"},
        502: {"model": ErrorResponse, "description": "Agent or SMTP failure"},
        503: {"model": ErrorResponse, "description": "Too many requests in flight"},
        504: {"model": ErrorResponse, "description": "Agent run timed out"},
    },
)
async def create_message(
    payload: RoutingRequest,
    request: Request,
    settings: Annotated[Settings, Depends(settings_dep)],
) -> RoutingResponse:
    limiter: asyncio.Semaphore = request.app.state.limiter
    # locked() is true when every slot is taken — reject instead of waiting on Ollama.
    if limiter.locked():
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Too many requests in flight, retry shortly.",
            headers={"Retry-After": "5"},
        )

    async with limiter:
        try:
            result = await route_message(
                sender=str(payload.email),
                message=payload.message,
                model=request.app.state.model,
                mailer=request.app.state.mailer,
                settings=settings,
            )
        except TimeoutError:
            raise HTTPException(
                status.HTTP_504_GATEWAY_TIMEOUT,
                detail=f"Agent did not finish within {settings.agent_timeout_seconds:.0f}s.",
            ) from None
        except RoutingError as exc:
            # The cause can name internal hosts or library internals, so it goes to the
            # log while the client gets a stable, generic message.
            logger.exception("routing failed")
            raise HTTPException(
                status.HTTP_502_BAD_GATEWAY,
                detail="The message could not be classified and delivered.",
            ) from exc

    return RoutingResponse(
        department=result.dispatch.department,
        recipient=result.dispatch.recipient,
        reply_to=result.dispatch.reply_to,
        subject=result.dispatch.subject,
        summary=result.dispatch.summary,
        duration_ms=result.duration_ms,
    )


@router.get(
    "/departments",
    response_model=list[DepartmentInfo],
    summary="Lista działów dostępnych dla agenta",
)
async def list_departments() -> list[DepartmentInfo]:
    return [
        DepartmentInfo(
            department=department,
            address=department.address,
            description=DESCRIPTIONS[department],
        )
        for department in Department
    ]


@router.get("/health", response_model=HealthResponse, summary="Liveness probe")
async def health(settings: Annotated[Settings, Depends(settings_dep)]) -> HealthResponse:
    """Used by the Docker healthcheck; does not call Ollama."""
    return HealthResponse(
        status="ok", model=settings.ollama_model, ollama=settings.ollama_base_url
    )


def _configure_logging(settings: Settings) -> None:
    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
    )
    # The HTTP client logs one line per LLM round trip, including the full URL.
    for client_logger in ("httpx", "httpx2", "httpcore", "httpcore2"):
        logging.getLogger(client_logger).setLevel(logging.WARNING)


def create_app(
    *,
    settings: Settings | None = None,
    model: Model | None = None,
    mailer: Mailer | None = None,
) -> FastAPI:
    """Build the application. The overrides exist so tests can run without Ollama or SMTP."""
    resolved = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        _configure_logging(resolved)
        app.state.settings = resolved
        app.state.mailer = Mailer(resolved) if mailer is None else mailer
        app.state.model = build_model(resolved) if model is None else model
        app.state.limiter = asyncio.Semaphore(resolved.max_concurrent_runs)
        yield

    app = FastAPI(
        title="AI Message Router",
        description=DESCRIPTION,
        version="1.0.0",
        lifespan=lifespan,
        docs_url="/api/v1/docs",
        openapi_url="/api/v1/openapi.json",
        redoc_url=None,  # single docs UI at /api/v1/docs
    )
    app.include_router(router)

    @app.middleware("http")
    async def enforce_body_limit(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        # Cap size from Content-Length before Starlette buffers the body.
        if request.method in BODY_METHODS:
            declared = request.headers.get("content-length")
            if declared is None or not declared.isdigit():
                return JSONResponse(
                    {"detail": "A Content-Length header is required."},
                    status_code=status.HTTP_411_LENGTH_REQUIRED,
                )
            if int(declared) > MAX_BODY_BYTES:
                return JSONResponse(
                    {"detail": f"Request body exceeds {MAX_BODY_BYTES} bytes."},
                    status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                )
        return await call_next(request)

    @app.get("/", include_in_schema=False)
    async def root() -> RedirectResponse:
        return RedirectResponse("/api/v1/docs")

    return app


app = create_app()  # uvicorn app.main:app — tests call create_app(...) with fakes
