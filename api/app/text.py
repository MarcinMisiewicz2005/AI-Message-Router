"""Sanitise untrusted text for prompts, MIME headers and application logs."""

import re

_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_EXTRA_BLANK_LINES = re.compile(r"\n{3,}")
_SINGLE_ADDRESS = re.compile(r"[^\s@<>,;:\"]+@[^\s@<>,;:\"]+\.[^\s@<>,;:\"]+")


def header_safe(value: str) -> str:
    """Return a single-line, control-character-free value usable as a MIME header.

    Folding newlines out of the value is what stops header injection - both the sender
    address and the model-generated subject end up in headers.
    """
    return " ".join(_CONTROL_CHARS.sub("", value).split())


def header_address(value: str) -> str:
    """Return a validated single-address header value.

    Recipient and Reply-To are functional requirements, so anything that does not parse
    as exactly one address is refused instead of being silently patched up.
    """
    address = header_safe(value)
    if not _SINGLE_ADDRESS.fullmatch(address):
        raise ValueError(f"not a single e-mail address: {value!r}")
    return address


def sanitize_message(value: str) -> str:
    """Normalise untrusted user text before it is embedded in a prompt or an e-mail body."""
    text = value.replace("\r\n", "\n").replace("\r", "\n")
    text = _CONTROL_CHARS.sub("", text)
    return _EXTRA_BLANK_LINES.sub("\n\n", text).strip()


def mask_email(value: str) -> str:
    """Reduce an address to a form that is safe to keep in application logs."""
    local, separator, domain = value.partition("@")
    if not separator:
        return "***"
    return f"{local[:1]}{'*' * max(len(local) - 1, 1)}@{domain}"
