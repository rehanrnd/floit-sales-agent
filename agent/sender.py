import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid

from . import gmail_api
from .config import env


def send_email(to, subject, body):
    """Kirim lewat Gmail API bila terkonfigurasi, jika tidak SMTP. Hanya dipanggil bila DRY_RUN=0."""
    msg = EmailMessage()
    addr = env("SMTP_FROM")
    msg["From"] = formataddr((env("SENDER_NAME"), addr)) if env("SENDER_NAME") else addr
    msg["To"] = to
    msg["Subject"] = subject
    msg["Date"] = formatdate(localtime=False)
    msg["Message-ID"] = make_msgid(domain=addr.split("@")[-1])
    reply_to = env("REPLY_TO")
    if reply_to:
        msg["Reply-To"] = reply_to
    # Cara berhenti yang terbaca mesin, selain kalimat opt-out di badan email.
    msg["List-Unsubscribe"] = f"<mailto:{reply_to or addr}?subject=unsubscribe>"
    msg.set_content(body)
    if gmail_api.configured():
        gmail_api.send_raw(msg.as_bytes())
        return msg["Message-ID"]
    host, port = env("SMTP_HOST"), int(env("SMTP_PORT", "587"))
    ctx = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(host, port, context=ctx, timeout=30) as s:
            s.login(env("SMTP_USER"), env("SMTP_PASS")); s.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=30) as s:
            s.starttls(context=ctx); s.login(env("SMTP_USER"), env("SMTP_PASS")); s.send_message(msg)
    return msg["Message-ID"]
