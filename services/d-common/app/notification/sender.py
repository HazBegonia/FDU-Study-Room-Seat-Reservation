import smtplib
from email.message import EmailMessage
from typing import Protocol

from app.shared.config import Settings, get_settings


class NotificationSender(Protocol):
    channel: str

    def send(self, recipient: str, subject: str, body: str) -> None: ...


class ConsoleSender:
    channel = "console"

    def send(self, recipient: str, subject: str, body: str) -> None:
        print(f"[notification] to={recipient} subject={subject} body={body}")


class SmtpSender:
    channel = "email"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def send(self, recipient: str, subject: str, body: str) -> None:
        message = EmailMessage()
        message["From"] = self.settings.smtp_from
        message["To"] = recipient
        message["Subject"] = subject
        message.set_content(body)
        with smtplib.SMTP(self.settings.smtp_host, self.settings.smtp_port, timeout=10) as server:
            if self.settings.smtp_use_tls:
                server.starttls()
            if self.settings.smtp_username:
                server.login(self.settings.smtp_username, self.settings.smtp_password)
            server.send_message(message)


def get_sender() -> NotificationSender:
    settings = get_settings()
    if settings.notification_channel == "email":
        return SmtpSender(settings)
    return ConsoleSender()
