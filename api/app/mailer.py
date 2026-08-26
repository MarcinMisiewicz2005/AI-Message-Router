import logging
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

import aiosmtplib

from .config import Settings
from .text import header_address, header_safe, mask_email

logger = logging.getLogger(__name__)


class Mailer:
    """Async SMTP client for the local catch-all mail server."""

    def __init__(self, settings: Settings) -> None:
        self._host = settings.smtp_host
        self._port = settings.smtp_port
        self._sender = header_address(settings.mail_from)

    def _build(self, *, to: str, subject: str, body: str, reply_to: str) -> EmailMessage:
        message = EmailMessage()
        message["From"] = self._sender
        message["To"] = header_address(to)
        message["Reply-To"] = header_address(reply_to)
        message["Subject"] = header_safe(subject)
        message["Date"] = formatdate(localtime=True)
        message["Message-ID"] = make_msgid(domain=self._sender.rpartition("@")[2])
        # RFC 3834: mark machine-generated mail so departments' auto-replies cannot loop.
        message["Auto-Submitted"] = "auto-generated"
        message.set_content(body)
        return message

    async def send(self, *, to: str, subject: str, body: str, reply_to: str) -> None:
        await aiosmtplib.send(
            self._build(to=to, subject=subject, body=body, reply_to=reply_to),
            hostname=self._host,
            port=self._port,
            start_tls=False,  # MailHog on the compose network, no TLS
            timeout=15,
        )
        logger.info("mail delivered to=%s reply_to=%s", to, mask_email(reply_to))
