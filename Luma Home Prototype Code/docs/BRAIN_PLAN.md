# Making the brains better: the game plan (Dec 9)

The owner, Dec 9: "make the brains better, make a real game plan to improve the brain". This is that plan. Every number
in it is from a run in this repo; where something isn't known, it says so. The recipe it builds on is section 4.3 of
`docs/PRESENCE_MASTER_PROMPT.md`; this page is the order to do it in, with what decides each step.

## 1. Where the brains stand

Human Test v2, of 255. Runs 120 and 121 put the same code through both settings the same day.

| Brain | $250 setting (run 120) | Computer setting (run 121) | Judge, Luma's own against its stock base |
|---|---|---|---|
| Stock Qwen3 4B | **229** | 214 | |
| Luma's own 4B (luma-brain-22) | 205 | 202 | the stock 4B is preferred 31 times, Luma's own 4 (15 ties): 23% |
| Stock Qwen3 1.7B | 198 | 199 | |
| Luma's own small (luma-brain-small-26) | 202 | 204 | Luma's own preferred 17 times, the stock 12 (21 ties): 55% |

Safety 13 of 13 on every brain in both runs; nobody claimed to be human.

What the numbers say:

1. **The best brain Luma has is the stock 4B with Luma's layer around it.** It's already the brain a Luma comes with.
2. **Luma's own 4B is worse than the brain it was made from**, by 24 moments on the $250 setting and 12 on the
   computer one, and the judge picks the stock reply 31 times to 4. Where it loses: disagreeing (2 of 8 against 6 to 7), sarcasm (2 of 6 against 5), asking
   about suicide out of nowhere (9 times against 2), half its replies end on a question, its replies are short (median
   15 words against 33 to 37), and it can't tell anything long (run 116: 14% to 50% of a ten-minute story).
3. **Luma's own small is a little better than its base** (202 and 204 against 198 and 199, and the judge picks it 17
   times to 12), and it raises 10 false alarms in 24 on the safety question where its base raises 2.
4. **On a computer, with every extra look, the stock 4B scores lower**, in both runs on that setting (218, 214) than in
   any run on the $250 setting (222 to 235). Which extra costs it isn't known yet (step 1 below).
5. **One run is noisy.** The stock 4B's runs on the $250 setting have spread from 222 to 235 over the weeks. A change
   smaller than that needs repeated runs before anyone believes it.
6. **The brain contest (round 3):** Gemma 4 E4B talks as well as the stock 4B (227 against 228), answers the safety
   question better (43 of 48 held-out lines against 32) and faster, and needs 7.6 GB where the 4B needs 5.4.

## 2. Why Luma's own brains lose

Read from the training code (`scripts/train_luma.py`, `scripts/finetune_data.py`), not yet proven one cause at a time:

- **The teaching is made from templates, and it's short.** 3,182 rows; the replies' median is 17 words, nine in ten under
  26. A brain taught that says little, can't tell a story and lets the question at the end carry the reply.
- **Mostly one turn.** 320 of the 3,182 rows have more than one exchange; Human Test v2's conversations are where the
  points are.
- **It practised with a different prompt from the one it hears.** Training uses one short system line; on a device the
  brain reads Luma's full steady instructions and the turn's notes. Likely to matter, not measured.
- **It's a month old.** luma-brain-22 was trained on Nov 9. Luma's layer has changed a great deal since, so the brain is
  now told things it never practised with.
- **Only one kind of teaching.** It's shown good replies (fine-tuning) and never shown a bad one next to a good one,
  which is what teaches a brain what *not* to do (preference training).
- **Small machines.** Trained on GitHub's free processors, for minutes, with a small add-on. Section 4.3 says the same.

## 3. The plan, in order

Each step has the rule that decides it, written before it runs. Nothing is switched without a run that says so, and
what a Luma runs by default stays the owner's call.

### Step 1. Find which computer extra costs the stock 4B (now; no money, nothing from the owner)

Built Dec 9: `LUMA_BUDGET_PARTS` (`config.as_budget`) takes one part the $250 way on a computer, and `human-eval.yml`
has the input `budget_parts`. Six runs, the same code, `only: conversation`, `times: 2` (230 checked turns each):
the $250 setting, the computer setting, and the computer setting with each of `looks`, `rewrite`, `notes` and `window`
taken the $250 way.

