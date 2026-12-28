"""CLI: python -m agent <perintah>. Tidak mengirim apa pun kecuali DRY_RUN=0 dan SMTP terisi."""
import argparse
import json

from . import config, db, drafts, inbox, leads, policy, scheduler


def main():
    config.load_env()
    p = argparse.ArgumentParser(prog="agent")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("migrate")
    s = sub.add_parser("import"); s.add_argument("csv")
    s = sub.add_parser("draft"); s.add_argument("--limit", type=int, default=50)
    s.add_argument("--country", action="append")
    s = sub.add_parser("show"); s.add_argument("--country", required=True); s.add_argument("--limit", type=int, default=3)
    s = sub.add_parser("approve"); s.add_argument("--country", required=True); s.add_argument("--limit", type=int, default=50)
    s = sub.add_parser("regen"); s.add_argument("--country", required=True)
    sub.add_parser("send-tick"); sub.add_parser("inbox-tick"); sub.add_parser("status")
    sub.add_parser("pause"); sub.add_parser("resume"); sub.add_parser("reset-dry-run")
    sub.add_parser("apply-policy"); sub.add_parser("policy")
    a = p.parse_args()

    if a.cmd == "pause":
        (config.ROOT / "PAUSE").write_text("manual"); print("PAUSE aktif"); return
    if a.cmd == "resume":
        f = config.ROOT / "PAUSE"
        f.unlink(missing_ok=True); print("PAUSE dihapus"); return

    if a.cmd == "policy":
        for c, (st, nt) in sorted(policy.POLICY.items()):
            print(f"{c:3} {st:11} {nt}")
        return
    conn = db.connect()
    if a.cmd == "apply-policy":
        # Tarik semua kontak di negara yang tidak diizinkan keluar dari antrian.
        n = 0
        for r in conn.execute("select distinct country from leads where status in ('new','drafted','approved')").fetchall():
            if not policy.allowed(r["country"]):
                cur = conn.execute(
                    "update leads set status='skipped', skip_reason=%s where country=%s and status in ('new','drafted','approved')",
                    (f"country_{policy.status(r['country'])}:{policy.base(r['country'])}", r["country"]))
                n += cur.rowcount
        # PECR Inggris: hanya badan hukum; tarik yang namanya tidak memuat Ltd/Limited/LLP/PLC.
        n += conn.execute(
            "update leads set status='skipped', skip_reason='gb_mungkin_sole_trader' "
            "where country='GB' and status in ('new','drafted','approved') "
            "and coalesce(company,'') !~* '\\m(ltd|limited|llp|plc)\\M'").rowcount
        conn.commit(); print("kontak ditarik dari antrian:", n); return
    if a.cmd == "migrate":
        db.migrate(conn); print("skema siap")
    elif a.cmd == "import":
        total, new = leads.import_csv(conn, a.csv); print(f"baris={total} masuk_baru={new}")
    elif a.cmd == "draft":
        print("draf dibuat:", drafts.generate(conn, a.country or config.enabled_countries(), a.limit))
    elif a.cmd == "show":
        for r in drafts.preview(conn, a.country, a.limit):
            print(f"--- {r['email']} ({r['company']})\nSubject: {r['subject']}\n\n{r['body']}\n")
    elif a.cmd == "approve":
        print("disetujui:", drafts.approve(conn, a.country, a.limit))
    elif a.cmd == "regen":
        print("draf dibuat ulang:", drafts.regen(conn, a.country))
    elif a.cmd == "send-tick":
        print(json.dumps(scheduler.tick(conn)))
    elif a.cmd == "inbox-tick":
        print(json.dumps(inbox.tick(conn)))
    elif a.cmd == "reset-dry-run":
        conn.execute("delete from sends where status='dry_run'"); conn.commit(); print("catatan dry-run dihapus")
    elif a.cmd == "status":
        rows = conn.execute("select country, status, count(*) n from leads group by 1,2 order by 1,2").fetchall()
        for r in rows:
            print(f"{r['country']:6} {r['status']:11} {r['n']}")
        print("mode:", "DRY_RUN" if config.dry_run() else "LIVE", "| paused:", config.paused(),
              "| negara aktif:", sorted(config.enabled_countries()), "| terkirim/dry hari ini:", scheduler.sent_today(conn))


if __name__ == "__main__":
    main()
