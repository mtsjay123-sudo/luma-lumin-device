# Memory: the division, the pipeline, and what's built

The owner, Dec 4: "We want to own memory. Build that division, pipeline and structure. Endless timelined memory to
the micro details, put inside Luma. Set up our database so all devices always send data to the database, even on
local models."

This page says what "owning memory" can honestly mean, what was built the same day, what was measured, what the
research says about making it fast, and the one decision that's the owner's and isn't made here.

## 1. What we'd own

Not people's data. What a company can own in memory is the thing that makes a model remember well and the trust that
lets people hand it their lives:

1. **A memory that never ends and stays fast.** Everything said, in order, to the minute, found in milliseconds after
   ten years. Built (section 3); measured on a cloud machine, not yet on a lamp.
2. **A memory that's right about time.** What's true now against what used to be true, what was said since, what was
   never said. Luma already has this (`memory/index.py`, `facts.py`, `when.py`: "never told", "what's still true").
3. **A memory nobody else can read.** Sealed at home, and sealed a second time before it's kept anywhere else, with a
   key that never leaves the home. Built (section 4). This is the part other memory products don't have: theirs read
   what they keep.
4. **A memory that forgets.** One thing, a day, a subject, all of it, and the copy in the database goes with it.
5. **A test other people can't pass by tuning.** The memory test, the month test and their held-out halves.

