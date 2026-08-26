"""Request/response contracts. Unknown fields on the request are rejected."""

from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, ConfigDict, EmailStr, Field, StringConstraints

from .config import MAX_MESSAGE_CHARS
from .departments import Department
from .text import sanitize_message


def _normalise(value: Any) -> Any:
    return sanitize_message(value) if isinstance(value, str) else value


# Normalising before the length check rejects payloads that carry no readable text,
# e.g. whitespace or control characters only.
MessageText = Annotated[
    str,
    BeforeValidator(_normalise),
    StringConstraints(min_length=3, max_length=MAX_MESSAGE_CHARS),
]


class RoutingRequest(BaseModel):
    # Unknown fields are an error: silently ignoring e.g. a client-supplied "department"
    # would hide the fact that only the agent decides the routing.
    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(
        description="Sender address, used as the Reply-To header of the forwarded e-mail.",
        examples=["jan.nowak@example.com"],
    )
    message: MessageText = Field(
        description="Free-form request in any language.",
        examples=["Nie działa mi komputer, nie mogę się zalogować od rana."],
    )


class RoutingResponse(BaseModel):
    """Mirrors the mail that was actually sent, not a paraphrase of the model output."""

    department: Department = Field(description="Department chosen by the agent.")
    recipient: EmailStr = Field(description="Mailbox the e-mail was delivered to.")
    reply_to: EmailStr = Field(description="Reply-To header of the delivered e-mail.")
    subject: str
    summary: str = Field(description="Summary written by the agent.")
    duration_ms: int = Field(description="Total agent run time, including LLM inference.")


class DepartmentInfo(BaseModel):
    department: Department
    address: EmailStr
    description: str


class HealthResponse(BaseModel):
    status: str
    model: str
    ollama: str


class ErrorResponse(BaseModel):
    detail: str