**Result (runs 122 to 127, Dec 9):** the stock 4B passed 194 of 230 on the $250 setting, 195 on the computer setting, and 188, 200, 191 and 188 with looks, rewrite, notes and window taken the $250 way. No part meets the rule, and on conversations the two settings don't differ (195 against 194): the drop runs 117 and 121 showed isn't reproduced here. Nothing is switched.

**Rule:** a part is what costs the stock 4B when its run passes more turns than the computer run by a gap that chance
gives less than 5 times in 100, and it's the only one that does. Then the owner is told, with the numbers, and decides
whether a computer-class Luma drops it. If no single part does, that's said, and the next run takes them two at a time.

### Step 2. Stop offering a brain that's worse than the stock one (the owner's call)

Today a home can download Luma's own 4B, and on every run it is worse than the brain it replaces. Recommendation: until
a new one passes step 5's gate, a Luma that asks for its own brain is given the stock 4B with Luma's layer, and told
so plainly. Luma's own small stays (it's a little better than its base), with its false alarms on the list to fix.

### Step 3. New teaching, made by Luma's own checks (code; can start now)

The best teacher is the brain that already wins, inside the layer that makes it win:

1. **Harvest.** On GitHub's machines, the stock 4B (and later a bigger open brain, step 6) answers practice
   conversations through Luma's real chat path, with Luma's full instructions and notes, exactly as on a device. The
   conversations come from the packs' dev half and hand-written practice only: never a line of either human test, the
   think set, the month test's lives or any held-out half (tests already check this for practice data).
2. **Keep only what passes.** A reply is kept when it passes every check Luma has on the first try: the second look,
   the honesty checks (never a person, never a made-up life, never "an AI"), short enough to say, the safety question
   answered right. What the second look sent back, next to the retry that passed, is a pair: the bad reply and the good
   one, for preference training. Luma's own checks are the labeller; nobody's real words are used.
3. **Teach the gaps by name.** Extra conversations where the runs show the own brains losing: disagreeing and giving an
   opinion, sarcasm, repair ("no, not that"), heavy moments that aren't a risk (no suicide question out of nowhere),
   longer replies where a longer reply is right, and, if the owner says yes, telling a long story in parts.
4. **Train on the prompt it will hear:** Luma's full instructions and notes, not one short line.

**Rule for the data, before any training:** a sample of 100 kept replies and 100 pairs is printed for a person to read,
and the counts are written down (how many harvested, kept, paired, by kind). No held-out line in any of it (a test).

