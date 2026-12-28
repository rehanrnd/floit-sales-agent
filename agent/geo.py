"""Bahasa dan zona waktu dari negara (kolom `bahasa` di master tidak bisa dipercaya: Norway tertulis 'en')."""
from datetime import datetime
from zoneinfo import ZoneInfo

LANG = {"GB": "en", "US": "en", "US-CT": "en", "AU": "en", "NL": "en",
        "FR": "fr", "NO": "no", "EE": "et"}
TZ = {"GB": "Europe/London", "FR": "Europe/Paris", "NO": "Europe/Oslo", "NL": "Europe/Amsterdam",
      "EE": "Europe/Tallinn", "AU": "Australia/Sydney", "US-CT": "America/New_York"}
US_STATE_TZ = {"texas": "America/Chicago", "georgia": "America/New_York", "illinois": "America/Chicago",
               "washington": "America/Los_Angeles", "florida": "America/New_York",
               "colorado": "America/Denver", "arizona": "America/Phoenix",
               "california": "America/Los_Angeles"}


def language_for(country):
    return LANG.get(country, "en")


def timezone_for(country, city=""):
    if country == "US":
        state = (city or "").split(",")[-1].strip().lower()
        return US_STATE_TZ.get(state, "America/New_York")
    return TZ.get(country, "UTC")


def local_now(now_utc, tzname):
    return now_utc.astimezone(ZoneInfo(tzname))


def in_send_window(now_utc, tzname, start=9, end=10):
    """09:00 sampai 10:00 waktu setempat penerima, Senin sampai Jumat."""
    import os
    t = local_now(now_utc, tzname)
    if os.environ.get("SEND_ANYTIME") == "1":  # override manual pemilik: tetap Senin-Jumat, jam 08-18 lokal
        return t.weekday() < 5 and 8 <= t.hour < 18
    return t.weekday() < 5 and start <= t.hour < end


def utcnow():
    from datetime import timezone
    return datetime.now(timezone.utc)
