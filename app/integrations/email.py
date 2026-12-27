"""Email sending behind one small interface (spec section 2).

Development uses the console sender so no mail server is needed.
"""

import logging
import smtplib
from email.message import EmailMessage
from typing import Protocol

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class EmailSender(Protocol):
    """Anything that can deliver a plain-text message."""

    def send(self, to: str, subject: str, body: str) -> None:
        """Deliver one message. Synchronous: callers run it in a background task."""


class ConsoleEmailSender:
    """Print the message instead of sending it."""

    def send(self, to: str, subject: str, body: str) -> None:
        # Bodies contain reset links, which are secrets: never write them to production logs.
        if get_settings().ENV == "prod":
            logger.warning("SMTP is not configured; email '%s' was not sent", subject)
            return
        logger.info("EMAIL to=%s subject=%s\n%s", to, subject, body)


class SmtpEmailSender:
    """Send through an SMTP server with STARTTLS."""

    def send(self, to: str, subject: str, body: str) -> None:
        settings = get_settings()
        message = EmailMessage()
        message["From"] = settings.EMAIL_FROM
        message["To"] = to
        message["Subject"] = subject
        message.set_content(body)
        try:
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as smtp:
                smtp.starttls()
                if settings.SMTP_USER:
                    smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                smtp.send_message(message)
        except (OSError, smtplib.SMTPException):
            # A mail outage must not break the request that triggered the email.
            logger.exception("Could not send email '%s'", subject)


def get_email_sender() -> EmailSender:
    """An empty SMTP_HOST means console email."""
    return SmtpEmailSender() if get_settings().SMTP_HOST else ConsoleEmailSender()