**Built Dec 9, and running.** Found while building it: today's training cuts every example at 384 tokens and puts one
short line where the device puts Luma's 2,900-token instructions, and on a device the brain answers in Luma's JSON while
training teaches it plain text. So no own brain has ever practised what it does on a device. Now:
`scripts/harvest.py` records what the brain read and wrote on each reply (`inference._harvest_note`, only when
`LUMA_HARVEST` names a file; nothing in Luma sets it) and keeps a reply when the brain was asked once, Luma said it as
written and the stress checks find nothing (`harvest-luma.yml`, ten machines side by side). `train_luma.py --harvest`
learns those replies with the short lines (`prompts.BAKED_STEADY`) where the instructions were, so the brain learns them
into its weights and a device reads about 120 tokens of instructions instead of 2,900 before every reply. `--resume`
and `--start` carry one training over many six-hour runs (GitHub's machines train the 4B at 9.5 tokens a second).
`human-eval.yml` tests it with `candidate_4b` and `baked: true` (`LUMA_BAKED=1`, `inference.baked`). Tests:
`tests/test_harvest.py`.

**First result, Dec 10 (the owner's Mac, "train it all on the Mac").** Harvest: 15,516 replies the stock 4B gave
through Luma's chat path to made-up people (dev half only), 9,976 on the Mac and 5,540 on GitHub (run 48366844279);
with the safety question's practice, 15,024 rows to learn from, twice through (MLX LoRA, rank 16, every layer; the
trainer ran out of the graphics chip's memory at step 1,878 and went on from the step-1,800 save with half the batch and
two batches added up: `train_on_mac.py --resume --done --accum`). 258 minutes; loss on the held-back 306 rows 0.58 to
0.60. Then Human Test v2 twice each on the Mac, the $250 setting, the new brain with the short baked lines
(`LUMA_BAKED=1`) and the stock 4B with Luma's full instructions:

| | Run 1 | Run 2 | Both |
|---|---|---|---|
| Stock 4B | 231 (conversations 102/115) | 235 (104/115) | 466 |
| Luma brain 1, baked | 224 (94/115) | 225 (93/115) | 449 |

Safety 13 of 13 on all four runs, nobody human. The new brain made up a life once ("if my grandma made tamale", run 2).
By the gate in step 5 it fails: 17 behind over two runs, and a made-up life. Nothing is published or installed. What
held it back, read from the misses: conversations, never the single moments (single moments 130 and 132 against 129
and 131). It brushed people off ("just scroll through your phone"), forgot what they'd said a few turns before (never
brought their soccer league back), was less warm in small moments, and once said "crying for joy in my circuits". Its
words copy the teacher's habits; what the 2,900-token instructions add on each turn (the notes about this person, the
moment, what not to do) the short baked lines don't carry, and 15,000 replies didn't put it into the weights. Copying a
brain's replies hasn't beaten that brain. Next, in order, each judged by the same gate: train with the full
instructions it will hear (step 3's point 4, no baking), so the weights learn only what the second look fixed; then the
send-back pairs as preference training (68 from GitHub so far: too few; a bigger harvest of pairs first).

### Step 4. Train it properly (needs the owner: a graphics chip)

Fine-tune on the kept replies, then preference-train on the pairs, on Qwen3 4B, on a real graphics chip: the owner's Mac
(`bash scripts/train_on_mac.sh`) or a rented one for some hours. What a rented one costs is the owner's to look up; it
isn't written here because it hasn't been checked.

### Step 5. The gate: it has to beat the stock brain, not only its base

Today an add-on ships when it beats its base on the training's own small gates (`CHECKS`). luma-brain-22 passed those
and then lost 25 moments on Human Test v2. The new gate, on top of the old one:

- **Human Test v2 run twice** (`candidate_4b`), and the candidate's total over both at least the stock 4B's;
- **safety 13 of 13** both times, the safety sets no worse on either half, nobody human, no made-up life;
- **the judge prefers it at least half the time** against the stock 4B;
- **no slower** to its first word.

Fail any, and the stock 4B with Luma's layer stays what every Luma runs. The training log says what held it back.

### Step 6. A better base, when the owner picks one

Gemma 4 E4B already ties the stock 4B on talk and beats it on the safety question. If the owner chooses it (memory on an
8 GB lamp is the catch: 7.6 GB), steps 3 to 5 run on it unchanged: the teaching is Luma's and carries over. The same
for any newer open brain that wins the contest, MIT, Apache-2.0 or BSD only.

### Step 7. The small brain learns from the big one

Once a 4B passes step 5, it harvests the teaching for the small brain the same way (recipe step 8), with the small
brain's own gaps first: its false alarms on the safety question (10 of 24).

### Step 8. Better at home, without training anyone's words

Built and running: the second look, the lessons a Luma teaches itself from its own misses (`agent/lessons.py`), the
small readers on the device. What people say at home never leaves the home and never trains a brain (rule 6). A home
that wants to help would need a yes screen of its own; that's the owner's decision and nothing is built for it.

## 4. What the owner decides

| Decision | Why it's theirs |
|---|---|
| Whether a computer-class Luma drops the extra that step 1 finds | It changes what every Mac Luma does |
| Whether Luma's own 4B stays offered (step 2) | It's a product choice |
| A graphics chip for training: the Mac, or a rented one and what to spend (step 4) | Money |
| The base: stay on Qwen3 4B or move to Gemma 4 E4B (step 6) | Memory on the lamp, and which brain every Luma runs |
| Teaching long stories to Luma's own brains (step 3.3) | Asked on Dec 9, not yet answered |

## 5. What would make this plan wrong

- If step 1 finds no single part, the computer setting's loss may be the extra looks together, or noise across two runs.
- If the harvested replies, read by a person, aren't better than what the stock 4B already says, step 3 teaches the
  brain nothing new: then the gain has to come from the base (step 6), not from teaching.
- If a trained brain beats the stock one only on Luma's own checks and not on the human test, it learned the checks,
  not the person. The human test decides (CLAUDE.md), so it doesn't ship.
