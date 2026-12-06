# Storage: like the storage page on a phone

Everything Luma keeps for someone lives on their device, sealed. This page says how much fits, what happens when it
runs out, how room comes back, how the database looks after itself, and what the cloud's one job is.

No brain is involved in any of it. It works the same on the $250 device, a Mac and a PC.

## What's built

| What | Where | Checked by |
|---|---|---|
| How much is used, how much fits, how much is left | `memory/storage.py`: `room()` | `tests/test_storage.py` |
| What's using the room, by kind: memories, chats, things Luma made, the diary, news, the browser's cache, everything else | `storage.usage()`; `Store.sizes()` | `tests/test_storage.py` |
| The biggest single things, each deletable by itself | `storage.biggest()`, `storage.remove()` | `tests/test_storage.py`, `tests/test_companion.py` |
| Quick ways to make room (old chats, old files, news, the cache, the diary) | `agent/memory_folder.py`: `space()`, `clean()` | `tests/test_memory_folder.py` |
| Forgetting memories: one, a kind, or the old ones | `memory_folder.forget()`; `Store.delete()` | `tests/test_memory_folder.py`, `tests/test_life_memory.py` |
| Deleting gives the room back to the device, for real | `Store.compact()`, `storage.tidy()` | `tests/test_storage.py` |
| The database checks itself and clears what was left behind | `Store.health()`, `Store.repair()` | `tests/test_storage.py` |
| A full device: nothing new is kept, nothing new is made, and Luma says so | `Agent.remember_fact`, `_keep_line`, `_room_to_make`; `storage.CANT_KEEP`, `CANT_MAKE` | `tests/test_storage.py` |
| Luma says "almost out of room" once, and "out of room" once | `Agent._storage_notice` | `tests/test_storage.py` |
| The storage screen on the phone and the computer | `GET /api/storage`; `control/web/phone/phone.js`, `control/web/desktop/desktop.js` (`openRoom`) | `tests/test_companion.py`; walked in a browser |
| The same screen away from home, sealed | `integrations/phone_app.py` (`storage`, `remove`); `storage.compact()` | `tests/test_storage.py` |
| The owner's own cap ("let Luma use up to 5 GB") | `storage.set_cap()`; `POST /api/storage/cap` | `tests/test_storage.py` |

## How much fits

The limit is the device's own storage. There's no count of memories to buy past.

- **Used** is what Luma keeps: the database, the files it made, the browser's cache. Room that deleting left inside
  the database counts as room again, straight away.
- **What fits** is what's used plus what's free on the drive, less 256 MB kept free so the device keeps working.
- **The owner's cap**, if they set one, is the limit instead when it's smaller.
- **Luma itself** (its brain and voices) is counted apart, the way a phone counts its system.

## The three states

| State | When | What Luma does |
|---|---|---|
| ok | There's room | Nothing |
| nearly | Under 200 MB left, or nine tenths of a cap used | Says so once, at a calm moment: "Heads up: I'm almost out of room..." |
| full | Nothing left | Keeps no new memories and makes no new files, and says so plainly when that happens |

**Full means full**, like a phone that can't take a photo. Asked to remember something, Luma says "I'm out of room on
this device, so I can't keep that yet. Make room in the Luma app, then tell me again." It never says "got it" for
something it didn't keep.

**What's never cut.** The conversation itself goes on. So do check-ins after a hard day and the safety net. A full
device still asks someone how they are tomorrow.

**How it's said.** Once for "almost", once for "out". It's news, never a pitch. It waits while they're hurting or
while Luma is talking, and it's never said in kids mode (rules 3 and 4 in `CLAUDE.md`). When there's room again it's
forgotten, so filling up a second time is news a second time.

## Getting room back

Nothing is ever deleted unless the owner chooses it.

1. **Quick ways**: chats older than 30 days, files Luma made over 30 days ago, the news it has read, the browser's
   cache (sign-ins stay), the diary.
2. **One thing at a time**: the biggest chats and files, biggest first.
3. **Memories**: one, a whole kind (People, Dates, Places...), or everything older than six months. Forgetting a memory
   forgets its key, what it meant and what was written from it (rule 6).

After any of these the database hands the freed pages back to the device (`Store.compact()`), so the file on the disk
is smaller, not just emptier. It's cheap: only the freed pages are touched. A database made before this is rewritten
once, the first time, to switch it over.

## The database looking after itself

- `Store.health()` asks SQLite whether the file reads back whole, and looks for anything left behind: a key with no
  record to open, or a meaning with no memory.
- `Store.repair()` clears what was left behind, rebuilds the indexes and gives the spare room back. It never touches a
  record that still has its memory.
- Deleted content is overwritten (`secure_delete`), and a forgotten memory's own key is destroyed, so no copy opens
  again. A test reads the raw file and checks the words are gone.
- The storage screen shows the check every time it opens: "Checked just now. All good."

## A backup they keep

Everything Luma keeps is one sealed database and the one key that opens it. A backup is both, in a single file,
sealed again under a passphrase only the owner knows (`src/luma/memory/backup.py`). Without the passphrase the file
reads as noise, so it can sit on a USB stick or in someone's cloud folder and say nothing. Luma sends it nowhere: it's
written where they say.

    python scripts/backup.py make  ~/luma-backup.luma      # asks for a passphrase, twice
    python scripts/backup.py look  ~/luma-backup.luma      # when it was made and how many records, nothing restored
    python scripts/backup.py restore ~/luma-backup.luma    # onto a Luma that has met nobody

