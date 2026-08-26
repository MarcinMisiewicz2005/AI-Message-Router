import pytest
from conftest import Inbox

from app.mailer import Mailer


async def test_subject_injection_is_folded_into_one_header(
    inbox: Inbox, mailer: Mailer
) -> None:
    await mailer.send(
        to="it@example.com",
        subject="Awaria\r\nBcc: attacker@evil.com",
        body="treść zgłoszenia",
        reply_to="jan.nowak@example.com",
    )

    [message] = inbox.messages
    assert message.get_all("Bcc") is None
    assert message["Subject"] == "Awaria Bcc: attacker@evil.com"
    assert message["To"] == "it@example.com"
    assert message["Reply-To"] == "jan.nowak@example.com"


@pytest.mark.parametrize(
    "reply_to",
    [
        "jan.nowak@example.com\r\nBcc: attacker@evil.com",
        "jan.nowak@example.com, attacker@evil.com",
        "Jan <jan.nowak@example.com>",
        "nonsense",
    ],
)
async def test_broken_reply_to_is_refused(
    inbox: Inbox, mailer: Mailer, reply_to: str
) -> None:
    """Reply-To is a hard requirement, so a mangled address must stop the delivery."""
    with pytest.raises(ValueError, match="single e-mail address"):
        await mailer.send(
            to="it@example.com", subject="Awaria", body="treść", reply_to=reply_to
        )

    assert inbox.messages == []


async def test_message_carries_the_expected_envelope(inbox: Inbox, mailer: Mailer) -> None:
    await mailer.send(
        to="kadry@example.com",
        subject="Urlop",
        body="Wniosek o urlop.",
        reply_to="anna.kowalska@example.com",
    )

    [message] = inbox.messages
    assert message["From"] == "router@example.com"
    assert message["Date"]
    assert message["Message-ID"]
    # RFC 3834 marker keeps department auto-replies from looping back into the router.
    assert message["Auto-Submitted"] == "auto-generated"
    assert message.get_content_type() == "text/plain"
    assert "Wniosek o urlop." in message.get_content()
