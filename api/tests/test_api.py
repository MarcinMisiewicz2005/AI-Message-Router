import asyncio
import json
from collections.abc import Iterator

import httpx2 as httpx
import pytest
from conftest import Inbox, scripted_model, text, tool_call
from fastapi.testclient import TestClient
from pydantic_ai import ModelMessage, ModelResponse
from pydantic_ai.models.function import AgentInfo, FunctionModel

from app.config import Settings
from app.mailer import Mailer
from app.main import create_app

PAYLOAD = {"email": "jan.nowak@example.com", "message": "Nie działa mi komputer."}


@pytest.fixture
def client(settings: Settings, mailer: Mailer) -> Iterator[TestClient]:
    app = create_app(
        settings=settings, model=scripted_model(tool_call("help-desk"), text()), mailer=mailer
    )
    # The context manager is what runs the lifespan, i.e. what populates app.state.
    with TestClient(app) as client:
        yield client


def test_message_is_routed_and_reported(client: TestClient, inbox: Inbox) -> None:
    response = client.post("/api/v1/messages", json=PAYLOAD)

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {
        "department",
        "recipient",
        "reply_to",
        "subject",
        "summary",
        "duration_ms",
    }
    assert body["department"] == "help-desk"
    assert body["recipient"] == "help-desk@example.com"
    assert body["reply_to"] == PAYLOAD["email"]
    assert len(inbox.messages) == 1


@pytest.mark.parametrize(
    "payload",
    [
        {"email": "not-an-email", "message": "Nie działa komputer."},
        {"email": "jan.nowak@example.com", "message": "x"},
        {"email": "jan.nowak@example.com", "message": "   \n\t  "},
        {"email": "jan.nowak@example.com", "message": "\x01\x02\x03"},
        {"email": "jan.nowak@example.com", "message": "y" * 4001},
        {"message": "Brak adresu nadawcy."},
        {"email": "jan.nowak@example.com", "message": "Awaria", "department": "it"},
    ],
)
def test_invalid_payloads_are_rejected(
    client: TestClient, inbox: Inbox, payload: dict[str, str]
) -> None:
    assert client.post("/api/v1/messages", json=payload).status_code == 422
    assert inbox.messages == []


def test_model_failure_maps_to_502(settings: Settings, mailer: Mailer, inbox: Inbox) -> None:
    def broken(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        raise RuntimeError("ollama unreachable")

    app = create_app(settings=settings, model=FunctionModel(broken), mailer=mailer)
    with TestClient(app) as client:
        response = client.post("/api/v1/messages", json=PAYLOAD)

    assert response.status_code == 502
    # The cause belongs in the log, not in the response body.
    assert "ollama unreachable" not in response.text
    assert inbox.messages == []


def test_slow_agent_maps_to_504(settings: Settings, mailer: Mailer) -> None:
    async def slow(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        await asyncio.sleep(1)
        return text()

    impatient = settings.model_copy(update={"agent_timeout_seconds": 0.05})
    app = create_app(settings=impatient, model=FunctionModel(slow), mailer=mailer)

    with TestClient(app) as client:
        assert client.post("/api/v1/messages", json=PAYLOAD).status_code == 504


async def test_excess_concurrency_is_shed(settings: Settings, mailer: Mailer) -> None:
    async def slow_tool_call(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        await asyncio.sleep(0.2)
        return tool_call("help-desk") if len(messages) == 1 else text()

    single_slot = settings.model_copy(update={"max_concurrent_runs": 1})
    app = create_app(settings=single_slot, model=FunctionModel(slow_tool_call), mailer=mailer)

    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://router") as client:
            first = asyncio.create_task(client.post("/api/v1/messages", json=PAYLOAD))
            await asyncio.sleep(0.05)
            rejected = await client.post("/api/v1/messages", json=PAYLOAD)
            accepted = await first

    assert accepted.status_code == 200
    assert rejected.status_code == 503
    assert rejected.headers["Retry-After"] == "5"


def test_oversized_body_is_rejected_before_validation(
    client: TestClient, inbox: Inbox
) -> None:
    response = client.post(
        "/api/v1/messages",
        json={"email": "jan.nowak@example.com", "message": "x" * 100_000},
    )

    assert response.status_code == 413
    assert inbox.messages == []


def test_body_of_undeclared_length_is_rejected(client: TestClient, inbox: Inbox) -> None:
    """A streamed body cannot be capped up front, so it never reaches the handler."""

    def streamed() -> Iterator[bytes]:
        yield json.dumps(PAYLOAD).encode()

    response = client.post(
        "/api/v1/messages",
        content=streamed(),
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 411
    assert inbox.messages == []


def test_documentation_is_published_under_api_v1(client: TestClient) -> None:
    assert client.get("/api/v1/docs").status_code == 200

    schema = client.get("/api/v1/openapi.json").json()
    assert "/api/v1/messages" in schema["paths"]
    assert client.get("/", follow_redirects=False).headers["location"] == "/api/v1/docs"


def test_departments_endpoint_lists_every_mailbox(client: TestClient) -> None:
    body = client.get("/api/v1/departments").json()

    assert [item["address"] for item in body] == [
        "human-resources@example.com",
        "kadry@example.com",
        "help-desk@example.com",
        "it@example.com",
        "other@example.com",
    ]


def test_health_reports_the_configured_model(client: TestClient, settings: Settings) -> None:
    body = client.get("/api/v1/health").json()

    assert body["status"] == "ok"
    assert body["model"] == settings.ollama_model
