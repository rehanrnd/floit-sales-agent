import csv
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agent import geo, leads, templates  # noqa: E402

CSV = Path(__file__).resolve().parent.parent / "data" / "master_leads.csv"


def utc(*a):
    return datetime(*a, tzinfo=timezone.utc)


class Window(unittest.TestCase):
    def test_oslo_summer_and_winter(self):
        # 2026-11-30 Senin, Oslo = UTC+1 -> 09:30 lokal = 08:30 UTC
        self.assertTrue(geo.in_send_window(utc(2026, 11, 30, 8, 30), "Europe/Oslo"))
        self.assertFalse(geo.in_send_window(utc(2026, 11, 30, 9, 30), "Europe/Oslo"))
        self.assertFalse(geo.in_send_window(utc(2026, 11, 30, 7, 59), "Europe/Oslo"))

    def test_weekend_blocked(self):
        self.assertFalse(geo.in_send_window(utc(2026, 11, 28, 8, 30), "Europe/Oslo"))  # Sabtu

    def test_us_state_timezones(self):
        self.assertEqual(geo.timezone_for("US", "Austin, Texas"), "America/Chicago")
        self.assertEqual(geo.timezone_for("US", "Seattle, Washington"), "America/Los_Angeles")
        self.assertEqual(geo.timezone_for("US-CT", "Houston"), "America/New_York")

    def test_language_from_country_not_column(self):
        self.assertEqual(geo.language_for("NO"), "no")
        self.assertEqual(geo.language_for("FR"), "fr")


class Templates(unittest.TestCase):
    lead = {"first_name": "Anne", "company": "Acme Ltd"}

    def test_all_languages_render(self):
        for lang in ("en", "fr", "no", "et"):
            for step in (1, 2):
                s, b = templates.render(lang, step, self.lead, lambda k: "X")
                self.assertIn("Anne", b); self.assertIn("Acme", s + b)
                self.assertFalse(templates.has_placeholder(b))

    def test_placeholder_when_sender_missing(self):
        _, b = templates.render("en", 1, self.lead, lambda k: "")
        self.assertTrue(templates.has_placeholder(b))


class Selection(unittest.TestCase):
    def r(self, **k):
        base = {"tujuan": "jasa AI/automation", "perusahaan": "A Ltd", "negara": "GB", "email": "a@x.com",
                "tipe_kontak": "personal-terverifikasi", "jabatan": "Director", "industri": "x"}
        base.update(k); return base

    def test_one_per_company_prefers_ceo(self):
        rows = [self.r(email="b@x.com", jabatan="Styrets leder (ketua dewan)"),
                self.r(email="c@x.com", jabatan="Daglig leder (CEO)")]
        res = {r["email"]: s for r, s, _ in leads.select_leads(rows)}
        self.assertEqual(res["c@x.com"], "new"); self.assertEqual(res["b@x.com"], "skipped")

    def test_filters(self):
        rows = [self.r(tujuan="ekspor (buyer)", email="e@x.com"),
                self.r(tipe_kontak="domain-catch-all(tidak-pasti)", email="f@x.com", perusahaan="B"),
                self.r(perusahaan="Akasia Kirke", email="g@x.com"),
                self.r(email="h@adidas.com", perusahaan="Adidas")]
        self.assertTrue(all(s == "skipped" for _, s, _ in leads.select_leads(rows)))

    @unittest.skipUnless(CSV.exists(), "master_leads.csv tidak ada")
    def test_real_master(self):
        rows = list(csv.DictReader(open(CSV, encoding="utf-8")))
        res = leads.select_leads(rows)
        new = [r for r, s, _ in res if s == "new"]
        self.assertEqual(len(res), len(rows))
        self.assertEqual(len({r["email"] for r in new}), len(new))
        companies = [(r["perusahaan"].lower(), r["negara"]) for r in new]
        self.assertEqual(len(set(companies)), len(companies))
        print(f"\n  master: {len(rows)} baris -> {len(new)} kontak 'new'")


if __name__ == "__main__":
    unittest.main()


class Policy(unittest.TestCase):
    def test_blocked_and_hold_not_sendable(self):
        from agent import policy
        for c in ("NO", "DE", "AT", "NL", "EE", "AU", "DK", "XX"):
            self.assertFalse(policy.allowed(c), c)
        for c in ("GB", "FR", "US", "US-CT"):
            self.assertTrue(policy.allowed(c), c)

    def test_env_cannot_enable_blocked(self):
        import os
        from agent import config
        os.environ["ENABLED_COUNTRIES"] = "NO,GB,EE,FR"
        self.assertEqual(config.enabled_countries(), {"GB", "FR"})

    def test_blocked_country_rows_skipped(self):
        rows = [{"tujuan": "jasa AI/automation", "perusahaan": "X AS", "negara": "NO", "email": "a@x.no",
                 "tipe_kontak": "personal-terverifikasi", "jabatan": "CEO", "industri": ""}]
        self.assertEqual(leads.select_leads(rows)[0][1:], ("skipped", "country_blocked:NO"))

    def test_gb_sole_trader_filtered(self):
        base = {"tujuan": "jasa AI/automation", "negara": "GB", "tipe_kontak": "personal-terverifikasi",
                "jabatan": "Director", "industri": ""}
        res = leads.select_leads([dict(base, perusahaan="Jane Smith Design", email="a@x.com"),
                                  dict(base, perusahaan="Acme Ltd", email="b@x.com")])
        got = {r["email"]: s for r, s, _ in res}
        self.assertEqual(got, {"a@x.com": "skipped", "b@x.com": "new"})
