-- The memory vault: a box of locked records for each home that said yes (api/_lib/luma-vault.js).
-- The relay can't open a record. Its name is a keyed fingerprint made on the device, so nothing here says which day a
-- record is, and nothing about a device or an account is kept beside it: never add one.
-- A record is deleted by its own home (forgetting at home, or taking the yes back) and by nobody else.
create table if not exists public.luma_memory_vault (
  box text not null check (box ~ '^[a-p]{20}$'),
  name text not null check (name ~ '^[0-9a-f]{32}$'),
  blob text not null check (char_length(blob) between 40 and 400000),
  bytes integer not null check (bytes >= 0),
  updated_at timestamptz not null default now(),
  primary key (box, name)
);
-- Only the relay (service role) reads or writes it. No policy means no access for anyone else.
alter table public.luma_memory_vault enable row level security;
