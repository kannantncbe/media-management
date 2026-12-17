import logging
from email.message import EmailMessage
from html import escape

import aiosmtplib

from app.core.config import settings

logger = logging.getLogger(__name__)


async def send_email(
    to_email: str,
    subject: str,
    text_body: str,
    html_body: str | None = None,
) -> bool:
    """Send an email asynchronously via SMTP with graceful error handling."""
    message = EmailMessage()
    message["From"] = f"{settings.SMTP_FROM_NAME} <{settings.SMTP_FROM_EMAIL}>"
    message["To"] = to_email
    message["Subject"] = subject
    message.set_content(text_body)

    if html_body:
        message.add_alternative(html_body, subtype="html")

    send_kwargs: dict = {
        "hostname": settings.SMTP_HOST,
        "port": settings.SMTP_PORT,
        "use_tls": settings.SMTP_USE_TLS,
        "start_tls": settings.SMTP_STARTTLS,
        "timeout": 10,
    }
    if settings.SMTP_USER:
        send_kwargs["username"] = settings.SMTP_USER
        send_kwargs["password"] = settings.SMTP_PASSWORD

    try:
        await aiosmtplib.send(message, **send_kwargs)
        logger.info("Email sent to %s (subject=%r)", to_email, subject)
        return True
    except (aiosmtplib.SMTPException, OSError) as exc:
        logger.error("Failed to send email to %s: %s", to_email, exc)
        return False


async def send_verification_email(
    to_email: str,
    full_name: str,
    token: str,
) -> bool:
    """Send account registration confirmation and email verification link."""
    verify_url = (
        f"{settings.APP_BASE_URL.rstrip('/')}/auth/verify-email?token={token}"
    )
    safe_name = escape(full_name)
    safe_url = escape(verify_url)
    safe_token = escape(token)

    subject = f"Verify your email - {settings.APP_NAME}"
    text_body = (
        f"Hello {full_name},\n\n"
        f"Welcome to {settings.APP_NAME}! Please verify your email address.\n\n"
        f"Verification link:\n{verify_url}\n\n"
        f"Or use this verification token in POST /auth/verify-email:\n{token}\n\n"
        f"This link expires in {settings.EMAIL_VERIFICATION_TOKEN_EXPIRE_HOURS} hours.\n"
    )
    html_body = (
        f"<p>Hello {safe_name},</p>"
        f"<p>Welcome to <strong>{escape(settings.APP_NAME)}</strong>! "
        "Please verify your email address by clicking the link below:</p>"
        f'<p><a href="{safe_url}">Verify Email Address</a></p>'
        f"<p>Or submit this token to <code>POST /auth/verify-email</code>:</p>"
        f"<pre>{safe_token}</pre>"
        f"<p>This token expires in {settings.EMAIL_VERIFICATION_TOKEN_EXPIRE_HOURS} hours.</p>"
    )
    return await send_email(to_email, subject, text_body, html_body)


async def send_password_reset_email(
    to_email: str,
    full_name: str,
    token: str,
) -> bool:
    """Send password reset instructions and token."""
    reset_url = (
        f"{settings.APP_BASE_URL.rstrip('/')}/auth/reset-password?token={token}"
    )
    safe_name = escape(full_name)
    safe_url = escape(reset_url)
    safe_token = escape(token)

    subject = f"Password Reset Request - {settings.APP_NAME}"
    text_body = (
        f"Hello {full_name},\n\n"
        "We received a request to reset your password.\n\n"
        f"Reset link:\n{reset_url}\n\n"
        f"Or submit this token to POST /auth/reset-password:\n{token}\n\n"
        f"This token expires in {settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES} minutes. "
        "If you did not request a password reset, you can safely ignore this email.\n"
    )
    html_body = (
        f"<p>Hello {safe_name},</p>"
        "<p>We received a request to reset your password.</p>"
        f'<p><a href="{safe_url}">Reset Password</a></p>'
        f"<p>Or submit this token to <code>POST /auth/reset-password</code>:</p>"
        f"<pre>{safe_token}</pre>"
        f"<p>This token expires in {settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES} minutes. "
        "If you did not request this, you can safely ignore this email.</p>"
    )
    return await send_email(to_email, subject, text_body, html_body)
