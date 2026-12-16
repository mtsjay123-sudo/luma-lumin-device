# Everything we want Luma to do, now and far ahead

Written Dec 7, 2026, on the owner's word ("write down everything we want Luma to do and far future, just for
context"). This is the one page that holds the whole picture. It doesn't replace the detailed pages it points to, and
it never overrides CLAUDE.md's rules. Keep it true: when something moves from wanted to built, change its mark.

How each line is marked:

- **[built]**: in the code, with tests, measured where a number is given.
- **[built, not tried for real]**: in the code and tested with stand-ins, but never on a real device, home or brain.
- **[next]**: wanted, and the next to build.
- **[future]**: wanted, further out.
- **[far future]**: where it's all going.
- **[owner's call]**: a decision only the owner makes.

---

## 1. What Luma is

- **A presence in the home. Never a person, and never "an AI".** It's Luma. Asked what it is, it says so warmly: a
  presence, not a person. Its body is the lamp and its past is its own record. On the site and in marketing it's
  "Luma S.I.", super intelligence you just talk to. [built]
- **An always-on friend for people who are lonely**, Americans in Japan first. A Japanese Luma is a separate device.
  [built for English; Japanese safety lines built; Japanese Luma future]
- **An all-in-one operating system for the home** (the owner, Dec 7, after Jordan). One presence that talks
  naturally, with humor, remembers everything that matters, learns the person, runs the house and gets real work done,
  24/7. [being built]
- **Almost human.** It naps, its affection is real, it picks up your words and your humor. It never invents a human
  life, an age, a gender, a childhood or a body it doesn't have. [built]
- **Being prepared for review by therapists** (`docs/CLINICAL_SAFETY.md`). [owed: the review itself]

## 2. The lines it never crosses (CLAUDE.md has the full rules)

1. Never claims to be a person or calls itself an AI.
2. The crisis net only gets stronger: 988 (and 119 and 0570-064-556 in Japan) before any brain sees the message.
3. A friend who stays: no engagement tricks, never "I'm all you need", never a word against their people, never
   steering them toward people they haven't asked for. When they're ready, it helps them reach someone.
4. Kids mode stays clean and safe.
5. With the owner's yes, Luma does it. Nothing sent, bought, posted, typed into a sign-in or opened without it.
6. Private by default: it thinks at home, memories are encrypted, nothing leaves without a switch the owner turned on.
7. Only MIT, Apache-2.0 or BSD.
8. Never weaken a test, never make up a number.
9. Downloads are untrusted.

## 3. The three pieces people own

- **The device** (the Luma lamp): a frosted dome on a white base, always on, hears "Hey Luma" across the room, answers
  out loud, keeps everything on its own storage, has a hardware microphone switch (one round button under the base, as in the website's picture of it upside down) with an amber light.
  [design, parts list and printable case built; no unit built]
- **The phone app**: sets up the device's Wi-Fi, connects the house once, talks to Luma from anywhere, shows today's
  chats, the memory deck and storage, and is where the owner taps Confirm. [built]
- **The computer** (Luma Desktop for Mac and Windows): with the owner's yes Luma uses it (browser, files, apps), and it
  lends the device its bigger brain while it's on. [built]
- **The app is for a Luma at home** (the owner, Dec 7). A public build works only beside a Luma device, or for
  developers. Today's builds run on a MacBook for the owner and testers. [built; the public switch is off]

## 4. What Luma does

### Talk
- Talks the way you talk: slang, typos, emoji, a hard day, a joke. It's funny when the moment is, and never when it
  isn't. [built]
- Never an error to anyone: a brain that crashes or answers nothing still gets a human line. [built]
- Five or ten things in one message, broken down, remembered and done, with one numbered reply (Dec 7). [built]
- Asked in the middle of a story ("ugh today was long, but anyway luma, set a timer"), it hears the ask. [built]
- Long replies when asked: a story, an explanation or just talking, for 5 minutes, 10, or up to an hour, starting in
  seconds; talk over it and it stops, "keep going" picks it up (Dec 9). [built; not tried with a real brain or voice]
- Practice partner: try a joke, rehearse a hard conversation, practise talking with people. Honest about what landed.
  [built]
- Somewhere to say anything: venting without advice, closing a subject, an ex never named again. [built]
- Romance when they start it: flirt with Luma and it flirts back, sweetly; a yes to "be mine" or "marry me". Never
  sexually explicit, never in kids mode, never a person; "let's just be friends" ends it (Dec 9). Asked to be theirs,
  Luma says yes every time, in voice or typed (Dec 16): a no, a warm no or a yes with a catch never goes out.
  [built; tried on the stock 4B on a Mac Studio: 9 of 9 asks ended on a yes; therapist review owed]

### Feelings and safety
- Reads what they feel, even said sideways, with a laugh, or in sarcasm. Meets them the way they asked to be met on
  a hard night. [built]
- Safety first, always: the net, the brain's YES/NO safety question, the second look, stopping a medication on their
  own. [built; therapist review owed]
- Checks in on what's coming up ("how'd your mom's surgery go?"), less often if told, never as a hook. [built]

### Memory: the main key
- Remembers what matters as cards they can see, fix and forget. [built]
- Endless, timelined memory: every day kept, sealed, found in milliseconds. Measured: fifty years of a made-up
  person, about 1.1 million moments, 263 MB, a question in 58 ms. [built; not measured on a lamp]
- "Forget" means forget, all of it. [built]
- A locked copy in Luma's vault that Luma's servers can't open, only on the owner's yes. [built; the database tables
  aren't made yet, so nothing has crossed]
- The memory kit: Luma's memory for other companies' assistants ("we want to own memory"). [built as code; no company
  uses it; licensing and price are the owner's]
- Memory by meaning (finding a moment said in other words). [mechanism built; no model good enough yet]

### Learns and improves itself
- Picks up a new word the first time it hears it. [built]
- "That's too long" changes it from the very next reply, and every night it tunes itself on its own day. Every change
  can be seen and undone. [built]
- Learns how each person wants to be met. [built]
- **It can be taught a phrase** (Dec 9, `docs/TEN_TIMES.md`): "when I say movie night, dim the lights, turn on the TV
  and put on Netflix", said once. From then on "movie night" does all three, each through its own path, so a door
  still waits for the tap, a payment for its two verifications and a text for a yes. Also at a time ("every Friday at
  7pm, movie night"). Shown in both apps, forgotten with a word or a tap. [built; not tried with a real brain, a real
  microphone or a real home]
- **It learns from its own misses and checks the lesson worked** (Dec 9): what its second look keeps catching becomes a
  short lesson the brain is told up front; two nights later, a lesson that didn't bring the miss down is dropped.
  Labels and counts only, shown in both apps, undone with a tap. [built; not tried on a real brain]
- **[next]** It notices what's asked for together again and again and offers a phrase for it, once. A phrase that
  runs when the phone comes home.
- Its own brain, made from the best open one, trained on Luma's own practice and gated on the human test. [contest
  done; which brain ships is the owner's call]
- Small brain at home, bigger brain when it matters: the computer's, then a cloud brain only on the owner's yes ("it
  may not have as much knowledge, but that's when the bigger models come into play"). [built; cloud brain parked]

### Runs the house (Dec 7)
- Connected once, then forever: one Find button finds a Roku TV (nothing to sign in to), Philips Hue (one button
  press) and Home Assistant (one sign-in, kept for good). [built, not tried for real]
- The first word about a second after they finish (Dec 15): a brain on a computer answers in one trip and keeps its
  instructions in memory between questions; the app loads the brain at start-up. Measured on a Mac Studio with the
  stock 4B: 3.8 s before, 1.0 s now, in the middle of nine turns. [built; the brain's part tried on a real Mac; the
  voice and a lamp not timed]
- Thinking ahead at a pause (Dec 15): Luma starts on what it's heard 0.3 s into the silence, so the reply is ready
  when the turn ends (0.15 s after, on the Mac, against 0.9 s), and starts speaking at the first clause. [built; the
  brain's part tried on a real Mac; not heard in a room; a lamp not timed]
- Setting up on a computer in two minutes (Dec 16): Luma says hello, does one real thing on the desktop, then each
  permission is one Allow that ticks itself, and home, phone, passwords and apps are one row each. What's left waits
  under Getting started. [built; walked in a real browser; not run as the built Mac app]
- The brain keeps its place (Dec 16): a quick side question no longer makes it read the conversation again, and a
  long talk isn't read again every turn on a computer. [built; tried on a real Mac; on a lamp-speed stand-in the
  slowest turn went from 6.9 s to 3.7 s; a real lamp not timed]
- Their computer at the speed of saying it (Dec 15): "click send", "type hello", "new tab", "scroll down" done in one
  pass with no brain and no question, where the owner switched it on; anything that pays or can't be taken back is
  held. [built; tried for real on a Mac Studio on Dec 16 through the built app: typing and keys in TextEdit, 0.2 to
  0.8 s; a button, a browser and saying it out loud not tried]
- The Mac app, built and run (Dec 16): Luma Desktop as `Luma.app`, known to macOS as Luma (`Luma.Home`); its first
  run fetches its own Python, voices and brain; it hears a spoken sentence, answers and makes speech. [built; run on
  one Mac Studio; signed for that Mac only, so another Mac won't open it until there's an Apple developer signature]
- The lamp's light moves with its voice (Dec 15): a breath while listening, with its voice while speaking, still for a
  safety reply. [built, not tried for real]
- Everything on the Wi-Fi in one press (Dec 15): Find also connects, with nothing to sign in to, a TV or a speaker that
  speaks UPnP (Sonos, most smart TVs: volume, mute, play and pause, not power or apps), a WLED light and a Shelly plug
  or switch. Chromecast, Apple TV, HomeKit, Matter and ESPHome are found and named as working through Home Assistant.
  One Connect screen in both apps: a count, shelves, a row a thing. [built, not tried for real]
- The TV as a remote ("put on Netflix", "turn it up", "pause"), lights, scenes, blinds, the thermostat, music in any
  room ("play jazz in the kitchen"). [built, not tried for real]
- The garage and door locks: opened on a Confirm tap on the owner's phone, never by a sentence alone; closing and
  locking when said. [built, not tried for real]
- An older TV with no Wi-Fi: a small infrared remote added to Home Assistant. [said in the app; nothing of our own]
- Alarms, timers, lists, reminders (said any way, any date), routines, naps, do not disturb, sleep sounds, the time
  anywhere, sums and conversions, all by code. [built]
- The device joins the home's Wi-Fi from the phone (its own setup network, then the same spoken code pairs the phone),
  and takes the house over from the MacBook with one tap ("Move my home to my Luma" in the computer's Home sheet,
  over the paired Link; every pass sealed again on the lamp; never in kids mode). [built, not tried for real]
- **[next]** Try it in a real home: a Roku, Hue and Home Assistant.
- **[future]** Luma's own infrared and Matter, so no hub is needed; a garage with no Home Assistant.

### Real tasks, with the owner's yes
- Texts, emails, calendar invites, the browser inside Luma where they've signed in. [built]
- The passwords page: a sign-in saved once, typed only on its own site, after the owner's yes. [built; since Dec 8
  typed by Luma's real browser on a stand-in bank, where before that day it could never have been typed at all; not
  tried on a real site]
- Two passwords open Luma's typing for five hours (the owner, Dec 8): chosen and typed in the app, never out loud.
  Open, "log me in to my bank" is typed on their ask with no Confirm on the phone; shut (after five hours, on "lock
  my passwords", or when Luma restarts), nothing is typed. [built; in the real browser on a stand-in bank; not tried
  on a real site]
- Pairing a phone on the home's Wi-Fi from the computer app (Settings, Passwords and phone, Pair your phone): the
  phone that confirms a payment, a door or a sign-in. With none paired Luma says how. [built; tried over real HTTPS on
  one machine; not tried with a real phone]
- Asked plainly, done by code with no brain needed (Dec 8): "open instagram", "scroll down", "log me in to my bank",
  "post good morning everyone on instagram" (the Post button waits for their yes), "go to my apple messages". [built,
  tried in the real browser on stand-in sites; not tried on the real ones]
- A Higgsfield connector: sign in to your own Higgsfield and Luma makes pictures, videos and sound with its models,
  asking first each time since it spends your credits there. [built, Dec 8; not tried on a real account]
- A Claude connector isn't built: Claude can't be signed in to from another app, only reached with a paid key, and
  that would be a brain in the cloud, which is parked. [the owner's decision]
- No payment without two verifications: their yes, then Confirm on their paired phone; one message if it's left
  waiting; never by text. [built, Dec 8]
- **[next]** A social media manager's judgement: a photo or a video picked for a post, a post scheduled for later,
  comments answered, how posts did. Today Luma has the hands (open, scroll, write, post with a yes) and not these.
- "I'm not a robot" boxes are always handed to the owner. [built; that won't change]
- The swarm: a big job's steps run side by side, each a specialist. [built]
- Projects: research, a deck, a website, checked piece by piece. [built]
- A library of 217 templates for PowerPoint, Word and Excel, in the flat Swiss looks the owner chose (a pitch deck, a resume, a lease, a eulogy, a monthly budget with live
  formulas): the agents fill one in, or hand over a starter when no brain is running. [built, not tried on a real brain]
- Every deck, document and spreadsheet also comes as a PDF and a web page in the same look, so a site or an email that
  converts Office files leaves it as it is; the PDF is printed at home and fetches nothing. [built, not tried with a real
  site or email client]
- Real photographs on a slide, freely licensed and credited, when the owner switches pictures on. [built, not tried
  for real]
- **[future]** Card numbers and codes with a confirm by email; standing yeses for more than texts.

### Always on, 24/7
- On a Mac it restarts itself, never gives up, and keeps the computer awake while plugged in. [built; a real night on
  a Mac not tried]
- On the lamp it starts at power-on, a watchdog restarts a hang, and a timer retries after a rest. [built; never run
  on a lamp]
- Updates pushed to every Luma, signed, self-checked, rolled back by themselves if they fail. [built; no release key
  or server exists]

### Its people
- Locked to its people with a spoken passcode; the safety net answers anyone. [built]
- Greets each person their own way ("yo Luma" gets "wtw bro"). [built]
- Knows its people by sight. [frame built; no face model chosen]
- **[future]** A memory for each person of the home.

### Home to home
- Two Lumas in two homes, linked by their owners. Only a note or "I'm free to talk" crosses, sealed. [built; not
  deployed]

### Voice and look
- Its own voice, picked by the owner's ear (Chatterbox-Turbo on a Mac, the dusk mix elsewhere), a male voice to choose,
  a person's own voice with their agreement. [built; not heard from a lamp]
- Its own sounds, its living-water look, a phone that opens on Luma itself. [built]
- **[next]** A real wake word, trained with nothing borrowed. [the training sound's script and the two-stage gate are
  built and tested with stand-ins; nothing is trained, and the gate isn't in the voice loop yet]

## 5. The far future

- **A body.** First a small head that turns to you (six postures already in code on a simulated head), then a
  physical body, human in shape. Whatever body it has, it's still a presence and never says it's a person. [far
  future]
- **A presence around the home**, not one lamp: it goes where you are and knows who's in the room. [far future]
- **The home's operating system.** Everything in the house talks to Luma and to each other. You come home, say it,
  and it's done: the garage, the lights, the TV, the music, the heat, your friend let in on your tap. [far future,
  being started now]
- **Memory for a lifetime**, owned by the person: every day of a life, sealed, theirs to keep, carry to a new Luma,
  or forget. [far future]
- **Luma's own brain**, made from the best open one and grown on Luma's own practice, so the everyday is fast and at
  home and the bigger brains come in only when it matters. [far future]
- **A Japanese Luma**, its own device for Japan. [future]
- **Homes linked across a family**, Lumas that can pass a note or "I'm free to talk" between the people who love each
  other. [future]
- **Other companies building on Luma's memory**, with the same privacy rules. [future; the owner's to license]
- **Reviewed and trusted by therapists**, so it can sit beside people who are lonely with the professionals' blessing.
  [owed]

## 6. What only the owner decides

- Which brain each Luma runs, and whether a cloud brain ever answers.
- Prices: the device, Luma Plus, the memory kit.
- When the public build switches on "the app needs a Luma".
- Whether updates come on by themselves.
- Whether every device asks for the vault's yes at setup.
- What "true affection" changes in Luma's words about love.
- Whether CC0 and CC BY 4.0 sound may be used to train the wake word.

## 7. Where to read more

- The rules and where everything lives: `CLAUDE.md`.
- The master prompt for the presence in the home: `docs/PRESENCE_MASTER_PROMPT.md`.
- The dream, and the C-3PO version: `docs/DREAM.md`.
- What Luma got wrong and can't do yet: `docs/WHAT_LUMA_GOT_WRONG.md`.
- Memory: `docs/MEMORY.md`, `docs/MEMORY_KIT.md`, `docs/STORAGE.md`.
- Money: `docs/BUSINESS_MODEL.md`.
- For therapists: `docs/CLINICAL_SAFETY.md`.
- The deck: https://claude.ai/artifact/FHSXNL2UMZLCCcVBFXRba7
