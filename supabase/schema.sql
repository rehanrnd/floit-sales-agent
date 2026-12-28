-- Skema sales agent. Idempoten (aman dijalankan ulang).
-- RLS aktif tanpa policy: hanya koneksi Postgres langsung / service role yang bisa akses (data pribadi kontak).

create extension if not exists pgcrypto;

create table if not exists leads (
  id uuid primary key default gen_random_uuid(),
  email text not null unique,
  first_name text,
  full_name text,
  company text,
  country text not null,
  city text,
  industry text,
  size text,
  title text,
  website text,
  language text not null default 'en',
  timezone text not null default 'UTC',
  source text,
  -- new -> drafted -> approved -> sent -> replied | suppressed | skipped
  status text not null default 'new',
  skip_reason text,
  created_at timestamptz not null default now()
);
create index if not exists leads_status_country on leads (status, country);

create table if not exists drafts (
  id uuid primary key default gen_random_uuid(),
  lead_id uuid not null references leads(id) on delete cascade,
  step int not null default 1,
  subject text not null,
  body text not null,
  status text not null default 'pending',   -- pending | approved | rejected
  created_at timestamptz not null default now(),
  approved_at timestamptz,
  unique (lead_id, step)
);

create table if not exists sends (
  id uuid primary key default gen_random_uuid(),
  lead_id uuid not null references leads(id) on delete cascade,
  draft_id uuid references drafts(id),
  step int not null,
  status text not null,                      -- dry_run | sent | failed
  message_id text,
  error text,
  sent_at timestamptz not null default now()
);
create index if not exists sends_lead_step on sends (lead_id, step);
create index if not exists sends_sent_at on sends (sent_at);

create table if not exists suppression (
  email text primary key,
  reason text not null,
  created_at timestamptz not null default now()
);

create table if not exists replies (
  id uuid primary key default gen_random_uuid(),
  lead_id uuid references leads(id) on delete set null,
  from_email text,
  subject text,
  snippet text,
  classification text,                       -- positive | optout | bounce | other
  received_at timestamptz not null default now(),
  message_id text unique
);

create table if not exists events (
  id bigserial primary key,
  kind text not null,
  detail jsonb,
  created_at timestamptz not null default now()
);

alter table leads enable row level security;
alter table drafts enable row level security;
alter table sends enable row level security;
alter table suppression enable row level security;
alter table replies enable row level security;
alter table events enable row level security;
