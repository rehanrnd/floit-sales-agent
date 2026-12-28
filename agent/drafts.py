"""Buat draf email pertama dan setujui secara bertahap (mode persetujuan manual)."""
from . import config, policy, templates


def generate(conn, countries, limit):
    countries = [c for c in countries if policy.allowed(c)]
    if not countries:
        return 0
    leads = conn.execute(
        "select * from leads where status='new' and country = any(%s) order by created_at limit %s",
        (list(countries), limit)).fetchall()
    for lead in leads:
        subject, body = templates.render(lead["language"], 1, lead, config.env)
        conn.execute("insert into drafts (lead_id, step, subject, body) values (%s,1,%s,%s) "
                     "on conflict (lead_id, step) do nothing", (lead["id"], subject, body))
        conn.execute("update leads set status='drafted' where id=%s", (lead["id"],))
    conn.commit()
    return len(leads)


def preview(conn, country, limit):
    return conn.execute(
        "select l.email, l.company, l.country, d.subject, d.body, d.id from drafts d join leads l on l.id=d.lead_id "
        "where d.step=1 and d.status='pending' and l.country=%s order by d.created_at limit %s",
        (country, limit)).fetchall()


def approve(conn, country, limit):
    policy.require(country)
    rows = preview(conn, country, limit)
    bad = [r for r in rows if templates.has_placeholder(r["body"] + r["subject"])]
    if bad:
        raise SystemExit(f"{len(bad)} draf masih berisi placeholder [ISI: ...]. Isi SENDER_* di .env dulu, "
                         "lalu jalankan `regen` untuk membuat ulang draf.")
    for r in rows:
        conn.execute("update drafts set status='approved', approved_at=now() where id=%s", (r["id"],))
        conn.execute("update leads set status='approved' where email=%s", (r["email"],))
    conn.commit()
    return len(rows)


def regen(conn, country):
    """Buat ulang draf pending (mis. setelah SENDER_* atau template berubah). Mengembalikan jumlah baris yang berubah."""
    policy.require(country)
    rows = conn.execute(
        "select d.id as draft_id, l.* from drafts d join leads l on l.id=d.lead_id "
        "where d.step=1 and d.status='pending' and l.country=%s", (country,)).fetchall()
    n = 0
    for r in rows:
        subject, body = templates.render(r["language"], 1, r, config.env)
        n += conn.execute("update drafts set subject=%s, body=%s where id=%s", (subject, body, r["draft_id"])).rowcount
    conn.commit()
    return n
