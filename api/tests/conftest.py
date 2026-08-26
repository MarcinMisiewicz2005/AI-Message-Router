import socket
from collections.abc import Iterator
from email import message_from_bytes, policy
from email.message import EmailMessage
from typing import Any, cast

import pytest
from aiosmtpd.controller import Controller
from pydantic_ai import ModelMessage, ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from app.config import Settings
from app.mailer import Mailer


class Inbox:
    """Throwaway SMTP server handler collecting everything the mailer delivers."""

    def __init__(self) -> None:
        self.raw: list[bytes] = []
        self.port = 0

    async def handle_DATA(self, server: Any, session: Any, envelope: Any) -> str:
        self.raw.append(envelope.content)
        return "250 Message accepted"

    @property
    def messages(self) -> list[EmailMessage]:
        return [
            cast(EmailMessage, message_from_bytes(item, policy=policy.default))
            for item in self.raw
        ]


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture
def inbox() -> Iterator[Inbox]:
    """Local SMTP sink on a free port — MailHog is not required for unit tests."""
    handler = Inbox()
    handler.port = _free_port()
    controller = Controller(handler, hostname="127.0.0.1", port=handler.port)
    controller.start()
    try:
        yield handler
    finally:
        controller.stop()


@pytest.fixture
def settings(inbox: Inbox) -> Settings:
    return Settings(
        smtp_host="127.0.0.1",
        smtp_port=inbox.port,
        mail_from="router@example.com",
        agent_timeout_seconds=30,
        max_concurrent_runs=2,
    )


@pytest.fixture
def mailer(settings: Settings) -> Mailer:
    return Mailer(settings)


def tool_call(
    department: str, subject: str = "Temat", summary: str = "Streszczenie"
) -> ModelResponse:
    """One send_email tool call, as Ollama would return it."""
    return ModelResponse(
        parts=[
            ToolCallPart(
                "send_email",
                {"department": department, "subject": subject, "summary": summary},
            )
        ]
    )


def text(content: str = "Przekazano do działu.") -> ModelResponse:
    return ModelResponse(parts=[TextPart(content)])


def scripted_model(*responses: ModelResponse) -> FunctionModel:
    """Replay a fixed sequence of model responses, repeating the last one afterwards."""
    if not responses:
        raise ValueError("at least one response is required")

    remaining = list(responses)

    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        return remaining.pop(0) if len(remaining) > 1 else remaining[0]

    return FunctionModel(respond)
