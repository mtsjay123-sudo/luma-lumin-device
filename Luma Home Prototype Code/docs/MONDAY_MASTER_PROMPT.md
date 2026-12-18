# Monday master prompt (Dec 21): fixes, the agent swarm, and a profitable ship

The owner, Dec 18: "start Monday, make your master prompt, then schedule all this for Monday and start the agent swarm
again on Fable, nothing else." Nothing below runs before Monday. Every agent runs on the Fable model.

Read first: `CLAUDE.md` (its rules bind every agent), `docs/GAME_PLAN_DEVICE_FIRST.md` (the owner's plan of Dec 18),
`docs/WHAT_LUMA_GOT_WRONG.md`, `docs/EVERYTHING_LUMA_DOES.md`, `docs/BUSINESS_MODEL.md`, `docs/PREORDER_PLAN.md`.

## What the owner asked for (Dec 16 to 18), every item

From their first real talk with the Mac app and their messages since:

1. **Agentic, for real.** "It does not act as an agent." Luma works through its own app's pages and tools by being
   asked: goes to a page, adds and changes things there, flips the switches a sentence may flip, never dead-ends
   with "turn it on yourself". Not "all one chat": everything in sync.
2. **Real tasks happen and are true.** A timer asked for is set; Luma never says it did something it didn't; follow-ups
   stay on the same action. (Started Dec 16: `agent/acts.py`. Owed: a lasting record of every action, plan step 1.)
3. **"Log into Google from the browser"** brings the Browser up in front of them on that site and Luma gets to work.
4. **Hearing.** Fewer wrong words; take the best guess from the talk so far; ask a short question when unsure.
5. **Voice isolation.** Don't answer the person in the background or room chatter that isn't for Luma; never ignore
   someone telling Luma a story about other people.
6. **Fluid talk.** It stops when they talk (barge-in); the first sound comes fast; it doesn't cut them off.
7. **American English first, lots of slang.** Plenty of everyday words and slang so talk is fluid; consider teaching
   the brain the words (a training round) once the data exists.
8. **"Remove all random restrictions."** Read with CLAUDE.md: the rules there (crisis net, kids mode, the owner's yes,
   privacy, licenses) stay; everything else that blocks an ordinary ask is fair game. Each agent lists any refusal it
   met that isn't one of those rules, and the coordinator removes it.
9. **Every tab effortlessly simple.** No dead buttons, no raw errors, one clear first step on each page.
10. **Better than A.I. Emma** (Nuance Labs' "first Nuplex persona"): research it and say concretely what beats it.
11. **Opensky in Luma.** Full agent mode on the computer, using Opensky (MIT, github.com/saadkamal/opensky, an
    open-source Skydive alternative), so the owner can use and test Luma working on its own.
12. **A profitable business and a product that's "super good" at ship**: section C.
13. **Small fixes seen in their screenshots**: the Home sheet listed their own Mac as an AirPlay speaker to "Sign in"
    to, and that button opened a Home Assistant page that doesn't exist on their network; a timer going off wasn't
    heard in the Mac app.

## A. The swarm: nine agents, all on Fable, each in its own worktree

Rules for every agent (paste with each brief): own git worktree, commit there with the session's attribution lines,
never push; don't edit CLAUDE.md or the two "what Luma does / got wrong" docs, end with a RECORD paragraph instead;
other agents share `runtime.py`, `server.py` and `desktop.js`, so keep edits there to small hooks calling your own
module; lines first (a built-on set and a second set counted once, both reported honestly); nothing from Human Test v2,
the crisis sets or any held-out half goes into `src/`; a new reader takes no human-test or crisis line; run only nearby
tests, never the full suite; huggingface.co isn't reachable from the cloud machine, so build with stand-ins and say what
wasn't tried; never touch the crisis net, safety readers, yeses/payments/passwords or kids mode.

| # | Agent | Job in one paragraph |
|---|---|---|
| 1 | Hearing | A bigger final-pass model (`small.en` on a computer, the small one on a lamp), loaded in the background and never blocking a turn; a hint to the recognizer from "Luma", the owner's name, their people's names and picked-up words; drop segments that are noise by Whisper's own scores and collapse a phrase said over and over; return how sure the hearing was; a heard (not typed) turn tells the brain a word may be wrong and to ask one short question when it can't tell (typed turns told nothing new: `told-diff` 0 of 269); misheard forms of "Luma" at the start are its name; `scripts/hearing_eval.py` for word error rate per model on the owner's Mac. |
| 2 | For me or not, and whose voice | `audio/forme.py`: in an open conversation, mine always for Luma's name, an answer to Luma's question, an ask, and anything the safety readers read; not mine for babble, talk addressed to someone else by name, a far quiet voice; unsure answers as today. Zero stories told to Luma may be dropped. The page shows a dropped line greyed with "That was for me". Plus `audio/voices.py`, a voice-print frame with no model in it (like `faces.py`), off until the owner taps "Learn my voice", and `docs/VOICE_ISOLATION.md` with license-checked model candidates. |
| 3 | Talk flow | In the desktop page: barge-in (Luma's audio stops within about 150 ms when they start talking, queued speech dropped, `/api/interrupt` told, their first word kept by a pre-buffer, Luma's own echo never counts); speech a sentence at a time so the first sound comes before the reply is finished; turn-ending pause shorter after a finished sentence, longer after "and", "because"; the `open=1&level=&since=` contract with agent 2. Real-browser tests with a fake microphone; measured timings. |
| 4 | Agentic app | Map every page and sheet of the desktop app (what a hand can do, what a sentence can do) into `docs/APP_BY_VOICE.md`; `agent/appwork.py`: go to a page ("goto" on the result, the page follows), add/change/remove goals, ideas, projects, library items, memory cards, people, chats through the same functions the buttons call (removals asked first); flip the switches a sentence may flip, never the never-list (payments, passwords, locks, kids mode, reset, vault, home-to-home, pairing, "click and type"); every "it's off, turn it on in the app" reply becomes "want me to turn it on?" and a yes does it and the ask. |
| 5 | Browser | Find the real cause of "log into google from the browser" opening nothing; make the Browser view come to the front on that site with Luma's work visible; signing in strictly by rule 5 (saved sign-in and open passwords: typed; none saved: the sign-in page is open for them, never a password asked in chat); Google's person checks handed over; their own sign-in kept so it's done once; "from the browser" is where, never the site's name. |
| 6 | Slang | At least 2,500 real American everyday words and slang (respellings, how a recognizer writes them, meaning, register, an example), drafted by cheaper helpers and every entry checked; `slang.spoken_terms()` for agent 1's hint; heard-words rebuilt; 40 + 40 ordinary sentences with words like "bet", "fit", "mid" that must not be read as slang; words with a dark meaning listed for the safety readers, never added as harmless. |
| 7 | Timers, Home sheet, tabs | A timer or alarm going off rings in the desktop page (Web Audio, nothing fetched), a card with Stop over any view, a countdown pill while one runs, also with the window hidden; the Home sheet never lists this very computer, and never opens a Home Assistant page when none answers on the network (one plain line and "What's that?" instead); walk every tab in a real browser and fix dead buttons, raw errors and empty pages with no first step; a test keeps it so. |
| 8 | A.I. Emma | Research Nuance Labs' Emma (nuancelabs.ai), what users praise and complain about, with sources; compare with Luma; a ranked list of 8 to 12 concrete behaviours Luma needs to beat it for an American who talks to it every day. Research only. |
| 9 | Opensky full agent mode (and section A3's never-stop list) | Read Opensky (MIT; fetched Dec 18 into its own folder, commit e94a0f1; fetch again from github.com/saadkamal/opensky into a new empty folder, never run its scripts). Write `docs/OPENSKY_IN_LUMA.md`: how its Mac control, screen map (pointing at buttons), review/approval step and goal loop work, and which parts Luma's desktop companion should take. Then build Luma's full agent mode on the computer from them: given a goal ("book the cheapest flight to Denver", "clean up my downloads"), Luma looks at the screen, plans, acts step by step and shows each step, using Luma's local brain only (the cloud brain stays parked), with rule 5 over every step (anything sent, bought, posted, typed into a sign-in or deleted waits for their yes; payments keep two verifications), stop by voice at any step, off until the owner switches it on, never in kids mode. Copy only MIT code, keep its license notice. Tested with a stand-in screen in the cloud and for real on the owner's Mac by the coordinator. |

**Coordinator (Fable) after the agents report:** merge each worktree onto `claude/hopeful-feynman-z2294x`; run the full
suite; re-accept the app-walk pictures once if screens changed on purpose; run Human Test v2 and `only: sets` on real
brains for anything that changes what a brain is told; put the build into `Luma.app` on the Mac Studio and try every
item of the owner's list there with real speech; write the RECORD paragraphs into CLAUDE.md and the two docs; report to
the owner in short plain lines with what works, what doesn't, and what's theirs to decide.

## A2. The first priority: the most human voice, beyond A.I. Emma (the owner, Dec 18)

"We want to make sure we have the most human voice outpacing our competitor A.I. Emma ... hyper realism. A.i Emma is
really good, we have to surpass." The voice people hear is the speech model and how Luma times it, not the brain. A
tenth agent on Fable, and the coordinator's first job on the Mac:
- Listen to Emma first (Nuance Labs' own published demos) and write down what makes it sound human: breaths, laughs,
  "mm-hm" while you talk, timing, overlapping, warmth.
- Put every voice model the license rule allows (MIT, Apache-2.0, BSD for code and weights; read each) side by side on
  the same lines, blind, for the owner's ear: today's Chatterbox-Turbo (their pick twice), Qwen3-TTS through MLX Audio,
  and any newer open model found that week; then the best of them on the Jetson, timed.
- What Luma already does to sound human (`audio/speakable.py`: pauses, a thinking sound, a breath; `backchannel.py`;
  the first clause spoken early) is turned up and judged by ear in a real conversation, not on single lines.
- The owner's ear decides, on a blind page, like the voice picks of Nov 21 and Dec 4.
- **Luma's own ear (the owner, Dec 18: "you have a listening feature, figure out what it sounds like").** Luma can hear,
  so it can listen to Emma and to itself and measure the difference instead of guessing. Build `scripts/voice_ear.py`:
  it takes recordings (Emma's public demos, saved on the Mac; each candidate voice saying the same lines; recordings of
  real Luma conversations) and measures, with Luma's own hearing and plain signal maths: words a minute and how it
  varies, pause lengths (inside a sentence and between turns), breaths, laughs and "mm-hm"s, how much the pitch moves
  and how it falls at the end of a line, loudness and its swell, how fast a reply starts after the person stops,
  overlaps (talking while the person is still finishing), and the words it hears back (does the voice garble). It
  prints Emma's profile beside each Luma voice's, and how far each is from Emma's on every measure. That tells the
  voice agent what to change (more pauses, a breath before a long line, a slower start, a warmer end) and shows when a
  change moved Luma closer. The numbers guide; the owner's blind listen still decides. Emma's recordings are kept only
  on the Mac for measuring, never put in the repository or used to train anything (they're Nuance's).

## A3. Luma never stops until every task is done (the owner, Dec 18: "make a feature that never stops until all tasks are done, no solution, find one")

**In the product.** A task Luma takes on (a goal, several asks in one breath, full agent mode on the computer) goes on a
list it keeps until each item is done and checked, not just tried. Each item has its lasting record (game plan step 1):
what was asked, what Luma is doing, what it tried, what the result really is. When a step fails, Luma doesn't stop and
doesn't report the error: it tries the next way (another route, another app, the browser instead of a connector, a
smaller step), up to a limit per item, and says in a line what it's trying. It stops only when: everything is done and
checked; the owner says stop; or a step needs the owner (a yes under rule 5, a sign-in, a payment's two verifications,
a "not a robot" box), and then it asks once, plainly, and picks the list up again the moment they answer. Unfinished
lists survive a restart. Never in kids mode; never past a rule in CLAUDE.md; a step that keeps failing every way is
reported with what was tried and the one thing that would unblock it. Shown in both apps as a checklist that fills in.
Tests: a stand-in world where the first way fails and the second works (it must find the second); one where every way
fails (it must stop and say what it tried, never loop forever); one that needs a yes (it waits, then resumes).

**In Monday's work itself.** The coordinator runs the same way: it keeps a checklist of every item in this file, and
doesn't end until each is done and verified or honestly blocked on the owner. If the usage limit stops the agents, it
resumes each from where it stopped once the limit resets, instead of starting over; if an approach fails, it tries
another before calling anything blocked.

## B. Fixes owed before shipping (from the game plan and the record), most felt first

1. Every action recorded and verified before Luma says it's done; follow-ups on the same action (plan step 1).
2. Hearing right in a real room; asks when unsure (agents 1, 2).
3. Barge-in and fast first sound (agent 3), then measured on the device.
4. Agentic across its own app and the computer (agents 4, 5, 9).
5. The device decides the brain and speech stack. **Luma Home (not Mini) is the target**, and its build plan
   (`hardware/README.md`) already names the computer: **NVIDIA Jetson Orin Nano Super developer kit, 8 GB**: a 6-core
   Arm Cortex-A78AE processor, a 1024-core Ampere graphics chip with 32 tensor cores (NVIDIA's figure: 67 TOPS, sparse
   INT8), and 8 GB of LPDDR5 memory shared by the processor and the graphics chip, with a 256 GB NVMe drive. So the
   brain, the hearing and the voice all share those 8 GB. What follows from it, to be measured on a real one: Qwen3 4B
   at Q4 (about 2.5 GB of weights, plus its context) is the brain to try first, with the 1.7B as the fallback the $250
   setting already assumes (Gemma 4 E4B is not being used: the owner, Dec 18); Whisper
   `small.en` and the classic voice (Kokoro) are small; Chatterbox-Turbo through PyTorch has to run about four times
   faster than on GitHub's machines to be used (CLAUDE.md, the voice row). Measure on the Jetson: time to first sound,
   listening while speaking, memory with STT + Qwen + TTS loaded together, and heat over an hour. Luma has never run on
   a Jetson yet (`docs/DEVICE_SETUP.md`), and the Jetson's price (reported up from $249 to $399) is checked in section C.
6. Apple Developer Program signature (so macOS keeps its yeses and other Macs open the app): the owner's purchase.
7. Luma Cloud's tables (`supabase/LUMA_CLOUD.sql`, one paste by the owner).
8. The phone apps built once in Xcode and Android Studio; how membership is paid in the stores (the owner's decision).
9. Therapists' review of romance, the meds tone and the safety replies.
10. A first lamp built and tried: wake word, ring light, voice on its graphics chip.

## C. A profitable business (every number marked known, ours or assumption when written up)

- **Cost of a lamp**: re-cost the parts list with today's Jetson price (reported up from $249 to $399 in July 2026,
  which would put parts above the $549 price; check it first) and price a cheaper board for a base model.
- **Price and model**: lamp price, then a membership in the store apps (Apple and Google take their share); what a
  member costs us a month is close to nothing because the brain runs at home, so the membership is margin: price it on
  what it adds (more memory room, the vault, updates, support), never on minutes talked; no ads, no data sold.
- **Break-even**: units and members needed given the build cost and the pre-order plan's dates and kill points.
- **Why people pay over A.I. Emma**: private (nothing leaves home), a real device in the room, it does real tasks, it
  remembers them for years.
- Deliverable Monday: `docs/SHIP_MASTER_PROMPT.md` with these numbers worked out from `docs/BUSINESS_MODEL.md` (whose
  sums are tested by `tests/test_business_model.py`), published for the owner, with the decisions that are theirs.

## How to start it Monday

Say "start Monday's plan" in this conversation (or in a new one on this repository): the coordinator reads this file,
launches the nine agents on Fable with the briefs above (the full briefs of Dec 16 are in this conversation's history;
this table is their summary and is enough to start from), then does the coordinator's list.