- **What's in it:** every memory, check-in, list, reminder and setting, how to be with them, their passcode's hash,
  and any sign-in they sealed.
- **What isn't,** and the backup says so when it's made: the files they gave Luma, the browser inside Luma and where
  it's signed in, and Luma's own code and models.
- **The passphrase** has to be twelve characters or four words. It's stretched with scrypt, so each guess costs real
  time. A wrong passphrase and a file someone changed are answered the same way, and nothing is written.
- **Restoring never writes over a home that's there.** A Luma with a key or anything in its database refuses: erase
  everything first, then restore. Afterwards the store's own check runs, and the record count has to match.
- A backup file is never written over either: a new one needs a new name.
- **In the computer app** (Settings, Back up everything; Dec 1): a passphrase typed twice, and the file goes to
  `~/Documents/Luma backups` (or wherever `LUMA_BACKUP_DIR` says), named by the day, with a number after it for a
  second one the same day. Only from the computer Luma runs on, never from a phone or a paired computer, never in
  kids mode. The passphrase is used once and dropped: it isn't kept, logged or sent back. Restoring is still the
  command above; the app doesn't do it yet.

Tests: `tests/test_backup.py`. Not built: restoring from the app, and backups on a schedule.

## The cloud's one job

**Luma thinks at home.** The cloud brain is parked: no brain in the cloud answers anything, with Luma Plus or with
the owner's own key (`brain.cloud_allowed()`, off unless `LUMA_CLOUD_BRAIN=1`). Everything it needs is still in the
code and still tested, so it can come back the day it's wanted. `tests/test_home_brain_only.py` checks that nothing
reaches it.

**The cloud's one job is more room.** It isn't open yet, so Luma doesn't offer it: asked "can I buy more memory?", it
says there's nothing to buy and shows how to make room. `storage.more()` is the one place that decides, and it says
yes only when Luma Cloud's account answer carries `storage.available`.

What it has to be before it opens:

| Rule | What that means here |
|---|---|
| Off by default, on only with the owner's yes (rule 6) | A yes screen with its own words (what leaves, where it goes, what's kept, how to take it back), like the brain's had. Paying isn't the yes. |
| Luma Cloud can't read it | Things are sealed on the device before they leave, with a key that never does. Luma Cloud holds ciphertext and counts. |
| Forget means forget | Forgetting a memory at home deletes its sealed copy too. Taking the yes back brings everything home or deletes it, the owner's choice. |
| What moves | The heavy, old things first: chats, files, the diary. What Luma knows about someone stays at home, so Luma is the same Luma offline. |
| Nothing bought without a yes (rule 5) | The price is shown, the owner says yes, and the plan can be left any time. |

**Built on Dec 4, not deployed: the memory vault** (`src/luma/memory/vault.py`, the relay's
`api/_lib/luma-vault.js`, table `luma_memory_vault`; the whole picture is in `docs/MEMORY.md`). It keeps the first four
rows of that table:

- Off until the yes on its own screen (`vault.WORDS`, version 1; change a word and raise the version, so everyone is
  asked again). `vault.on` is the one place that decides.
- What moves is the timeline: every day of what was said, when "Keep it all" is the diary's setting. Each record is
  compressed, padded to a multiple of 2 KB and sealed with a key made from the home's own key (`Store.derive`); its
  name in the database is a keyed fingerprint. The relay holds bytes, a size and a time. It never holds a device or an
  account beside them: never add that column.
- Only the home can reach its box: every call is signed with a key made from the home's key, and the box's name is that
  key's fingerprint.
- Each round (once an hour, only with the yes, only signed in) deletes from the box what the home no longer holds, so
  forgetting at home forgets there. Taking the yes back stops sending at once and empties the box, on the next round
  if the relay can't be reached right then.
- A Luma restored from the owner's backup holds the same key, so it can open the box and take its days back
  (`vault.pull`, only onto a Luma that holds no days).

What the relay can still see: how many records a home has, about how big each is, and when each was written.

Where it stands (Dec 6): the relay's routes are live (the site repo's pull request 6, production deploy ready); the yes
screen is in both apps (a Vault row); a round has gone end to end through the relay's real code on one machine
(`tests/test_vault_relay.py`). Not done: the database's tables. The live relay's health check says `database: false`,
so no Luma can sign in and no record has crossed a real network. `supabase/LUMA_CLOUD.sql` at the top of the repo
makes all of them in one paste. Nothing is priced, and `storage.more()` still says there's nothing to buy. Tests:
`tests/test_vault.py`, `tests/test_vault_relay.py`, `tests/luma-vault.test.mjs` (from the top of the repo).

## Not done

- **More room in Luma Cloud.** The vault is built, its routes are live and its screen is in both apps; the database's tables aren't made (one paste: `supabase/LUMA_CLOUD.sql`), and it isn't priced.
- **A backup from the app.** It's a command today (`scripts/backup.py`); there's no button and no schedule.
- **Photos and video.** Luma doesn't keep them yet, so they aren't on the bar.
- **A device that fills up with other people's files.** On a shared computer the drive can fill for reasons that
  aren't Luma's. Luma then says it's out of room, which is true, but can't make room it didn't use.
