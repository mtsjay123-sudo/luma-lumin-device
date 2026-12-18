# Luma game plan: device first (the owner, Dec 18)

Written down as the owner gave it, held for Monday's planning (Dec 21). Where this plan differs from what's built, the
plan says what to build toward; CLAUDE.md's rules still describe the code until a line there says "built".

## The goal

A private voice presence on Luma's own device that feels attentive and natural. Nuance Labs ("Emma", a full-duplex
persona) is a guide to conversational behaviour (timing, active listening, expressive delivery), not a dependency.
Luma builds those qualities with a local speech pipeline and never claims to be a single full-duplex model.
References: [Nuance's approach](https://www.nuancelabs.ai/press/nuance-labs-series-a-release),
[Nuance's documented limitations](https://www.nuancelabs.ai/research/meet-emma-the-first-nuplex-persona).

**Luma is the device customers use.** The Mac Studio is where models are developed and trained; success there doesn't
prove a model runs fast enough on the device.

## 1. Trust and action tracking first

The timer talk (Dec 16) showed Luma losing track of what it said it did. Every requested action gets a lasting record:
what was asked, what Luma understood, which connector it used, and the verified result.

- Clarify ambiguous requests before acting (a timer or a calendar event).
- Report success only after the local action layer confirms it.
- Follow-ups stay attached to the same action ("is the five-second timer still running?").
- Raw errors become one short explanation and one useful question.

Ready when: a timer task and several follow-ups go through without the timer changing identity, success being made up,
or a calendar event being confused with it. (Started Dec 16: `agent/acts.py`. Not yet: the lasting action record.)

## 2. Set the device's performance target

Measure on the actual device (processor, memory, cooling, microphone, speaker) before picking a model: time to first
sound after they finish; listening while speaking and stopping when interrupted; whether speech recognition, Qwen and
speech generation fit in memory together; staying responsive in long talks without overheating. No Moshi-like timing
is promised until the device's specs are known and the whole voice loop is tested on it.

**The device is Luma Home (not Mini), and its build plan names it** (`hardware/README.md`): an NVIDIA Jetson Orin Nano
Super developer kit, 8 GB (6-core Arm Cortex-A78AE, a 1024-core Ampere graphics chip with 32 tensor cores, 8 GB of
memory shared by both, a 256 GB NVMe drive). Brain, hearing and voice share those 8 GB; the measuring plan is in
`docs/MONDAY_MASTER_PROMPT.md`, section B, item 5.

## 3. Qwen as the brain, matched to the device

Today's Qwen is the baseline. Train or adapt it on the Mac Studio, package a version that fits the device. Prompting,
examples and connector rules first; LoRA only for repeated behaviour problems
([MLX-LM LoRA guide](https://github.com/ml-explore/mlx-lm/blob/main/mlx_lm/LORA.md)). If the full model doesn't fit,
a smaller quantized Qwen on the device and the larger one for development. Fine-tuning shapes behaviour; it doesn't
make a model faster or a speech model.

## 4. The local voice loop

Local speech recognition with partial transcripts, local voice-activity detection to judge when they've finished,
local speech generation. Keep listening while Luma speaks, let people interrupt, stream so playback starts before the
answer is finished. Compare on a Mac Apple's on-device SpeechAnalyzer
([docs](https://developer.apple.com/documentation/speech/recognizing-speech-in-live-audio)) with a local Whisper
fallback; test Qwen3-TTS through MLX Audio ([Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS),
[MLX Audio streaming](https://neywa-labs.github.io/mlx-audio/guides/streaming/)) beside the current voice, and test
[Moshi](https://github.com/kyutai-labs/moshi) separately on the device. Real conversation quality decides. While Qwen
thinks, Luma may say it heard them or is checking; it never makes up an answer to stay fast.

Ready when: people speak without pressing Send, replies come quickly enough to feel like talk, and the whole stack runs
acceptably on the oldest hardware supported. (Licenses for every model chosen are checked against rule 7 first.)

## 5. Attentive turn-taking

Hear them while speaking; on an interruption stop promptly, drop unspoken audio, answer the new words. Short
acknowledgments only when they show Luma is following; never jump into a pause that's part of their thought. Unsure of
what was heard: one simple question, never a joke or an action on a guess. Test early and late interruptions, long
pauses and noisy rooms explicitly.

## 6. Connectors in a separate, reliable action layer

The brain understands and proposes; a local executor validates, applies Luma's rules, calls the connector and verifies
the outcome. Clear connector states (ready, sign-in needed, permission needed, unavailable); say which connection Luma
plans to use when it matters; during a longer task say briefly what it's checking, then report the confirmed result.

## 7. Wi-Fi for current information

Weights stay on the device. Asked about something current, Luma fetches pages and Qwen summarizes them, saying where
it came from and when. "No paid model API" doesn't mean "no network traffic", and some search services have limits
or costs.

## 8. Pair a computer to control its apps

A standalone device can't operate a customer's Mac. The Luma desktop companion, paired with the device, does it: start
with explicit, reliable capabilities (search chosen files, open a page, make a calendar item), expand app by app, only
what the owner enabled, verify before saying done. Don't launch claiming it controls every app. (Dec 18: the owner
asked for full agent mode using Opensky, an MIT-licensed open-source Skydive alternative, for testing; see below.)

## 9. Simple to trust and use

Speaking first; short setup; clear listening and working states; obvious mute, stop and privacy controls; plain words
when a connector needs sign-in or permission; advanced settings out of the way. One strong promise: a private device
you can talk to that helps with current information and, when paired, your computer.

## 10. Expressive voice, then optional visuals

Natural pacing, pauses, emphasis and a few voice styles; warm but restrained; emotions never inferred as facts. A face
or character comes only after the voice and action loop work, synced to the audio, and can be turned off.

## 11. Test real conversations with the real device

Repeatable voice scenarios: interruptions, corrections, unclear speech, long pauses, background noise, proper names,
lookups that need the web, connector and desktop failures. Measure recognition accuracy, delay, interruption recovery,
memory, heat, and above all whether Luma's spoken report matches the verified action result.

**First milestone:** a customer talks naturally to Luma, interrupts or corrects it, asks for current information, asks
about an action afterward and gets an accurate answer, and completes a small set of paired-computer tasks, with local
model inference and clear explanations when something needs approval.

## Opensky (Dec 18)

[Opensky](https://github.com/saadkamal/opensky) (MIT, Saad Kamal and contributors) is an open-source desktop agent for
macOS, Windows and Linux: by voice or text it opens apps, points to buttons, clicks, scrolls and types, with ChatGPT, an
API key, a server, or a local model on the Mac. The owner wants it in Luma so Luma can work on its own in full agent
mode for testing. Its code was fetched into a folder of its own (commit e94a0f1) and is being studied for what Luma's
desktop companion can take (its Mac control layer, its screen map for pointing at buttons, its review/approval step),
under Luma's rules: local brain only (the cloud brain is parked), every action through Luma's own yes rules (rule 5).
