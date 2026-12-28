"""Impor kontak dari master CSV: saring, satu kontak per perusahaan, tentukan bahasa dan zona waktu."""
import csv
import re
from collections import defaultdict

from . import geo, policy

# PECR Inggris: hanya badan hukum yang boleh dikirimi tanpa persetujuan; sole trader tidak.
GB_CORPORATE = re.compile(r"\b(ltd|limited|llp|plc)\b\.?", re.I)

# Tidak cocok sebagai target jasa automasi (gereja, sekolah, klinik, dll.).
POOR_FIT_WORDS = (
    "kirke", "gravplass", "begravelse", "krematorium", "skole", "barnehage", "asyl", "sykehus",
    "klinikk", "tannlege", "tannhelse", "dyreklinikk", "legetjenester", "helsetjenester",
    "rusbehandling", "barnevern", "kommune", "fagskole", "undervisning", "opplæring",
    "enseignement", "santé/social", "crèche", "creche",
)
# Perusahaan besar / grup global: keputusan tidak di tangan satu direktur.
BIG_DOMAINS = {"adidas.com", "siemens-energy.com", "akzonobel.com", "bp.com", "creditmutuel.fr",
               "echo.com", "plslogistics.com", "advisory.com", "elkem.no", "afconsult.com",
               "kongsberg-electronics.no", "eidsiva.no", "fracht.com", "tepsa.com", "anticimex.fr"}


def title_score(title):
    t = (title or "").lower()
    if "conseil" in t or "styrets leder" in t or "chairman" in t or "ketua dewan" in t:
        return 1
    if any(k in t for k in ("daglig leder", "ceo", "chief executive", "directeur général", "président",
                            "gérant", "managing director", "owner", "founder", "dirigeant", "principal")):
        return 3
    if "director" in t or "directeur" in t:
        return 2
    return 0


def poor_fit_reason(row):
    text = f"{row.get('perusahaan','')} {row.get('industri','')}".lower()
    for w in POOR_FIT_WORDS:
        if w in text:
            return f"poor_fit:{w}"
    domain = row.get("email", "").split("@")[-1].lower()
    if domain in BIG_DOMAINS:
        return "poor_fit:big_company"
    return None


def select_leads(rows, suppressed=frozenset()):
    """Kembalikan list (row, status, skip_reason). Satu kontak terbaik per perusahaan jadi 'new'."""
    out, groups = [], defaultdict(list)
    for r in rows:
        email = (r.get("email") or "").strip().lower()
        if not r.get("tujuan", "").startswith("jasa"):
            out.append((r, "skipped", "bukan_target_ai")); continue
        if not policy.allowed(r.get("negara", "")):
            out.append((r, "skipped", f"country_{policy.status(r.get('negara',''))}:{policy.base(r.get('negara',''))}")); continue
        if policy.base(r.get("negara", "")) == "GB" and not GB_CORPORATE.search(r.get("perusahaan", "")):
            out.append((r, "skipped", "gb_mungkin_sole_trader")); continue
        if "catch-all" in r.get("tipe_kontak", ""):
            out.append((r, "skipped", "catch_all")); continue
        if not email or "@" not in email:
            out.append((r, "skipped", "email_kosong")); continue
        if email in suppressed:
            out.append((r, "suppressed", "suppression_list")); continue
        reason = poor_fit_reason(r)
        if reason:
            out.append((r, "skipped", reason)); continue
        groups[((r.get("perusahaan") or "").strip().lower(), r.get("negara", ""))].append(r)
    for members in groups.values():
        members.sort(key=lambda r: -title_score(r.get("jabatan")))
        out.append((members[0], "new", None))
        for r in members[1:]:
            out.append((r, "skipped", "duplicate_company"))
    return out


def to_lead(row, status, reason):
    country = row["negara"]
    return {
        "email": row["email"].strip().lower(), "first_name": row.get("nama_depan") or None,
        "full_name": row.get("nama") or None, "company": row.get("perusahaan") or None,
        "country": country, "city": row.get("kota") or None, "industry": row.get("industri") or None,
        "size": row.get("ukuran_karyawan") or None, "title": row.get("jabatan") or None,
        "website": row.get("website") or None, "language": geo.language_for(country),
        "timezone": geo.timezone_for(country, row.get("kota", "")), "source": "master_csv",
        "status": status, "skip_reason": reason,
    }


def ingest_rows(conn, rows):
    """Masukkan baris berformat master ke DB. Satu kontak per perusahaan, juga terhadap data yang sudah ada."""
    suppressed = {r["email"] for r in conn.execute("select email from suppression").fetchall()}
    existing = {((r["company"] or "").lower(), r["country"]) for r in conn.execute(
        "select company, country from leads where status not in ('skipped')").fetchall()}
    have_email = {r["email"] for r in conn.execute("select email from leads").fetchall()}
    decisions = []
    for row, status, reason in select_leads(rows, suppressed):
        e = (row.get("email") or "").strip().lower()
        if status == "new" and e not in have_email and ((row.get("perusahaan") or "").lower(), row.get("negara")) in existing:
            status, reason = "skipped", "duplicate_company"
        decisions.append((row, status, reason))
    cols = ["email", "first_name", "full_name", "company", "country", "city", "industry", "size",
            "title", "website", "language", "timezone", "source", "status", "skip_reason"]
    sql = (f"insert into leads ({','.join(cols)}) values ({','.join('%('+c+')s' for c in cols)}) "
           "on conflict (email) do nothing")
    n = new = 0
    with conn.cursor() as cur:
        for row, status, reason in decisions:
            if not row.get("email"):
                continue
            cur.execute(sql, to_lead(row, status, reason)); n += cur.rowcount
            new += cur.rowcount if status == "new" else 0
    conn.commit()
    return len(rows), n, new


def import_csv(conn, path):
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    total, n, _ = ingest_rows(conn, rows)
    return total, n
