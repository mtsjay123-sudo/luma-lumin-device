-- Home to home: a box of sealed envelopes for each home (api/_lib/luma-homes.js).
-- The relay can't open an envelope, and nothing about who left it is kept: no device, no account.
-- An envelope is deleted when its home fetches it, and by the relay after seven days if it never does.
create table if not exists public.luma_home_envelopes (
  id uuid primary key default gen_random_uuid(),
  to_home text not null check (to_home ~ '^[a-p]{20}$'),
  envelope text not null check (char_length(envelope) <= 8000),
  created_at timestamptz not null default now()
);
create index if not exists luma_home_envelopes_to_home on public.luma_home_envelopes (to_home, created_at);
-- Only the relay (service role) reads or writes it. No policy means no access for anyone else.
alter table public.luma_home_envelopes enable row level security;
