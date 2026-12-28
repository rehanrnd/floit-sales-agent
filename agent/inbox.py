"""Baca balasan lewat IMAP: opt-out -> suppression, bounce -> suppression, balasan lain -> lead 'replied'."""
import email
import imaplib
import re
from email.utils import parseaddr

from . import config, db, gmail_api

OPTOUT = re.compile(r"\b(unsubscribe|stop|remove me|no thanks|^no\b|nei\b|non\b|ei\b|afmelden)", re.I | re.M)
MIN_SENT_FOR_PAUSE = 30
BOUNCE_FROM = re.compile(r"(mailer-daemon|postmaster)", re.I)


def classify(from_addr, subject, body):
    if BOUNCE_FROM.search(from_addr or "") or re.search(r"undeliver|delivery status|returned mail", subject or "", re.I):
        return "bounce"
    first = (body or "").strip().splitlines()[:3]
    if OPTOUT.search("\n".join(first)):
        return "optout"
    return "positive_or_other"


def text_of(msg):
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                return part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", "replace")
        return ""
    return msg.get_payload(decode=True).decode(msg.get_content_charset() or "utf-8", "replace")


def _handle(conn, msg):
    sender = parseaddr(msg.get("From", ""))[1].lower()
    subject, body = msg.get("Subject", ""), text_of(msg)
    kind = classify(sender, subject, body)
    if kind == "bounce":  # DSN datang dari server penerima: lead dicari dari isi pesan, bukan dari pengirim
        return _handle_bounce(conn, msg)
    lead = conn.execute("select id, email from leads where email=%s", (sender,)).fetchone()
    conn.execute("insert into replies (lead_id, from_email, subject, snippet, classification, message_id) "
                 "values (%s,%s,%s,%s,%s,%s) on conflict (message_id) do nothing",
                 (lead["id"] if lead else None, sender, subject[:200], body[:300], kind, msg.get("Message-ID")))
    if lead and kind in ("optout", "bounce"):
        conn.execute("insert into suppression (email, reason) values (%s,%s) on conflict do nothing", (sender, kind))
        conn.execute("update leads set status='suppressed' where id=%s", (lead["id"],))
    elif lead:
        conn.execute("update leads set status='replied' where id=%s", (lead["id"],))
    conn.commit()


def _known(conn, message_id):
    return bool(message_id) and conn.execute("select 1 from replies where message_id=%s", (message_id,)).fetchone()


def _all_text(msg):
    """Seluruh teks pesan, termasuk laporan pengiriman dan pesan asli yang terlampir."""
    out = []
    for part in msg.walk():
        if part.is_multipart():
            continue
        ct = part.get_content_type()
        if ct.startswith("message/"):
            out.append(str(part.get_payload()))
        elif ct.startswith("text/"):
            pl = part.get_payload(decode=True)
            if pl:
                out.append(pl.decode(part.get_content_charset() or "utf-8", "replace"))
    return "\n".join(out)


def _bounced_lead(conn, msg):
    """DSN datang dari mailer-daemon/postmaster; cari penerima aslinya di seluruh isi pesan."""
    found = {e.lower() for e in re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", _all_text(msg))}
    if found:
        lead = conn.execute("select id, email from leads where email = any(%s) order by (status='sent') desc limit 1",
                            (list(found),)).fetchone()
        if lead:
            return lead
    # Cadangan: server tujuan yang membalas (postmaster@domain) -> satu-satunya lead terkirim di domain itu.
    dom = parseaddr(msg.get("From", ""))[1].lower().split("@")[-1]
    rows = conn.execute("select id, email from leads where status='sent' and split_part(email,'@',2)=%s", (dom,)).fetchall()
    return rows[0] if len(rows) == 1 else None


def _handle_bounce(conn, msg):
    body = text_of(msg)
    lead = _bounced_lead(conn, msg)
    conn.execute("insert into replies (lead_id, from_email, subject, snippet, classification, message_id) "
                 "values (%s,%s,%s,%s,'bounce',%s) on conflict (message_id) do nothing",
                 (lead["id"] if lead else None, parseaddr(msg.get("From", ""))[1].lower(),
                  (msg.get("Subject", "") or "")[:200], body[:300], msg.get("Message-ID")))
    if lead:
        conn.execute("insert into suppression (email, reason) values (%s,'bounce') on conflict do nothing", (lead["email"],))
        conn.execute("update leads set status='suppressed' where id=%s", (lead["id"],))
    conn.commit()


def tick(conn):
    if gmail_api.configured():
        # Akun pribadi: hanya sentuh thread yang kita kirim (label) dan DSN bounce. Tidak menandai terbaca.
        me = config.env("SMTP_FROM").lower()
        n = 0
        for tid in gmail_api.labeled_thread_ids():
            for m in gmail_api.thread_messages(tid):
                if me in m["from"].lower() or "SENT" in m["labels"] or _known(conn, m["message_id"]):
                    continue
                _handle(conn, email.message_from_bytes(gmail_api.get_raw(m["id"]))); n += 1
        for mid in gmail_api.search_ids("from:(mailer-daemon OR postmaster) newer_than:14d"):
            msg = email.message_from_bytes(gmail_api.get_raw(mid))
            if not _known(conn, msg.get("Message-ID")):
                _handle_bounce(conn, msg); n += 1
        return _finish(conn, n)
    host, user, pw = config.env("IMAP_HOST"), config.env("IMAP_USER"), config.env("IMAP_PASS")
    if not (host and user and pw):
        return {"skipped": "IMAP belum dikonfigurasi"}
    n = 0
    with imaplib.IMAP4_SSL(host, timeout=30) as M:
        M.login(user, pw); M.select("INBOX")
        _, data = M.search(None, "UNSEEN")
        for num in data[0].split():
            _, msgdata = M.fetch(num, "(RFC822)")
            _handle(conn, email.message_from_bytes(msgdata[0][1])); n += 1
    return _finish(conn, n)


def _finish(conn, n):
    # Hanya hitung batch sejak PAUSE terakhir dilepas manual (data/bounce_baseline, ISO UTC).
    bf = config.ROOT / "data" / "bounce_baseline"
    base = bf.read_text().strip() if bf.exists() else "1970-01-01T00:00:00+00"
    bounce = conn.execute(
        "with s as (select lead_id from sends where status='sent' and sent_at >= %s::timestamptz) "
        "select (select count(*) from replies where classification='bounce' and lead_id in (select lead_id from s))::float / "
        "greatest((select count(*) from s), 1) r, (select count(*) from s) n", (base,)).fetchone()
    n_sent, bounce = bounce["n"], bounce["r"]
    if n_sent >= MIN_SENT_FOR_PAUSE and bounce > 0.03:  # sampel kecil tidak bermakna secara statistik
        (config.ROOT / "PAUSE").write_text("auto: bounce rate > 3%")
        db.log_event(conn, "auto_pause", bounce_rate=bounce)
    return {"messages": n}
