"""Optional SMTP delivery for password reset; local Docker uses Mailpit."""
from email.message import EmailMessage
import smtplib
import ssl
from urllib.parse import quote

from app.config import settings


def send_password_reset(email: str, token: str) -> None:
    if not settings.smtp_host:
        raise RuntimeError("SMTP is not configured")
    # The fragment keeps the token out of normal web request logs and referrers.
    link = f"{settings.frontend_url.rstrip('/')}/#reset-password={quote(token, safe='')}"
    message = EmailMessage()
    message["Subject"] = "Reset your FlowForge password"
    message["From"] = settings.smtp_sender
    message["To"] = email
    message.set_content(
        "A password reset was requested for your FlowForge account.\n\n"
        f"Open this link within one hour:\n{link}\n\n"
        "If you did not request a password reset, ignore this email."
    )
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
        if settings.smtp_starttls:
            smtp.starttls(context=ssl.create_default_context())
        if settings.smtp_username:
            if not settings.smtp_starttls:
                raise RuntimeError("SMTP authentication requires STARTTLS")
            smtp.login(settings.smtp_username, settings.smtp_password or "")
        smtp.send_message(message)
