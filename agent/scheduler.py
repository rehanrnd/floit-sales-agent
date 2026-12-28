"""Tick pengirim (dipanggil cron tiap 5 menit). Semua pengaman ada di sini."""
import random
import time

from . import config, db, geo, sender, templates

FOLLOWUP_DAYS = 7  # kira-kira 5 hari kerja


def sent_today(conn):
    return conn.execute(
        "select count(*) n from sends where status in ('sent','dry_run') and sent_at >= date_trunc('day', now())"
    ).fetchone()["n"]


def candidates(conn, countries):
    step1 = conn.execute(
        "select l.*, d.id draft_id, d.subject, d.body, 1 step from leads l join drafts d on d.lead_id=l.id and d.step=1 "
        "where l.status='approved' and d.status='approved' and l.country = any(%s) "
        "and not exists (select 1 from sends s where s.lead_id=l.id and s.step=1) order by l.created_at",
        (list(countries),)).fetchall()
    step2 = [] if config.dry_run() else conn.execute(
        "select l.*, d.id draft_id, d.subject, d.body, 2 step from leads l join drafts d on d.lead_id=l.id and d.step=2 "
        "where l.status='sent' and d.status='approved' and l.country = any(%s) "
        "and exists (select 1 from sends s where s.lead_id=l.id and s.step=1 and s.status='sent' "
        "            and s.sent_at < now() - make_interval(days => %s)) "
        "and not exists (select 1 from sends s where s.lead_id=l.id and s.step=2)",
        (list(countries), FOLLOWUP_DAYS)).fetchall()
    return step1 + step2


def tick(conn, now_utc=None):
    now_utc = now_utc or geo.utcnow()
    if config.paused():
        return {"skipped": "PAUSE"}
    live = not config.dry_run()
    if live and not config.smtp_configured():
        return {"skipped": "SMTP belum dikonfigurasi"}
    remaining = config.daily_cap() - sent_today(conn)
    if remaining <= 0:
        return {"skipped": "batas harian tercapai"}
    done = 0
    for lead in candidates(conn, config.enabled_countries()):
        if done >= min(config.per_tick(), remaining):
            break
        if not geo.in_send_window(now_utc, lead["timezone"]):
            continue
        if conn.execute("select 1 from suppression where email=%s", (lead["email"],)).fetchone():
            conn.execute("update leads set status='suppressed' where id=%s", (lead["id"],)); conn.commit()
            continue
        if templates.has_placeholder(lead["subject"] + lead["body"]):
            db.log_event(conn, "blocked_placeholder", lead=lead["email"]); continue
        if not live:
            conn.execute("insert into sends (lead_id, draft_id, step, status) values (%s,%s,%s,'dry_run')",
                         (lead["id"], lead["draft_id"], lead["step"]))
            conn.commit(); done += 1
            continue
        try:
            mid = sender.send_email(lead["email"], lead["subject"], lead["body"])
            conn.execute("insert into sends (lead_id, draft_id, step, status, message_id) values (%s,%s,%s,'sent',%s)",
                         (lead["id"], lead["draft_id"], lead["step"], mid))
            if lead["step"] == 1:
                conn.execute("update leads set status='sent' where id=%s", (lead["id"],))
                subj, body = templates.render(lead["language"], 2, lead, config.env)
                conn.execute("insert into drafts (lead_id, step, subject, body, status, approved_at) "
                             "values (%s,2,%s,%s,'approved',now()) on conflict (lead_id, step) do nothing",
                             (lead["id"], subj, body))
            conn.commit(); done += 1
        except Exception as e:  # noqa: BLE001
            conn.rollback()
            conn.execute("insert into sends (lead_id, draft_id, step, status, error) values (%s,%s,%s,'failed',%s)",
                         (lead["id"], lead["draft_id"], lead["step"], str(e)[:500]))
            conn.commit()
            db.log_event(conn, "send_failed", lead=lead["email"], error=str(e)[:200])
            break  # satu kegagalan SMTP: berhenti tick ini, jangan menghujani server
        time.sleep(random.uniform(15, 45))
    return {"processed": done, "mode": "live" if live else "dry_run"}