Sold three ways, in this order: inside Luma (it's why a month-old Luma is better than a new one); as more room and a
second copy for a home (the vault: a price is the owner's to set); and later as the same engine for other companies'
assistants, where they bring the model and we bring the memory, with the same rule that we can't read it.

## 2. The pipeline

| Step | What happens | Where | State |
|---|---|---|---|
| Hear | Each turn, with the minute it was said and where (the room, the phone) | `Agent._write_diary` | built |
| Refuse | Kids mode, a moment the safety readers read, a full device; a long run of digits (a card number) is masked, and what the store refuses as a secret isn't kept | `_write_diary`, `timeline.add` | built |
| Keep | The turn goes onto the end of its day, sealed; a long day is kept in parts | `memory/timeline.py` | built |
| Index | Each day gets a signature of its words; a month's days are one sealed record | `timeline._index` | built |
| Distill | Facts, people, what's true now, a short story of each day and month | `memory/facts.py`, `index.py`, `life.py` | built; since Dec 6 a day's story is made from everything they told Luma that day, where days are kept |
| Recall | By words, by time, or both; only the few days that could hold it are opened | `timeline.find`, `Agent.diary_recall` | built |
| Forget | A moment, a subject, a day, before a date, everything | `timeline.forget_*`, `Agent.forget_about`, `forget_everything` | built |
| Leave home | Each sealed day is locked again and put in the home's box in Luma's database | `memory/vault.py`, `api/_lib/luma-vault.js` | built; the relay's routes are live (Dec 6); the database's tables aren't made; off until a yes |
| Come back | A Luma restored from the owner's backup opens the box and has its days again | `vault.pull` | built |
| Plug in | The same memory behind one class and a small local service, for another company's assistant | `memory/kit.py`, `scripts/memory_service.py`, `docs/MEMORY_KIT.md` | built (Dec 6); no company has used it |

## 3. The timeline: what was built and what was measured

Until Dec 4 the diary kept at most 5,000 turns for at most 90 days, and answered a question by opening every one.

Now a day is the unit. A day's moments are sealed together (parts of 200). Beside them, one small sealed record a
month holds each day's count and a signature of its words (8,192 bits; a word turns on three). Every day's signature is
held in memory: about a kilobyte a day. A question's words are looked up in the signatures, which says which days
could hold them without opening one; only the best few are opened. A signature can say yes for a day that doesn't
hold the word (that day is opened and nothing is found). It can never say no for a day that does. A question that
names a time ("yesterday", "on Tuesday", "on December 4", "in March", "three weeks ago") goes straight to those days,
and if those days hold nothing of what's asked about, every day is looked in.

It's the diary's new choice, "Keep it all". It's off as Luma comes, like the diary always was.

**Asked in other words.** People ask later in other words than they used at the time. A word is kept under one form
("left", "leave" and "leaving" are one word; so are "finish" and "finished"), the same person by another everyday word
is the same person ("my mother" for "mom"), and Luma's list of everyday words for one thing counts for a little less
("manager" for "boss"). Forty pairs were written before any of that (`tests/timeline_lines.py`), each set planted in a
year of ordinary talk: found first 17 → 20 of 20 on the set it was built on, and 16 → 17 of 20 on the set counted once.
Two of that set's misses were faults and were fixed afterwards (19 today); "the piano tuning" for "the piano tuner" is
still missed. Same hand, same hour, and written after looking at Luma's list of equivalents, so these are kind numbers.
What isn't done is meaning: a question that shares no word with the moment, and none that Luma's lists connect, finds
nothing.

**Forgetting is exact before it's fast.** Forgetting a subject opens every day (0.8 s on ten years), because what's
forgotten is matched by how a word starts ("interview" takes "the interviewer") and a signature only knows whole words.

Measured through the real sealed store (`PYTHONPATH=src python3 scripts/timeline_eval.py --years 1,10,50`), a made-up
person saying 60 things a day, with one moment to find again in every tenth day, on this cloud machine:

| Kept | Moments | On disk | Ready after a start | Index in memory | A question (the middle one; the slow one) | Found first | One more moment |
|---|---|---|---|---|---|---|---|
| 1 year | 21,950 | 6 MB | 11 ms | 0.4 MB | 2 ms; 2 ms | 37 of 37 | 6 ms |
| 10 years | 219,050 | 55 MB | 108 ms | 4.2 MB | 11 ms; 16 ms | 200 of 200 | 5 ms |
| 50 years | 1,095,050 | 263 MB | 375 ms | 21 MB | 58 ms; 85 ms | 200 of 200 | 8 ms |

Read that honestly. The questions are easy: each planted moment has a number in it that's said once, and the talk
around it is made from a hundred ordinary words. It shows the structure holds its speed as it grows; it doesn't show
how well it finds a thing said in other words than the question's (that's the forty pairs above, and the memory
test's held-out lives). A lamp is slower than this machine; nothing here was run on one.

The first day's design had 4,096 bits and two a word. At fifty years it lost one planted moment in two hundred: about
one word in four hundred had both its bits among the ones ordinary words turn on every day, so it looked present in
every day and couldn't pick its own day out. Doubling the signature and lighting three bits makes that one word in
tens of thousands, for a kilobyte a day in memory where it was half. An index made the old way is made again from its
days the first time it's read.

## 4. The database: what leaves a home, and how

A home's days can be kept a second time in Luma's database, so they aren't lost with the device and can outgrow it.
It's built the way `docs/STORAGE.md` already said the cloud's one job has to be built:

- **Off until the person in the home says yes**, on a screen with its own words (`vault.WORDS`). Paying isn't the yes.
  New words, and everyone is asked again.
- **Locked before it leaves.** Each record is compressed, padded to a multiple of 2 KB and sealed with a key made from
  the home's own key, which never leaves the home. Its name in the database is a keyed fingerprint, so the database
  can't tell which day a record is.
- **Only that home can reach its box.** Every call is signed with a key made from the home's key, and the box's name
  is that key's fingerprint.
- **Forget means forget.** Each round deletes from the box whatever the home no longer holds. Taking the yes back
  stops sending at once and empties the box: right then if the database answers, on the next round if it doesn't.
- **What the database can still see:** how many records a home has, about how big each is, and when each was written.
  That's the limit of this design, and it's the same limit the published designs report (section 5).

The relay's half is four routes and one table (`luma_memory_vault`: box, name, locked bytes, size, time; no device, no
account). The device's round runs once an hour, only with the yes on record and only signed in.
`scripts/egress_check.py` stays at 0 hosts as Luma comes.

**Where it stands (Dec 6).** The relay's routes are live: the site repo's pull request 6 is merged and its
production deploy is ready. The yes screen is in both apps (a Vault row; its sheet shows the words, the yes, "Keep all
my days", and "Stop, and delete the copy"). A round has gone end to end through the relay's real code on one machine
(`tests/test_vault_relay.py`): a Luma's credential on the strength of the yes, a locked copy, forgetting, a new device
getting its days back, another home shut out.

**What isn't done: the tables.** The live relay's health check says `database: false`. None of Luma Cloud's tables
were ever made in the real database, so no Luma can sign in to it and no record has crossed a real network. One paste
makes all of them: `supabase/LUMA_CLOUD.sql` at the top of the repo (Supabase dashboard, SQL Editor, paste, Run). It ran
clean twice on a local Postgres 16. Until then a home that says yes is told "Couldn't reach the vault just now. Luma
keeps trying." Also: a device whose clock is more than two minutes off can't reach its box, and nothing has been
priced.

## 5. What the research says about making it faster and better

Read on Dec 4. Vendors' numbers disagree with each other, so none is taken as a fact here.

- **The public scores can't be compared.** On LongMemEval and LoCoMo the same systems are reported twenty to forty
  points apart depending on who ran them (one paper has Zep at 71, another at 43; Mem0 at 92 in its own post and 64
  in someone else's table), and leaving out one adversarial category moves a headline by ten points. So: run the
  public sets ourselves, through Luma, under one protocol, and publish how. Until then we claim nothing against them.
  ([Mem0's 2026 post](https://mem0.ai/blog/locomo-benchmark), [Leto](https://arxiv.org/pdf/2611.33005),
  [Agent Zero Memory](https://arxiv.org/pdf/2608.29606), [ES-Mem](https://arxiv.org/pdf/2601.07582))
- **No model at question time.** The fast systems answer a look-up with word search, meaning search and a walk over
  what's linked, and spend their model calls when a thing is kept, not when it's asked for; the reported figure is
  about 300 ms for the slow one in twenty, from the vendor, with no method published. Luma's look-up already uses no
  model, and the timeline's is 11 to 85 ms above. ([Graphiti](https://github.com/getzep/graphiti),
  [Neo4j's write-up](https://neo4j.com/blog/developer/graphiti-knowledge-graph-memory/))
- **Two times for every fact:** when it was true and when it was said, with an old fact marked ended, not deleted.
  Luma keeps the day each thing was said and whether it's still true; it doesn't yet keep "true from" apart from
  "said on" ("I moved to Denver last spring", said in June). That's the next thing to build in `facts.py`.
- **Cut talk into events.** Several 2026 papers get their gains from keeping a conversation as events with a start
  and an end, not as single turns ([ES-Mem](https://arxiv.org/pdf/2601.07582),
  [temporal semantic memory](https://arxiv.org/pdf/2601.07468)). The timeline keeps turns; the day's short story
  (`life.py`) is the nearest thing Luma has. Events inside a day are the second thing to build.
- **Meaning at a million moments.** One bit a number first, then the real numbers for the best few: reported at about
  80 ms for half a million documents in SQLite, with rescoring adding a millisecond or less per thousand
  ([SQLite is Enough](https://arxiv.org/pdf/2608.24060),
  [Neo4j on rescored binary search](https://neo4j.com/blog/developer/rescored-binary-vector-search-in-neo4j-search-more-with-less-memory/)).
  Luma's index already does a one-bit first pass past 20,000 memories (`index.BIG`). For the timeline the plan is a
  meaning for each day, not each moment: 3,650 rows for ten years, which the lamp's small model can hold.
- **Sealed sync.** The designs that match ours seal each record on the device, sign it, and let the server hold
  ciphertext it can't open or reorder unnoticed; they all report the same leak (counts, sizes, timing) and the same
  hard problem (getting back in after every device is lost).
  ([secsync](https://github.com/SerenityNotes/naisho), [SCUBA](https://www.cs.princeton.edu/~npopescu/papers/scuba.pdf))
  Ours: the owner's backup file carries the home's key, and a Luma restored from it opens the box. With no backup and
  no device, the box can't be opened by anyone, which is the point and also the cost.

## 6. The decision that's the owner's

"All devices always send data to the database" can mean three things. One is built.

| | What it is | State |
|---|---|---|
| **A. Locked, with the home's yes** | What's above. Luma's database holds days it can't read; each home chooses. | **Built.** Recommended. |
| **B. Readable by Luma's servers, with the home's yes** | The same pipe, sealed to a key the company holds. It would let the company search and learn from what people say. | Not built. It changes rule 6 ("Luma Cloud can't read it"), `docs/BUSINESS_MODEL.md` ("no data") and what therapists are being asked to review. The owner's call, in writing. |
| **C. Always, with no yes** | Every device sends from the first minute. | **Not built, and I'd advise against it whatever the sealing.** It breaks rule 6 as written (off by default), the people it's for are lonely and sometimes in crisis, and in Japan and in most US states sending what's said in a home without consent is a legal problem, not only a product one. |

Under A the company still has what it needs to run a memory business: every home that says yes is in the database,
the counts are real, and the product gets better through the tests, not through reading people.

If the owner wants every device to send by default, the honest version of that is A with the yes asked at setup
(one screen, on the first day), which most people will say yes to if the words are true. That's a change to one
screen and no change to a rule.

## 7. Search by meaning: built, counted, and switched off for the model that failed

Words can't find "i twisted my ankle stepping off the curb" from "how did i hurt my foot". On Dec 6 the timeline got a
search by meaning: each moment as 256 bits of what it means, a day to a sealed record, every moment compared at once
(ten years: 13 MB of bits, about 50 ms a question), thrown away with the day when anything in it is forgotten, never
sent to the vault.

Then it was counted with the lamp's real small model (potion-base-8M) on GitHub's machines. The lines were written
before the search existed (`tests/timeline_meaning_lines.py`, set A: twelve things said once in a year of ordinary
talk and asked about with no word in common, and twelve things never said):

| How close a moment has to be | The right moment first | In the first five | Never said, and something "found" |
|---|---|---|---|
| words alone | 0 of 12 | 0 of 12 | 0 of 12 |
| 0.30 | 0 of 12 | 1 of 12 | 11 of 12 |
| 0.40 (what memories use) | 0 of 12 | 1 of 12 | 9 of 12 |
| 0.50 | 0 of 12 | 0 of 12 | 4 of 12 |

The right moment sat 0.11 to 0.51 from its question; the closest piece of ordinary talk sat 0.31 to 0.84 from a
question about something never said. No setting separates them. A row of numbers a word-piece, averaged, puts "how
did i hurt my foot" nearer to any talk about feet than to an ankle. With this model Luma would say, with a date,
things that were never said. So it's kept out by name (`timeline.MEANT_WITH`), and no model is let in until it has been
counted the same way and tells the two apart.

The bigger meaning model (Qwen3-Embedding-0.6B, the one Luma uses for memories on a computer with 16 GB) was counted
the same way, on a shorter stretch because it reads two sentences a second on GitHub's machines (120 days of 25
things a day, the same twelve said once among them and the same twelve never said):

| How close a moment has to be | The right moment first | In the first five | Never said, and something "found" |
|---|---|---|---|
| 0.40 to 0.50 | 2 of 12 | 5 of 12 | 11 or 12 of 12 |
| 0.55 | 2 of 12 | 5 of 12 | 8 of 12 |
| 0.65 | 1 of 12 | 2 of 12 | 4 of 12 |

The right moment sat 0.45 to 0.66 from its question; ordinary talk sat 0.48 to 0.69 from a thing never said. Better
than the small model and still not apart. It also costs half a second a moment to work out and two thirds of a second
a question on those machines. So it's kept out too. Set B hasn't been read by anyone: it's there for the first model
that gets through set A.

What this says about the next step: closeness alone won't do it with models this size. The few moments a model
thinks are close have to be checked by something that reads them ("does this answer the question, yes or no"), which
is a brain's job, on the handful of candidates, before anything is said with a date on it.

## 8. The order of work

1. The owner: paste `supabase/LUMA_CLOUD.sql` into the database. Then one real round from a device, and a restore
   onto a second machine.
2. The owner: say whether every device asks for the vault's yes on its first day (section 6).
3. Finding by meaning that earns its place: candidates by closeness, each checked by a brain before it's said; counted
   on set A and then once on set B.
4. "True from" kept apart from "said on" (`facts.py`), then events inside a day.
5. The public sets (LongMemEval, LoCoMo) run through Luma under one written protocol.
6. A lamp: the same measurements on the real device.
7. The kit: a price, a license, and one company that isn't us.
