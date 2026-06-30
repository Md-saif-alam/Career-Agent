import re
import aiosmtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from app.config import settings

async def send_email(to: str, subject: str, html: str) -> bool:
    sender = settings.SENDER_EMAIL or "noreply@aicareeragent.com"

    # Fallback to log to console if SMTP coordinates are not defined
    if not settings.SMTP_USER or not settings.SMTP_PASS:
        print("--- MAIL SIMULATION ---")
        print(f"From: {sender}")
        print(f"To: {to}")
        print(f"Subject: {subject}")
        # Strip basic HTML tags
        body_text = re.sub(r'<[^>]*>', '', html)
        print(f"Body:\n{body_text}")
        print("-----------------------")
        return True

    try:
        message = MIMEMultipart("alternative")
        message["From"] = f'"AI Career Agent" <{sender}>'
        message["To"] = to
        message["Subject"] = subject

        html_part = MIMEText(html, "html")
        message.attach(html_part)

        # Connect and send
        await aiosmtplib.send(
            message,
            hostname=settings.SMTP_HOST,
            port=settings.SMTP_PORT,
            username=settings.SMTP_USER,
            password=settings.SMTP_PASS,
            use_tls=False,  # Typical for SMTP on port 2525/587 with starttls
            start_tls=False  # Modify based on SMTP settings if needed
        )
        print(f"Email sent successfully to {to}")
        return True
    except Exception as e:
        print("Email sending error:", str(e))
        return False
