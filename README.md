# floit-sales-agent

A small B2B sales agent for cold email that is careful about when not to send. Python, PostgreSQL and the Gmail API (SMTP also works). Built with Claude Code.

## What it does

1. Imports company contacts from a CSV into PostgreSQL.
2. Filters them: country policy, duplicate companies, poor fits, suppression list.
3. Prepares first emails from a template per language. You review and approve them.
4. Sends on weekdays in the recipient's local time, then follows up once after 7 days.
5. Reads replies and bounces. Opt-outs and bounces go to the suppression list.

## Guardrails

- Countries marked `blocked` or `hold` in `agent/policy.py` are never drafted or emailed. Changing that takes a code change.
- Daily cap (`DAILY_CAP`), a limit per run (`PER_TICK`) and random gaps between sends.
- Sending pauses itself when the bounce rate passes 3% (after at least 30 sends).
- A failed send stops that run.
- Dry run by default. Nothing is sent until `DRY_RUN=0`.

The country rules are one person's research, not legal advice. Check them yourself before emailing anyone.

## Setup

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # fill in your own values
python -m agent migrate
python -m agent import contacts.csv
python -m agent draft
python -m agent show --country GB
python -m agent approve --country GB
python -m agent send-tick       # run from cron, e.g. every 5 minutes
python -m agent inbox-tick      # e.g. every 10 minutes
```

`python -m agent pause` stops sending at once.

The templates in `agent/templates.py` are the author's own pitch. Replace them with yours. Non-English templates were written by AI and need a native speaker's check.

## CSV columns

The importer uses Indonesian column names: `tujuan` (purpose, must start with `jasa`), `perusahaan` (company), `negara` (country code), `email`, `jabatan` (job title), `tipe_kontak` (contact type). See `agent/leads.py` for the rest.

## Not included

Lead sourcing scripts, contact data and credentials.

## Tests

```bash
python -m unittest tests.test_core
```
