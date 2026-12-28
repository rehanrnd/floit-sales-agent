"""Konfigurasi dari environment / file .env. Tidak ada rahasia di kode."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_env(path=None):
    p = Path(path) if path else ROOT / ".env"
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def env(key, default=""):
    return os.environ.get(key, default)


def dry_run():
    """Aman secara default: kirim nyata hanya bila DRY_RUN=0 dinyalakan eksplisit."""
    return env("DRY_RUN", "1") != "0"


def enabled_countries():
    # Diiris dengan kebijakan hukum: negara blocked/hold tidak bisa diaktifkan lewat .env.
    from . import policy
    wanted = {c.strip() for c in env("ENABLED_COUNTRIES", "GB,FR").split(",") if c.strip()}
    return policy.allowed_subset(wanted)


def daily_cap():
    return int(env("DAILY_CAP", "30"))


def per_tick():
    return int(env("PER_TICK", "4"))


def paused():
    return (ROOT / "PAUSE").exists()


def smtp_configured():
    if all(env(k) for k in ("GMAIL_CLIENT_ID", "GMAIL_CLIENT_SECRET", "GMAIL_REFRESH_TOKEN", "SMTP_FROM")):
        return True
    return all(env(k) for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASS", "SMTP_FROM"))
