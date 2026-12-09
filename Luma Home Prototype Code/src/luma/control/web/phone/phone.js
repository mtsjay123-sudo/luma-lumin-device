// Luma on your phone: today's chats, memory you can flip through, and the device itself.
// One call (/api/today) paints the screen; chats open in a sheet and keep going from there.
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };
  let today = null, deckAt = 0, timer = 0;

  async function api(path, data) {
    const r = await fetch(path, data === undefined ? { credentials: "same-origin" } :
      { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });
    let d = {};
    try { d = await r.json(); } catch (_) { /* not JSON */ }
    if (!r.ok) { const e = new Error(d.error || "Luma didn't answer."); e.status = r.status; throw e; }
    return d;
  }
  function toast(text) {
    const t = $("toast");
    t.textContent = text;
    t.classList.add("show");
    clearTimeout(toast.t);
    toast.t = setTimeout(() => t.classList.remove("show"), 2600);
  }
  // Every time is said in Luma's own time zone (the home's), so a reminder "at 8 AM" and the chat around it agree.
  let lumaZone = null;
  function setZone(z) {
    if (!z || z === lumaZone) return;
    try { new Intl.DateTimeFormat(undefined, { timeZone: z }); lumaZone = z; } catch (_) { /* unknown here: the phone's own time */ }
  }
  const tz = (o) => (lumaZone ? { ...o, timeZone: lumaZone } : o);
  const dayKey = (d) => new Intl.DateTimeFormat("en-CA", tz({ year: "numeric", month: "2-digit", day: "2-digit" })).format(d);
  const hourNow = () => Number(new Intl.DateTimeFormat("en-GB", tz({ hour: "2-digit", hourCycle: "h23" })).format(new Date()));
  function when(ts) {
    if (!ts) return "";
    const d = new Date(ts * 1000), now = new Date();
    if (dayKey(d) === dayKey(now)) return d.toLocaleTimeString([], tz({ hour: "numeric", minute: "2-digit" }));
    if (dayKey(d) === dayKey(new Date(now.getTime() - 864e5))) return "Yesterday";
    return d.toLocaleDateString([], tz({ month: "short", day: "numeric" }));
  }

  function dots(text) {   // a number, plain: the site has no dot-matrix display, so the app doesn't either
    return el("span", "dots", String(text));
  }

  function size(gb) {
    if (gb >= 10) return `${Math.round(gb)} GB`;
    if (gb >= 1) return `${gb.toFixed(1)} GB`;
    const mb = gb * 1024;
    return mb >= 1 ? `${Math.round(mb)} MB` : "under 1 MB";
  }
  function greet(name) {
    const h = hourNow();
    const part = h < 5 ? "Up late" : h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
    return name ? `${part}, ${name}.` : `${part}.`;
  }

  // Luma itself, as its liquid orb (orb.js): a live one inside `host`, or nothing if this phone can't draw it.
  function luma(host, mood, options) {
    if (!host || !window.LumaOrb) return null;
    try { const orb = LumaOrb.mount(host, { mood, ...options }); host.classList.add("liquid"); return orb; } catch (_) { return null; }
  }
  // The dot in the state pill is a little orb that shows what Luma is doing at home: a ring while it listens, a
  // spiral while it thinks, warm while it talks.
  const stateOrb = luma($("state").querySelector("i"), "idle", { small: true, size: 0.47 });

  // Luma itself, at the top of the page: the same orb as a body of water on its dark stage. It shows what Luma is
  // doing at home, and it answers the phone too: it leans in while you type, turns while your message is on its way,
  // and warms when the reply lands. Those last a moment, then it's back to what's true at home. It's put there once
  // the tour (which has an orb of its own) is out of the way, so a phone never draws two big ones at once.
  const stage = { orb: null, mood: "idle", level: 0, over: null, until: 0, timer: 0 };
  function stageShow() {
    if (!stage.orb) return;
    const live = stage.over && performance.now() < stage.until;
    if (!live) stage.over = null;
    stage.orb.set(live ? stage.over.mood : stage.mood, live ? stage.over.level() : stage.level);
  }
  function stageMount() {
    if (stage.orb || !$("luma-body")) return;
    stage.orb = luma($("luma-body"), stage.mood, { look: "water", size: 0.4 });
    stageShow();
  }
  // For a moment, the orb does something of its own; `level` says how loud it is as the moment goes by (0 to 1).
  function stageFor(mood, ms, level) {
    const began = performance.now();
    stage.over = { mood, level: () => (level ? level((performance.now() - began) / 1000) : 0) };
    stage.until = began + ms;
    clearInterval(stage.timer);
    stage.timer = setInterval(() => { stageShow(); if (!stage.over) clearInterval(stage.timer); }, 90);
    stageShow();
  }
  // Today, going round Luma: 48 dots, one a half hour, midnight at the top. `talked` is the half hours they talked in.
  function renderDay(talked, zone) {
    const svg = $("day");
    if (!svg) return;
    const lit = new Set(talked || []);
    let h = hourNow(), m = new Date().getMinutes();
    try { if (zone) m = Number(new Intl.DateTimeFormat("en-US", { minute: "numeric", timeZone: zone }).format(new Date())); } catch (_) { /* the phone's own minute */ }
    const now = Math.min(47, h * 2 + (m >= 30 ? 1 : 0));
    if (svg.childElementCount !== 48) {
      svg.replaceChildren();
      for (let i = 0; i < 48; i++) {
        const c = document.createElementNS("http://www.w3.org/2000/svg", "circle"), a = (i / 48) * 2 * Math.PI;
        c.setAttribute("cx", (100 + 97 * Math.sin(a)).toFixed(2)); c.setAttribute("cy", (100 - 97 * Math.cos(a)).toFixed(2));
        c.setAttribute("r", i % 12 === 0 ? 2.1 : 1.4);
        svg.append(c);
      }
    }
    [...svg.children].forEach((c, i) => c.setAttribute("class", i === now ? (lit.has(i) ? "now talk" : "now") : lit.has(i) ? "talk" : i < now ? "gone" : ""));
    const said = [...lit].sort((a, b) => a - b).map((i) => `${((i >> 1) % 12) || 12}${i % 2 ? ":30" : ""} ${i < 24 ? "AM" : "PM"}`);
    svg.setAttribute("aria-label", said.length ? `Today. You and Luma talked around ${said.join(", ")}.` : "Today. You and Luma haven't talked yet.");
  }

  function setState(dev) {
    const body = document.body, label = $("state").querySelector("span");
    body.classList.remove("listening", "thinking", "quiet");
    const napping = !!dev && !dev.busy && !dev.speaking && Number(dev.napping_until || 0) * 1000 > Date.now();
    const mood = !dev ? "idle" : dev.busy ? "thinking" : dev.speaking ? "speaking" : napping ? "napping" : dev.mic === "on" ? "listening" : "idle";
    stateOrb?.set(mood, dev && dev.speaking && !dev.busy ? 0.35 : 0);
    stage.mood = mood; stage.level = dev && dev.speaking && !dev.busy ? 0.35 : 0;
    stageShow();
    // The same thing in Luma's own words, on its stage. A nap never says it can't hear: anything said wakes it.
    $("here").textContent = !dev ? "I can't be reached right now." : dev.busy ? "Thinking." : dev.speaking ? "Talking, at home."
      : napping ? "Napping. Say anything and I'm up." : dev.mic === "on" ? "Here, and listening." : "Here. My mic is off, so I can't hear the room.";
    if (!dev) { label.textContent = "Can't reach your Luma"; body.classList.add("quiet"); return; }
    if (dev.busy) { body.classList.add("thinking"); label.textContent = "Thinking"; }
    else if (dev.speaking) { body.classList.add("listening"); label.textContent = "Talking"; }
    else if (napping) { body.classList.add("quiet"); label.textContent = "Napping"; }
    else if (dev.mic === "on") { body.classList.add("listening"); label.textContent = "Listening"; }
    else { body.classList.add("quiet"); label.textContent = "Mic off"; }
  }

  function renderChats(all) {
    const chats = all.filter((c) => c.messages || c.last); // an empty new chat isn't a chat yet
    const list = $("chain-list");
    list.replaceChildren();
    const todays = chats.filter((c) => c.today);
    const count = $("chats-count");
    count.replaceChildren(dots(todays.length));
    count.setAttribute("aria-label", `${todays.length} today`);
    if (!chats.length) { list.append(el("li", "empty", "No chats yet. Ask Luma something up top, or just talk to it at home.")); return; }
    if (chats.length > 5) {
      const li = el("li"), all = el("button", "more", `All chats (${chats.length})`);
      all.type = "button";
      all.addEventListener("click", () => openAllChats(chats));
      li.append(all);
      queueMicrotask(() => list.append(li));
    }
    for (const c of chats.slice(0, 5)) {
      const li = el("li");
      const b = el("button", "chain" + (c.today ? "" : " older"));
      b.type = "button";
      b.append(el("b", null, c.title || "Chat"), el("time", null, when(c.updated)),
        el("span", null, c.last ? (c.last.role === "you" ? "You: " : "") + c.last.text : `${c.messages} messages`));
      b.addEventListener("click", () => openChain(c.id, c.title));
      li.append(b);
      list.append(li);
    }
  }

  function openAllChats(chats) {
    const wrap = el("ul", "chain-list");
    for (const c of chats) {
      const li = el("li"), b = el("button", "chain" + (c.today ? "" : " older"));
      b.type = "button";
      b.append(el("b", null, c.title || "Chat"), el("time", null, when(c.updated)), el("span", null, c.last ? (c.last.role === "you" ? "You: " : "") + c.last.text : `${c.messages} messages`));
      b.addEventListener("click", () => openChain(c.id, c.title));
      li.append(b);
      wrap.append(li);
    }
    openSheet("All chats", wrap);
  }

  // How to be with you: what Luma has learned about how they like to be met, in their own words, each one forgettable.
  function renderHow(lines) {
    const box = $("how"), rows = $("how-rows");
    if (!box || !rows) return;
    box.hidden = lines === undefined || lines === null;   // kids mode and an older Luma send nothing
    rows.replaceChildren();
    if (box.hidden) return;
    $("how-hint").textContent = lines.length ? "What I've learned from what you've told me, in your own words. Forget a line and I'll stop going by it."
      : "Nothing yet. If you ever say \u201cjust listen\u201d or \u201cplease don't bring up my ex\u201d, I keep it, and it shows up here.";
    for (const r of lines) {
      const row = el("div", "how-row");
      row.setAttribute("role", "listitem");
      const t = el("div", "how-text");
      t.append(el("b", null, r.text));
      const said = (r.because || []).find((b) => b.said);
      if (said) t.append(el("small", null, `You said: \u201c${said.said}\u201d` + (said.at ? " \u00b7 " + when(said.at) : "")));
      const noticed = (r.because || []).find((b) => b.noticed);   // Luma's own count, never their words
      if (!said && noticed) t.append(el("small", null, `I noticed: ${noticed.noticed}` + (noticed.at ? " \u00b7 " + when(noticed.at) : "")));
      const forget = el("button", "linkish how-forget", "Forget");
      forget.type = "button";
      forget.setAttribute("aria-label", "Forget: " + r.text);
      forget.onclick = async () => {
        try { await api("/api/rapport/forget", { key: r.key }); toast("Forgotten."); refresh(); } catch (e) { toast(e.message); }
      };
      row.append(t, forget);
      rows.append(row);
    }
  }

  // memory deck
  function renderDeck(mem) {
    const deck = $("deck");
    deck.replaceChildren();
    const count = $("memory-count");
    if (!mem) return;
    count.replaceChildren(dots(mem.used));
    count.setAttribute("aria-label", `${mem.used} memories`);
    $("memory-hint").textContent = mem.limit ? `${mem.used} of ${mem.limit} on the free plan. Swipe through them, tap one to fix or forget it.`
      : "Everything Luma remembers about you. Swipe through it, tap one to fix or forget it.";
    const cards = mem.recent || [];
    if (!cards.length) { deck.append(el("div", "deck-empty", "Nothing yet. Tell Luma something worth keeping, like \"my mom's birthday is June 3\".")); $("deck-pos").textContent = ""; return; }
    deckAt = Math.min(deckAt, cards.length - 1);
    cards.forEach((m, i) => {
      const c = el("button", "card");
      c.type = "button";
      c.setAttribute("role", "option");
      c.setAttribute("aria-label", `${m.kind || "Note"}: ${m.text}`);
      c.append(el("span", "tag", m.kind || "Notes"), el("p", null, m.text), el("small", null, m.when ? when(m.when) : "Remembered"));
      c.addEventListener("click", () => (i === deckAt ? openMemory(m) : (deckAt = i, layoutDeck())));
      deck.append(c);
    });
    layoutDeck();
  }
  function layoutDeck() {
    const cards = [...$("deck").querySelectorAll(".card")];
    cards.forEach((c, i) => {
      const off = i - deckAt, a = Math.abs(off);
      c.classList.toggle("front", off === 0);
      c.setAttribute("aria-selected", String(off === 0));
      c.tabIndex = off === 0 ? 0 : -1;
      // the front card faces you; the rest fan away like folders on a shelf, each one a little further back
      const x = off === 0 ? 0 : Math.sign(off) * (96 + (a - 1) * 26);
      c.style.transform = off === 0 ? "translateZ(40px)" : `translateX(${x}px) translateZ(${-a * 34}px) rotateY(${Math.sign(off) * -62}deg)`;
      c.style.opacity = a > 6 ? 0 : String(1 - a * 0.1);
      c.style.zIndex = String(100 - a);
      c.style.pointerEvents = a > 6 ? "none" : "";
    });
    $("deck-pos").textContent = cards.length ? `${deckAt + 1} of ${cards.length}` : "";
  }
  function step(n) {
    const total = $("deck").querySelectorAll(".card").length;
    if (!total) return;
    deckAt = Math.max(0, Math.min(total - 1, deckAt + n));
    layoutDeck();
  }
  $("deck-prev").addEventListener("click", () => step(-1));
  $("deck-next").addEventListener("click", () => step(1));
  $("deck").addEventListener("keydown", (e) => { if (e.key === "ArrowLeft") { step(-1); e.preventDefault(); } if (e.key === "ArrowRight") { step(1); e.preventDefault(); } });
  let swipeX = null;
  $("deck").addEventListener("pointerdown", (e) => { swipeX = e.clientX; });
  $("deck").addEventListener("pointerup", (e) => { if (swipeX == null) return; const dx = e.clientX - swipeX; swipeX = null; if (Math.abs(dx) > 30) step(dx < 0 ? 1 : -1); });

  const DID = { "files.find": "looked for files", "files.read": "read a file", "app.open": "opened an app", "screen.look": "looked at the screen",
    open: "opened a page", play: "played music", read: "read the page", tabs: "checked your tabs" };
  // The plan: what's left this month and what still works when it's used. Luma's own words; nothing to tap, nothing to chase.
  function renderPlan(plan) {
    const row = $("plan-row");
    row.hidden = !plan || !plan.line;
    if (row.hidden) return;
    row.dataset.state = plan.state || "ok";
    $("plan-sub").textContent = plan.line;
  }

  function renderDevice(dev) {
    const big = $("storage-big"), label = $("storage-label"), bar = $("storage-bar"), legend = $("storage-legend");
    big.replaceChildren(); bar.replaceChildren(); legend.replaceChildren();
    if (!dev) { label.textContent = "Your Luma isn't answering right now."; return; }
    const s = dev.storage;
    if (s) {
      big.append(dots(s.free >= 10 ? Math.round(s.free) : s.free.toFixed(1)), el("span", "unit", "GB left"));
      big.setAttribute("aria-label", `${s.free} GB left`);
      const lumaGB = (s.luma.models || 0) + (s.luma.data || 0) + (s.luma.files || 0);
      label.textContent = `Out of ${Math.round(s.total)} GB. Luma itself uses ${size(lumaGB)}.` + (s.low ? " Running low. Tap Make room to clear space." : "");
      bar.setAttribute("aria-label", `${s.free} of ${s.total} GB free`);
      const n = 40, luma = Math.round((lumaGB / s.total) * n), other = Math.max(0, Math.round(((s.used - lumaGB) / s.total) * n));
      for (let i = 0; i < n; i++) bar.append(el("i", i < luma ? "luma" : i < luma + other ? "other" : ""));
      for (const [cls, text] of [["luma", `Luma ${size(lumaGB)}`], ["other", `Everything else ${size(Math.max(0, s.used - lumaGB))}`], ["", `Free ${size(s.free)}`]]) {
        const li = el("li"); const sw = el("i"); sw.style.background = cls === "luma" ? "var(--warm)" : cls === "other" ? "color-mix(in srgb, var(--ink) 45%, transparent)" : "color-mix(in srgb, var(--ink) 12%, transparent)";
        li.append(sw, document.createTextNode(text)); legend.append(li);
      }
    } else {
      label.textContent = "Storage isn't available from here.";
    }
    const mic = $("mic"), on = dev.mic === "on";
    mic.setAttribute("aria-checked", String(on));
    $("mic-sub").textContent = on ? "On. Luma can hear the room." : "Off. Luma can't hear anything.";
    // Luma's nap. It rests (starts nothing on its own) until the time's up or someone speaks; with the mic on it still
    // hears the room, so the words say so.
    const napTill = Number(dev.napping_until || 0) * 1000, napping = napTill > Date.now();
    $("nap-row").hidden = dev.naps === false && !napping;
    $("nap-sub").textContent = napping
      ? `Napping until ${new Date(napTill).toLocaleTimeString([], tz({ hour: "numeric", minute: "2-digit" }))}. ` + (on ? "It still hears you: say anything and it's up." : "Tap Wake and it's up.")
      : "Awake. A nap is 20 quiet minutes.";
    $("nap").textContent = napping ? "Wake" : "Nap";
    $("nap").dataset.napping = napping ? "1" : "";
    // The owner's yes (luma.agent.yeses). When Luma is waiting to type a sign-in, this phone is the second step:
    // the card says exactly what it will do and where. A password is never shown here or sent here.
    const yes = dev.yes || { waiting: [], standing: 0, signins: 0 };
    const ask = (yes.waiting || []).find((w) => w.step === "phone");
    $("yes-card").hidden = !ask;
    if (ask) {
      $("yes-card").dataset.id = ask.id;
      $("yes-text").textContent = ask.kind === "house"
        ? `${ask.opens === "unlock" ? "Unlock" : "Open"} the ${ask.site} now? Luma does it the moment you tap Confirm.`
        : ask.kind === "payment"
        ? `Pay ${ask.what}${ask.what.includes(ask.site) ? "" : ` on ${ask.site}`}? This is the second step. Luma does it the moment you tap Confirm, and nothing is paid before.`
        : ask.kind === "standing_signin"
        ? `Let Luma sign you in to ${ask.site} whenever you ask, without checking each time? You can take this back here.`
        : `Type your password on ${ask.site}${ask.user ? ` for ${ask.user}` : ""}? Luma types it there and nowhere else.`;
    }
    $("yes-row").hidden = !dev.yes;
    $("yes-sub").textContent = !yes.standing && !yes.signins ? "Nothing. Luma asks before it sends or signs in."
      : [yes.standing ? `${yes.standing} standing yes${yes.standing === 1 ? "" : "es"}` : "", yes.signins ? `${yes.signins} sign-in${yes.signins === 1 ? "" : "s"} kept` : ""].filter(Boolean).join(", ") + ".";
    // The passcode (luma.agent.who): said out loud at home, chosen and reset only here. Without one, anyone in the room
    // can talk to Luma; with one, the room is small talk until Luma hears it.
    lockState = dev.who || { people: [] };
    const me = (lockState.people || []).find((p) => p.id === "owner") || {};
    $("lock-row").hidden = !dev.who;
    $("lock-sub").textContent = !me.passcode ? "None. Anyone in the room can talk to Luma." + (me.greeting ? ` It greets you with “${me.greeting}”.` : "")
      : lockState.locked ? "Locked. At home it's small talk until it hears your passcode." : "Unlocked. Luma knows it's you.";
    $("lock").textContent = me.passcode ? "Change" : "Set up";
    // Home to home (luma.agent.homes): this Luma linked with one other home, by its two owners. Off until they turn it on.
    const hh = dev.homes;
    $("homes-row").hidden = !hh;
    if (hh) {
      const names = hh.linked || [];
      $("homes-sub").textContent = !hh.on ? "Off. Link this Luma with another home you trust."
        : (names.length ? `Linked with ${names.length === 1 ? names[0] : names.length + " homes"}.` : "On. No home linked yet.")
          + (hh.waiting ? ` ${hh.waiting} thing${hh.waiting === 1 ? " has" : "s have"} come in.` : "");
    }
    // The memory vault (luma.memory.vault): a locked copy of their days in Luma's database. Off until their yes.
    const vv = dev.vault;
    $("vault-row").hidden = !vv;
    // Your home (luma.agent.house): connected once, then it's just there. The TV, the lights, the thermostat, music, the garage.
    const hs = dev.house;
    $("house-row").hidden = !hs;
    if (hs) {
      $("house-sub").textContent = !hs.hubs.length ? "Connect your TV, lights and thermostat. One time."
        : hs.trouble ? `${hs.hubs.join(", ")} isn't answering. Tap to check.`
        : `${hs.devices} thing${hs.devices === 1 ? "" : "s"} connected. Just say it.`;
      $("house").textContent = hs.hubs.length ? "Open" : "Set up";
    }
    if (vv) $("vault-sub").textContent = vaultLine(vv);
    $("brain").textContent = dev.brain || "Starting up";
    // Luma Plus's Super Intelligence, for someone who has it. From the phone it can be turned off, never on: the yes
    // screen (what leaves your home, where it goes, what's kept) is shown by Luma on the computer.
    const plus = dev.plus;
    $("plus-row").hidden = !plus;
    if (plus) {
      const left = plus.left_share == null ? "" : ` About ${Math.round(plus.left_share * 100)}% of this month's thinking is left.`;
      $("plus-sub").textContent = plus.on ? `On. Luma thinks with Claude through Luma Cloud.${left}`
        : plus.used_up ? "This month's thinking is used up, so Luma is thinking at home. It comes back by itself."
        : "Off. Luma is thinking at home. Turn it on from Luma on your computer, where it shows you what leaves your home first.";
      $("plus-off").hidden = !plus.on;
    }
    const pc = dev.computer || {};
    const last = (pc.recent || [])[0];
    const t = last ? when(last.at) : "";
    const at = /^\d/.test(t) ? `at ${t}` : t === "Yesterday" ? "yesterday" : `on ${t}`;
    const did = last ? ` Last: ${DID[last.kind] || "used it"}${last.what ? ` (${last.what})` : ""} ${at}${last.ok === false ? ", but it didn't work" : ""}.` : "";
    $("computer").textContent = pc.here ? `${pc.name || "Your computer"} is connected. Luma can use it for you, only in the folders and apps you allowed there.${did}`
      : pc.paired ? `${pc.name || "Your computer"} is paired but asleep or away.${did}` : "No computer connected. Luma works fine without one.";
  }

  function renderProjects(projects) {
    const sec = $("projects"), list = $("project-list");
    list.replaceChildren();
    sec.hidden = !projects.length;
    for (const p of projects) {
      const li = el("li", "project");
      const state = { running: "Working on it", done: "Done", attention: "Needs a look", waiting: "Waiting for your OK", stopped: "Paused", new: "Not started" }[p.state] || p.state;
      li.append(el("b", null, p.name), el("small", null, `${state} · ${p.done} of ${p.steps} steps`));
      const dotsRow = el("div", "steps");
      for (let i = 0; i < p.steps; i++) dotsRow.append(el("i", i < p.done ? "done" : ""));
      li.append(dotsRow);
      list.append(li);
    }
  }

  // Day one already knows you (luma.agent.welcome). What they answered when they ordered comes in with the link this
  // page was opened from ("#welcome=", which no server ever sees), is handed to the lamp once this phone is paired,
  // and waits there for a yes. The card shows Luma's question and their own answers; nothing is kept until they tap yes.
  const WELCOME = [["name", "What to call you"], ["back_home", "Back home"], ["drink", "Coffee or tea"], ["show", "Comfort show"],
    ["song", "A song you love"], ["rough_day", "On a rough day"], ["cheer", "Cheering you on for"]];
  const carried = () => { try { return sessionStorage.getItem("luma-welcome"); } catch (_) { return null; } };
  (function takeWelcomeFromTheLink() {
    const m = /(?:^#|&)welcome=([A-Za-z0-9_-]+)/.exec(location.hash || "");
    if (!m) return;
    try { sessionStorage.setItem("luma-welcome", m[1]); } catch (_) { /* a private window: it's handed over only if this page stays open */ }
    try { history.replaceState(null, "", location.pathname + location.search); } catch (_) { location.hash = ""; }
  })();
  async function handWelcomeOver() {
    const packed = carried();
    if (!packed) return;
    let answers = null;
    try {
      const bytes = Uint8Array.from(atob(packed.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
      answers = JSON.parse(new TextDecoder().decode(bytes));
    } catch (_) { /* not something this page made sense of: dropped */ }
    try {
      if (answers && typeof answers === "object") await api("/api/welcome", { action: "offer", answers });
      sessionStorage.removeItem("luma-welcome");
    } catch (e) { if (e.status !== 401) { try { sessionStorage.removeItem("luma-welcome"); } catch (_) { /* nothing to drop */ } } }
  }
  function renderWelcome(w) {
    const waiting = w && w.waiting;
    $("welcome-card").hidden = !waiting;
    if (!waiting) return;
    $("welcome-ask").textContent = w.ask || "Want me to bring in what you told me when you ordered?";
    const list = $("welcome-list");
    list.replaceChildren();
    for (const [key, label] of WELCOME) {
      if (typeof waiting[key] !== "string" || !waiting[key]) continue;
      list.append(el("dt", null, label), el("dd", null, waiting[key]));   // what they typed on a website: shown as text, never as markup
    }
  }
  async function refreshWelcome() {
    try { await handWelcomeOver(); renderWelcome((await api("/api/welcome")).welcome); } catch (_) { renderWelcome(null); }
  }
  async function answerWelcome(said) {
    $("welcome-yes").disabled = $("welcome-no").disabled = true;
    try { const r = await api("/api/welcome", { action: said }); toast((r.welcome && r.welcome.text) || (said === "yes" ? "Brought in." : "Thrown away.")); }
    catch (e) { toast(e.message); }
    $("welcome-yes").disabled = $("welcome-no").disabled = false;
    refresh();
  }

  async function refresh() {
    try {
      today = await api("/api/today");
      setZone(today.zone);
      if (today.kids) { $("hello").textContent = greet(""); $("sub").textContent = "Kids mode is on."; renderWelcome(null); return; }
      refreshWelcome();
      $("hello").textContent = greet(today.name);
      const todays = today.chats.filter((c) => c.today).length;
      $("sub").textContent = (todays ? `${todays} chat${todays === 1 ? "" : "s"} today` : "A quiet day so far") +
        (today.approvals ? `, and ${today.approvals} thing${today.approvals === 1 ? "" : "s"} waiting for your OK.` : ".");
      setState(today.device);
      renderDay(today.talked, today.zone);
      renderChats(today.chats);
      renderDeck(today.memory);
      renderHow(today.kids ? null : today.rapport);
      renderDevice(today.device);
      renderPlan(today.account);
      renderProjects(today.projects || []);
    } catch (e) {
      setState(null);
      if (e.status === 401) {
        $("hello").textContent = "Pair this phone.";
        $("sub").innerHTML = "";
        $("sub").append(document.createTextNode("This phone isn't paired with your Luma yet. On your computer, open Luma, go to Connectors, tap Luma on your phone, and scan the code. "),
          Object.assign(el("a", null, "I have a code"), { href: "/" }));
      } else {
        $("sub").textContent = "Can't reach your Luma. It may be off or offline. This page updates as soon as it's back.";
      }
    }
  }

  // the sheet
  const sheet = $("sheet");
  function openSheet(title, body) {
    $("sheet-title").textContent = title;
    $("sheet-body").replaceChildren(body);
    if (!sheet.open) sheet.showModal();
  }
  // Storage, like the storage page on a phone: how full, what's using the room, the biggest things, what could go, and
  // the database's own check. Everything is at home on the Luma; nothing goes unless you choose it.
  const bytes = (n) => { n = Number(n) || 0; return n >= 1073741824 ? (n / 1073741824).toFixed(n >= 10737418240 ? 0 : 1) + " GB" : n >= 1048576 ? (n / 1048576).toFixed(1) + " MB" : n >= 1024 ? Math.round(n / 1024) + " KB" : n + " bytes"; };
  const KIND_COLOR = { memories: "var(--mem)", chats: "var(--warm)", files: "#7aa7ff", diary: "#c9a0ff", news: "#e6c98a", cache: "#8d94a3", other: "color-mix(in srgb, var(--ink) 30%, transparent)" };
  const KIND_NAME = { chat: "Chat", file: "Made by Luma" };
  async function openRoom(freed) {
    const wrap = el("div", "room");
    openSheet("Storage", wrap);
    let page;
    try { page = await api("/api/storage"); } catch (e) { wrap.append(el("p", "hint", e.message)); return; }
    if (page.kids) { wrap.append(el("p", "hint", "Switch Luma to adult mode at home to see storage.")); return; }
    const head = el("div", "room-head");
    head.append(el("b", "room-left", bytes(page.left == null ? page.used : page.left)), el("span", null, page.left == null ? "kept on your Luma" : "left for new memories"));
    wrap.append(head);
    const bar = el("div", "room-bar");
    bar.setAttribute("role", "img");
    bar.setAttribute("aria-label", `${bytes(page.used)} used` + (page.limit ? ` of ${bytes(page.limit)}` : ""));
    const total = page.limit || page.used || 1;
    for (const k of page.kinds) {
      const seg = el("i");
      seg.style.width = Math.max(0.8, (k.bytes / total) * 100) + "%";
      seg.style.background = KIND_COLOR[k.key] || KIND_COLOR.other;
      bar.append(seg);
    }
    wrap.append(bar);
    wrap.append(el("p", "hint", `${bytes(page.used)} used` + (page.limit ? ` of ${bytes(page.limit)}` : "") + (page.cap ? ", the cap you set" : "") + (page.luma ? `. Luma's own brain and voices take ${bytes(page.luma)} more.` : ".")));
    if (page.state !== "ok") wrap.append(el("p", "room-state " + page.state, page.state === "full" ? "Out of room. I can't keep new memories until there's space." : "Almost out of room."));
    if (freed) wrap.append(el("p", "room-state freed", `Freed ${bytes(freed)}.`));
    const kinds = el("ul", "room-kinds");
    for (const k of page.kinds) {
      const li = el("li"), sw = el("i");
      sw.style.background = KIND_COLOR[k.key] || KIND_COLOR.other;
      li.append(sw, el("span", null, k.label + (k.count ? ` (${k.count})` : "")), el("b", null, bytes(k.bytes)));
      kinds.append(li);
    }
    wrap.append(kinds);
    if (page.options.length) wrap.append(el("h3", "room-h", "Quick ways to make room"));
    for (const o of page.options) {
      const row = el("div", "row");
      const words = el("span");
      words.append(el("b", null, `${o.label} · ${bytes(o.bytes)}`), el("small", null, o.detail || ""));
      const go = el("button", "pill", "Clear");
      go.type = "button";
      go.addEventListener("click", async () => {
        if (!confirm(`Clear ${o.label.toLowerCase()}? This can't be undone.`)) return;
        try { const r = await api("/api/space/clean", { key: o.key }); openRoom(r.freed_bytes); refresh(); } catch (e) { toast(e.message); }
      });
      row.append(words, go);
      wrap.append(row);
    }
    if (page.biggest.length) wrap.append(el("h3", "room-h", "Biggest things"));
    for (const b of page.biggest) {
      const row = el("div", "row");
      const words = el("span");
      words.append(el("b", null, b.title), el("small", null, `${KIND_NAME[b.kind] || b.kind} · ${bytes(b.bytes)}`));
      const go = el("button", "pill", "Delete");
      go.type = "button";
      go.addEventListener("click", async () => {
        if (!confirm(`Delete “${b.title}”? This can't be undone.`)) return;
        try { const r = await api("/api/storage/remove", { kind: b.kind, id: b.id }); openRoom(r.freed_bytes); refresh(); } catch (e) { toast(e.message); }
      });
      row.append(words, go);
      wrap.append(row);
    }
    wrap.append(el("h3", "room-h", "Memories"));
    const m = page.memories || {};
    wrap.append(el("p", "hint", `${m.count || 0} thing${m.count === 1 ? "" : "s"} I know about you. Swipe through them under Memory and tap one to fix or forget it.`));
    const old = el("button", "pill danger", "Forget memories older than 6 months");
    old.type = "button";
    old.addEventListener("click", async () => {
      if (!confirm("Forget every memory older than 6 months? This can't be undone.")) return;
      try { const r = await api("/api/memory/forget", { older_than_days: 182 }); toast(`Forgot ${r.forgotten}.`); openRoom(); refresh(); } catch (e) { toast(e.message); }
    });
    wrap.append(old);
    const health = page.health || { ok: true, problems: [] };
    const hrow = el("div", "row");
    const hwords = el("span");
    hwords.append(el("b", null, "Luma's database"), el("small", null, health.ok ? "Checked just now. All good." : health.problems.join(" ")));
    hrow.append(hwords);
    if (!health.ok) {
      const fix = el("button", "pill", "Tidy up");
      fix.type = "button";
      fix.addEventListener("click", async () => {
        try { const r = await api("/api/storage/repair", {}); toast(r.ok ? "All good now." : "Some of it needs a look on the computer."); openRoom(r.freed); } catch (e) { toast(e.message); }
      });
      hrow.append(fix);
    }
    wrap.append(hrow);
    if (page.more) {
      const row = el("div", "row");
      const words = el("span");
      words.append(el("b", null, page.more.label), el("small", null, page.more.detail || ""));
      row.append(words);
      if (page.more.url) row.append(Object.assign(el("a", "pill", "See how"), { href: page.more.url, target: "_blank", rel: "noopener" }));
      wrap.append(row);
    }
    wrap.append(el("p", "hint", "All of this is kept on your Luma at home, sealed. Nothing goes unless you choose it."));
  }
  $("make-room").addEventListener("click", () => openRoom());
  $("sheet-close").addEventListener("click", () => sheet.close());
  sheet.addEventListener("click", (e) => { if (e.target === sheet) sheet.close(); });

  function bubble(m) {
    const b = el("div", "msg " + (m.role === "you" ? "you" : "luma"), m.text || "");
    if (m.at) b.append(el("time", null, when(m.at)));
    return b;
  }
  function replyForm(thread, list) {
    const f = el("form", "ask");
    const input = el("input");
    Object.assign(input, { placeholder: "Reply to Luma", maxLength: 4000, enterKeyHint: "send" });
    input.setAttribute("aria-label", "Reply");
    const send = el("button", "send");
    send.type = "submit";
    send.setAttribute("aria-label", "Send");
    send.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 19V5M5 12l7-7 7 7"/></svg>';
    f.append(input, send);
    f.addEventListener("submit", async (e) => {
      e.preventDefault();
      const text = input.value.trim();
      if (!text) return;
      input.value = "";
      list.append(bubble({ role: "you", text, at: Date.now() / 1000 }));
      const typing = list.appendChild(bubble({ role: "luma", text: "…" }));
      list.lastChild.scrollIntoView({ block: "end" });
      try {
        const r = await api("/api/chat", { text, thread });
        typing.replaceWith(bubble({ role: "luma", text: r.text || r.summary || "Done.", at: Date.now() / 1000 }));
      } catch (err) { typing.replaceWith(bubble({ role: "luma", text: err.message })); }
      list.lastChild.scrollIntoView({ block: "end" });
      refresh();
    });
    return f;
  }
  async function openChain(id, title) {
    const wrap = el("div"), list = el("div");
    wrap.append(list);
    openSheet(title || "Chat", wrap);
    list.append(el("p", "empty", "Loading…"));
    try {
      const chain = await api(`/api/threads/${encodeURIComponent(id)}`);
      list.replaceChildren(...(chain.messages || []).map(bubble));
      wrap.append(replyForm(id, list));
      list.lastChild?.scrollIntoView({ block: "end" });
    } catch (e) { list.replaceChildren(el("p", "empty", e.message)); }
  }
  // What Luma may do without asking, and the sign-ins it holds. Everything here can be taken back with a tap.
  async function openYes() {
    const wrap = el("div", "lock");
    openSheet("Passwords", wrap);
    let page;
    try { page = (await api("/api/yes")).yes; } catch (e) { wrap.append(el("p", "hint", e.message)); return; }
    const send = async (body, done) => { try { await api("/api/yes", body); toast(done); openYes(); refresh(); } catch (e) { toast(e.message); } };
    wrap.append(el("p", "hint", "Your sign-ins, sealed on this Luma and typed only on their own site, and what Luma does without asking you first."));
    // The two passwords that open Luma's typing for five hours (the owner, Dec 8). Typed here, never said out loud, and
    // neither is ever sent back.
    const keys = page.keys || {}, openTill = (keys.open_until || 0) * 1000, hours = keys.hours || 5;
    const pass = (label) => {
      const l = el("label", null, label), i = el("input");
      i.type = "password"; i.maxLength = 200; i.autocomplete = "new-password"; i.autocapitalize = "off"; i.spellcheck = false;
      l.append(i); wrap.append(l); return i;
    };
    const press = (words, cls, then) => { const b = el("button", "pill " + cls, words); b.type = "button"; b.addEventListener("click", then); return b; };
    wrap.append(el("h4", null, "Your two passwords"));
    if (!keys.set) {
      wrap.append(el("p", "hint", `Choose two. Typing both here opens your sign-ins for ${hours} hours: in that time, say “log me in to my bank” and Luma types it. Then they lock again by themselves.`));
      const a = pass("First password"), b = pass("Second password"), row = el("div", "actions");
      row.append(press("Set them", "primary", () => send({ action: "keys", first: a.value, second: b.value }, "Set. Type both to open your sign-ins.")));
      wrap.append(row);
    } else if (openTill > Date.now()) {
      const row = el("div", "actions");
      wrap.append(el("p", "hint", `Open until ${new Date(openTill).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })}. Ask Luma to sign you in and it types.`));
      row.append(press("Lock now", "", () => send({ action: "lock" }, "Locked.")));
      wrap.append(row);
    } else {
      wrap.append(el("p", "hint", `Locked. Type both to open your sign-ins for ${hours} hours.`));
      const a = pass("First password"), b = pass("Second password"), row = el("div", "actions");
      row.append(press(`Unlock for ${hours} hours`, "primary", () => send({ action: "unlock", first: a.value, second: b.value }, `Open for ${hours} hours.`)),
        press("Forgot them", "danger", () => {
          row.replaceChildren(press("Keep them", "", () => openYes()),
            press("Forget them and every sign-in", "danger", () => send({ action: "reset_keys", sure: "forget every sign-in" }, "Forgotten. Choose two new ones.")));
        }));
      wrap.append(row);
    }
    wrap.append(el("h4", null, "Without asking"));
    const list = el("ul", "yes-list");
    for (const y of page.standing) {
      const li = el("li"), text = el("span");
      text.append(el("b", null, y.kind === "signin" ? `Sign you in to ${y.site}` : y.kind === "site" ? `Do what you ask on ${y.site}` : `${y.kind === "email" ? "Email" : "Text"} ${y.who}`),
        el("small", null, y.words ? `You said: “${y.words}”` : "Set in the app"));
      const back = el("button", "pill", "Take back"); back.type = "button";
      back.addEventListener("click", () => send({ action: "take_back", id: y.id }, "Taken back. Luma asks first again."), { once: true });
      li.append(text, back); list.append(li);
    }
    if (!page.standing.length) list.append(el("li", null, "Nothing yet. Say “you can always text my sister” and it shows up here."));
    wrap.append(list, el("h4", null, "Sign-ins Luma can type for you"));
    const kept = el("ul", "yes-list");
    for (const s of page.signins) {
      const li = el("li"), text = el("span");
      text.append(el("b", null, s.label ? `${s.label} (${s.site})` : s.site), el("small", null, s.user || "No name saved"));
      const gone = el("button", "pill danger", "Forget"); gone.type = "button";
      gone.addEventListener("click", () => send({ action: "forget_signin", id: s.id }, "Forgotten."), { once: true });
      li.append(text, gone); kept.append(li);
    }
    if (!page.signins.length) kept.append(el("li", null, "None yet. Add one below. Luma types it only on that site."));
    wrap.append(kept);
    const field = (label, placeholder, type) => {
      const l = el("label", null, label), i = el("input");
      i.type = type || "text"; i.placeholder = placeholder; i.maxLength = 200; i.autocomplete = "off"; i.autocapitalize = "off"; i.spellcheck = false;
      l.append(i); wrap.append(l); return i;
    };
    const site = field("Site", "chase.com"), name = field("What you call it", "my bank"), user = field("Your name there", "jay01"), secret = field("Password", "", "password");
    // Ticked here, your tap is the yes: no saying it out loud, no confirm afterwards.
    const tick = (words) => {
      const b = el("button", "pill tick", words); b.type = "button"; b.setAttribute("aria-pressed", "false");
      b.addEventListener("click", () => b.setAttribute("aria-pressed", String(b.getAttribute("aria-pressed") !== "true")));
      wrap.append(b); return b;
    };
    const always = keys.set ? null : tick("Sign me in whenever I ask"), acts = tick("Do what I ask on this site without checking");
    wrap.append(el("p", "hint", "Even ticked, Luma checks with you before deleting an account or changing a password, and anything that pays takes your yes and then Confirm here."));
    const actions = el("div", "actions"), add = el("button", "pill primary", "Keep it at home");
    add.type = "button";
    add.addEventListener("click", () => send({ action: "signin", site: site.value.trim(), label: name.value.trim(), user: user.value.trim(), secret: secret.value,
      standing: !!always && always.getAttribute("aria-pressed") === "true", acts: acts.getAttribute("aria-pressed") === "true" },
      "Kept, sealed at home. Luma types it only on that site."));
    actions.append(add); wrap.append(actions);
  }
  // Home to home. Two owners link their two Lumas: one makes an invite and reads twelve digits out loud, the other types
  // them in and sends an answer back. Only two kinds of thing can cross, each off until the owner of the home it leaves
  // says yes here. Nothing on this sheet sends a note: that's asked of Luma out loud.
  const KIND_WORDS = { note: "Notes you ask Luma to pass", free: "“I'm free to talk”" };
  function copyBox(label, text) {
    const box = el("div", "copybox"), words = el("p", "copy-text", text), copy = el("button", "pill", "Copy");
    words.setAttribute("aria-label", label);
    copy.type = "button";
    copy.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText(text); copy.textContent = "Copied"; }
      catch (e) { const r = document.createRange(); r.selectNodeContents(words); const sel = getSelection(); sel.removeAllRanges(); sel.addRange(r); copy.textContent = "Selected"; }
    });
    box.append(words, copy);
    return box;
  }
  // One line for the vault's row, true whatever state it's in.
  function vaultLine(v) {
    if (v.emptying) return "Off. Deleting the copy that was there.";
    if (!v.on) return "Off. A locked copy of your days, so they aren't lost with this Luma.";
    if (!v.keeping_all) return "On, but Luma isn't keeping your days yet, so there's nothing to copy.";
    if (v.trouble) return "On. Couldn't reach the vault just now. Luma keeps trying.";
    return v.pushed_at ? "On. Your days are kept there too, locked." : "On. The first copy is on its way.";
  }
  // Your home: one sheet. Nothing connected: one button finds what's on the Wi-Fi, and each find is one tap (a Roku needs
  // nothing, Hue its button, Home Assistant its own sign-in page). Connected: the garage and the locks with Open and Close
  // (that tap is the yes), then every device with a switch for whether Luma may use it.
  async function openHouse(note) {
    const wrap = el("div", "lock house");
    openSheet("Home", wrap);
    let page;
    try { page = (await api("/api/house")).house; } catch (e) { wrap.append(el("p", "hint", e.message)); return; }
    const send = async (body, done) => {
      try { const r = await api("/api/house", body); if (done) toast(r.done || done); if (r.go) location.href = r.go; else openHouse(r.text || ""); refresh(); return r; }
      catch (e) { toast(e.message); }
    };
    if (note) wrap.append(el("p", "hint", note));
    const doors = page.devices.filter((d) => d.opens && d.use);
    if (doors.length) {
      wrap.append(el("h4", null, "Doors"));
      const list = el("ul", "yes-list");
      for (const d of doors) {
        const li = el("li"), open = el("button", "pill primary", d.kind === "lock" ? "Unlock" : "Open"), shut = el("button", "pill", d.kind === "lock" ? "Lock" : "Close");
        open.type = shut.type = "button";
        open.addEventListener("click", () => send({ action: "open", id: d.id }, "Done."), { once: true });
        shut.addEventListener("click", () => send({ action: "close", id: d.id }, "Done."), { once: true });
        const both = el("span", "pair"); both.append(shut, open);
        li.append(el("span", null, d.name), both); list.append(li);
      }
      wrap.append(list);
    }
    if (page.hubs.length) {
      wrap.append(el("p", "hint", "Just say it: “turn on the TV”, “put on Netflix”, “set it to 70”, “play jazz in the kitchen”, “close the garage”. Opening the garage or a lock out loud asks you to confirm here."));
      const things = page.devices.filter((d) => !d.opens);
      if (things.length) {
        wrap.append(el("h4", null, `What Luma can use (${things.filter((d) => d.use).length})`));
        const list = el("ul", "yes-list");
        for (const d of things.slice(0, 60)) {
          const li = el("li"), sw = el("button", "pill" + (d.use ? "" : " quiet"), d.use ? "On" : "Off");
          sw.type = "button";
          sw.setAttribute("aria-label", `${d.name}: Luma ${d.use ? "can" : "can't"} use it`);
          sw.addEventListener("click", () => send({ action: "use", id: d.id, on: !d.use }), { once: true });
          li.append(el("span", null, `${d.name} · ${d.say}`), sw); list.append(li);
        }
        wrap.append(list);
      }
      const hubs = el("ul", "yes-list");
      for (const h of page.hubs) {
        const li = el("li"), gone = el("button", "pill", "Forget");
        gone.type = "button";
        gone.addEventListener("click", () => send({ action: "forget", hub: h.hub }, `${h.name} forgotten.`), { once: true });
        li.append(el("span", null, `${h.name}${h.ok ? "" : " · not answering"}`), gone); hubs.append(li);
      }
      wrap.append(el("h4", null, "Connected"), hubs);
    } else {
      wrap.append(el("p", "hint", "Connect once and it stays connected. Luma looks on your Wi-Fi for a Roku TV, Philips Hue lights and Home Assistant (which brings the thermostat, speakers, the garage and the rest)."));
    }
    const actions = el("div", "actions"), find = el("button", "pill primary", page.hubs.length ? "Find more" : "Find my devices");
    find.type = "button";
    actions.append(find);
    wrap.append(actions);
    const found = el("ul", "yes-list");
    wrap.append(found);
    find.addEventListener("click", async () => {
      find.disabled = true; find.textContent = "Looking…";
      let r;
      try { r = await api("/api/house", { action: "find" }); } catch (e) { toast(e.message); find.disabled = false; find.textContent = "Find my devices"; return; }
      find.textContent = "Find again"; find.disabled = false;
      found.replaceChildren();
      if (!r.found.length) found.append(el("li", null, "Nothing found on this Wi-Fi yet."));
      for (const f of r.found) {
        const li = el("li"), go = el("button", "pill primary", f.hub === "ha" ? "Sign in" : f.hub === "hue" ? "Pair" : "Add");
        go.type = "button";
        go.addEventListener("click", async () => {
          if (f.hub === "roku") return send({ action: "roku", where: f.where }, "Your TV is connected.");
          if (f.hub === "ha") return send({ action: "ha_start", where: f.where });
          const wait = async (tries) => {     // Hue: ask until its button is pressed (a minute at most)
            const got = await send({ action: "hue", where: f.where });
            if (got && got.waiting && tries > 0) { toast(got.text); setTimeout(() => wait(tries - 1), 3000); }
            else if (got && !got.waiting) toast("Your lights are connected.");
          };
          wait(20);
        });
        li.append(el("span", null, f.name), go); found.append(li);
      }
    });
    const other = el("details", "fold-in");
    other.append(el("summary", null, "Home Assistant somewhere else, or a TV that isn't on Wi-Fi"));
    const where = el("input"); where.placeholder = "https://your-home.example.com"; where.setAttribute("aria-label", "Home Assistant address");
    const sign = el("button", "pill", "Sign in"); sign.type = "button";
    sign.addEventListener("click", () => send({ action: "ha_start", where: where.value.trim() }));
    other.append(where, sign, el("p", "hint", "An older TV with no Wi-Fi: a small infrared remote (a Broadlink RM4 mini, about $25) added to Home Assistant makes it one of Luma's devices."));
    wrap.append(other);
  }
  async function openVault() {
    const wrap = el("div", "lock");
    openSheet("Vault", wrap);
    let page;
    try { page = (await api("/api/vault")).vault; } catch (e) { wrap.append(el("p", "hint", e.message)); return; }
    const send = async (body, done) => {
      try { await api("/api/vault", body); if (done) toast(done); openVault(); refresh(); }
      catch (e) { toast(e.message); }
    };
    wrap.append(el("h4", null, page.words.title));
    for (const line of page.words.lines) wrap.append(el("p", "hint", line));
    wrap.append(el("p", "hint vault-state", vaultLine(page)));
    const actions = el("div", "actions");
    if (!page.on) {
      const yes = el("button", "pill primary", "Yes, keep a locked copy");
      yes.type = "button";
      yes.addEventListener("click", () => send({ action: "yes", version: page.words.version }, "Yes. The first copy starts soon."), { once: true });
      actions.append(yes);
    }
    if (!page.keeping_all) {
      const keep = el("button", "pill" + (page.on ? " primary" : ""), "Keep all my days");
      keep.type = "button";
      keep.addEventListener("click", () => send({ action: "keep" }, "Luma keeps your days from now on, on this device."), { once: true });
      actions.append(keep);
    }
    if (page.on) {
      const stop = el("button", "pill danger", "Stop, and delete the copy");
      stop.type = "button";
      stop.addEventListener("click", () => send({ action: "no" }, "Stopped. The copy is being deleted."), { once: true });
      actions.append(stop);
    }
    wrap.append(actions);
  }
  async function openHomes(made) {
    const wrap = el("div", "lock");
    openSheet("Homes", wrap);
    let page;
    try { page = (await api("/api/homes")).homes; } catch (e) { wrap.append(el("p", "hint", e.message)); return; }
    const send = async (body, done) => {
      try { const r = await api("/api/homes", body); if (done) toast(done); openHomes(r.made); refresh(); }
      catch (e) { toast(e.message); }
    };
    wrap.append(el("p", "hint", "Your Luma and one in another home, linked by the two of you. Only a note you ask Luma to pass, or “I'm free to talk”, can cross. Everything else stays home."));
    if (!page.on) {
      const actions = el("div", "actions"), on = el("button", "pill primary", "Turn on");
      on.type = "button";
      on.addEventListener("click", () => send({ action: "on" }, "On. Now link a home."), { once: true });
      actions.append(on); wrap.append(actions);
      return;
    }
    if (page.waiting.length) {
      wrap.append(el("h4", null, "Arrived"));
      const came = el("ul", "yes-list");
      for (const w of page.waiting) {
        const li = el("li"), got = el("button", "pill", "Got it");
        got.type = "button";
        got.addEventListener("click", () => send({ action: "shown", id: w.id }), { once: true });
        li.append(el("span", null, w.line), got); came.append(li);
      }
      wrap.append(came);
    }
    const linked = page.homes.filter((h) => !h.ended);
    wrap.append(el("h4", null, "Linked"));
    const list = el("ul", "yes-list homes-list");
    for (const h of linked) {
      const li = el("li"), text = el("span"), kinds = el("div", "kinds");
      text.append(el("b", null, h.name), el("small", null, "What may leave your home for theirs:"));
      for (const kind of page.kinds) {
        const may = h.may_send.includes(kind), sw = el("button", "pill" + (may ? " primary" : ""), `${KIND_WORDS[kind] || kind}: ${may ? "yes" : "no"}`);
        sw.type = "button"; sw.setAttribute("aria-pressed", String(may));
        sw.addEventListener("click", () => send({ action: "allow", id: h.id, kind, yes: !may }, may ? "Stopped." : "Allowed. Ask Luma out loud when you want one sent."), { once: true });
        kinds.append(sw);
      }
      const end = el("button", "pill danger", "End link");
      end.type = "button";
      end.addEventListener("click", () => {
        const sure = el("button", "pill danger", `Yes, end the link with ${h.name}`), keep = el("button", "pill", "Keep it");
        sure.type = keep.type = "button";
        sure.addEventListener("click", () => send({ action: "unlink", id: h.id }, "Ended. Nothing more can cross."), { once: true });
        keep.addEventListener("click", () => openHomes());
        kinds.replaceChildren(el("p", "confirm", "End it? Their Luma is told once, and nothing more can cross either way."), keep, sure);
      });
      kinds.append(end);
      li.append(text, kinds); list.append(li);
    }
    if (!linked.length) list.append(el("li", null, "No home yet. Start a link below, or type in an invite you were sent."));
    wrap.append(list);
    const field = (label, placeholder, into) => {
      const l = el("label", null, label), i = el("input");
      i.type = "text"; i.placeholder = placeholder; i.maxLength = 4000; i.autocomplete = "off"; i.autocapitalize = "off"; i.spellcheck = false;
      l.append(i); (into || wrap).append(l); return i;
    };
    wrap.append(el("h4", null, "Start a link"));
    if (made && made.invite) {
      wrap.append(el("p", "hint", "Send them this invite any way you like."), copyBox("The invite", made.invite),
        el("p", "hint", "Then read them these twelve digits yourself, out loud. Never send the digits with the invite."), el("p", "homes-code", made.code),
        el("p", "hint", "They'll send an answer back. It's good for fifteen minutes."));
    } else {
      const ours = field("Your home's name, as they'll see it", "Dana's home");
      const actions = el("div", "actions"), start = el("button", "pill primary", "Make an invite");
      start.type = "button";
      start.addEventListener("click", () => send({ action: "invite", name: ours.value.trim() }));
      actions.append(start); wrap.append(actions);
    }
    const answer = field("Their answer", "Paste what they sent back");
    const done = el("div", "actions"), finish = el("button", "pill", "Finish the link");
    finish.type = "button";
    finish.addEventListener("click", () => send({ action: "finish", answer: answer.value.trim() }, "Linked."));
    done.append(finish); wrap.append(done);
    wrap.append(el("h4", null, "You were sent an invite"));
    if (made && made.answer) {
      wrap.append(el("p", "hint", "Linked on your side. Send them this answer and it's linked on theirs."), copyBox("Your answer", made.answer));
    } else {
      const got = field("Their invite", "Paste the invite"), code = field("The twelve digits they read to you", "0000 0000 0000"), name = field("Your home's name, as they'll see it", "Dana's home");
      code.inputMode = "numeric";
      const actions = el("div", "actions"), accept = el("button", "pill primary", "Link");
      accept.type = "button";
      accept.addEventListener("click", () => send({ action: "accept", invite: got.value.trim(), code: code.value.trim(), name: name.value.trim() }));
      actions.append(accept); wrap.append(actions);
    }
    const last = el("div", "actions"), off = el("button", "pill", "Turn home to home off");
    off.type = "button";
    off.addEventListener("click", () => send({ action: "off" }, "Off. Nothing crosses while it's off."), { once: true });
    last.append(off); wrap.append(last);
  }
  // The passcode sheet. The phrase is typed here so they can see it; Luma keeps only a scrambled form and never sends it back.
  var lockState = { people: [] };   // var: the page is drawn before this line is reached
  function openLock() {
    const me = (lockState.people || []).find((p) => p.id === "owner") || {};
    const wrap = el("div", "lock");
    wrap.append(el("p", "hint", me.passcode
      ? "Say your passcode at home and Luma knows it's you. It's changed here, never out loud."
      : "Pick a short phrase to say out loud, like “blue kettle Tuesday”. Until Luma hears it, the room gets small talk and nothing of yours."));
    const field = (label, placeholder, value) => {
      const l = el("label", null, label), i = el("input");
      i.type = "text"; i.placeholder = placeholder; i.value = value || ""; i.maxLength = 80;
      i.autocomplete = "off"; i.autocapitalize = "off"; i.spellcheck = false;
      l.append(i); wrap.append(l); return i;
    };
    const phrase = field(me.passcode ? "New passcode (leave empty to keep yours)" : "Passcode", "blue kettle Tuesday", "");
    const greet = field("How Luma greets you", "wtw bro", me.greeting);
    const after = el("select");
    for (const [m, t] of [[10, "10 quiet minutes"], [30, "30 quiet minutes"], [60, "an hour"], [240, "four hours"], [0, "Never by itself"]]) {
      const o = el("option", null, t); o.value = String(m); o.selected = Number(lockState.quiet_minutes) === m; after.append(o);
    }
    const afterLabel = el("label", null, "Locks again after"); afterLabel.append(after); wrap.append(afterLabel);
    const actions = el("div", "actions");
    const save = el("button", "pill primary", "Save");
    save.type = "button";
    const send = (body) => api("/api/who", body);
    save.addEventListener("click", async () => {
      try {
        if (phrase.value.trim()) await send({ action: "choose", phrase: phrase.value.trim() });
        if (greet.value.trim() !== (me.greeting || "")) await send({ action: "greeting", line: greet.value.trim() });
        if (Number(after.value) !== Number(lockState.quiet_minutes)) await send({ action: "quiet", minutes: Number(after.value) });
        sheet.close(); toast(phrase.value.trim() ? "Saved. Say it at home and Luma knows it's you." : "Saved."); refresh();
      } catch (e) { toast(e.message); }
    });
    actions.append(save);
    if (me.passcode) {
      const toggle = el("button", "pill", lockState.locked ? "Unlock now" : "Lock now");
      const gone = el("button", "pill danger", "Remove passcode");
      toggle.type = gone.type = "button";
      toggle.addEventListener("click", async () => {
        try { await send({ action: lockState.locked ? "unlock" : "lock" }); sheet.close(); toast(lockState.locked ? "Unlocked." : "Locked."); refresh(); }
        catch (e) { toast(e.message); }
      });
      gone.addEventListener("click", () => {
        actions.replaceChildren(el("p", "confirm", "Remove your passcode? Anyone in the room can talk to Luma again."));
        const keep = el("button", "pill", "Keep it"), yes = el("button", "pill danger", "Remove it");
        keep.type = yes.type = "button";
        keep.addEventListener("click", () => actions.replaceChildren(save, toggle, gone));
        yes.addEventListener("click", async () => {
          try { await send({ action: "reset" }); sheet.close(); toast("Removed."); refresh(); }
          catch (e) { toast(e.message); }
        });
        actions.append(keep, yes);
      });
      actions.append(toggle, gone);
    }
    wrap.append(actions);
    openSheet("Passcode", wrap);
  }
  function openMemory(m) {
    const wrap = el("div");
    const area = el("textarea");
    area.value = m.text;
    area.maxLength = 2000;
    area.setAttribute("aria-label", "This memory");
    const actions = el("div", "actions");
    const save = el("button", "pill primary", "Save");
    const forget = el("button", "pill danger", "Forget it");
    save.type = forget.type = "button";
    save.addEventListener("click", async () => {
      try { await api("/api/memory/save", { id: m.id, text: area.value.trim() }); sheet.close(); toast("Saved. Luma will remember it that way."); refresh(); }
      catch (e) { toast(e.message); }
    });
    forget.addEventListener("click", () => {
      // confirm in place: say what happens, and label the buttons with what they do
      actions.replaceChildren(el("p", "confirm", "Forget this? Luma won't know it anymore, and you can't undo it."));
      const keep = el("button", "pill", "Keep it"), gone = el("button", "pill danger", "Forget it");
      keep.type = gone.type = "button";
      keep.addEventListener("click", () => actions.replaceChildren(save, forget));
      gone.addEventListener("click", async () => {
        try { await api("/api/memory/delete", { id: m.id }); sheet.close(); toast("Forgotten."); refresh(); }
        catch (e) { toast(e.message); }
      });
      actions.append(keep, gone);
    });
    actions.append(save, forget);
    wrap.append(area, actions);
    openSheet("Memory", wrap);
  }

  // ask from the top: the answer opens as a chat you can keep going in
  $("ask").addEventListener("submit", async (e) => {
    e.preventDefault();
    const input = $("ask-text"), text = input.value.trim();
    if (!text) return;
    input.value = "";
    const list = el("div"), wrap = el("div");
    list.append(bubble({ role: "you", text, at: Date.now() / 1000 }), bubble({ role: "luma", text: "…" }));
    wrap.append(list);
    openSheet("Luma", wrap);
    stageFor("thinking", 120000);
    try {
      const r = await api("/api/chat", { text });
      stageFor("speaking", 3200, (t) => 0.2 + 0.55 * Math.abs(Math.sin(t * 6.1) * Math.sin(t * 2.3)) * Math.max(0, 1 - t / 3.2));
      list.lastChild.replaceWith(bubble({ role: "luma", text: r.text || r.summary || "Done.", at: Date.now() / 1000 }));
      wrap.append(replyForm("main", list));
    } catch (err) { stageFor("idle", 1); list.lastChild.replaceWith(bubble({ role: "luma", text: err.message })); }
    refresh();
  });
  // It leans in while you type to it, and a tap on Luma is a tap on the ask bar.
  $("ask-text").addEventListener("input", () => stageFor("listening", 1600, (t) => 0.42 * Math.max(0, 1 - t / 0.5)));
  $("presence").addEventListener("click", () => $("ask-text").focus());
  // The bar over the stage is clear while the stage is on screen (see phone.css).
  try {
    new IntersectionObserver((seen) => document.body.classList.toggle("on-stage", seen.some((s) => s.isIntersecting)), { rootMargin: "-84px 0px 0px 0px" }).observe($("stage"));
  } catch (_) { document.body.classList.remove("on-stage"); }

  $("mic").addEventListener("click", async () => {
    const on = $("mic").getAttribute("aria-checked") === "true";
    try { await api("/api/setting", { key: "muted", value: on }); toast(on ? "Mic off. Luma can't hear anything now." : "Mic on. Luma's listening."); refresh(); }
    catch (e) { toast(e.message); }
  });
  $("nap").addEventListener("click", async () => {
    const napping = $("nap").dataset.napping === "1";
    try { await api("/api/setting", { key: "nap", value: !napping }); toast(napping ? "Luma's up." : "Luma's napping for 20 minutes. Say anything and it's up."); refresh(); }
    catch (e) { toast(e.message); }
  });
  $("lock").addEventListener("click", openLock);
  $("yes").addEventListener("click", openYes);
  $("homes").addEventListener("click", () => openHomes());
  $("vault").addEventListener("click", () => openVault());
  $("house").addEventListener("click", () => openHouse());
  $("yes-confirm").addEventListener("click", async () => {
    try { const r = await api("/api/yes", { action: "confirm", id: $("yes-card").dataset.id }); toast((r.done && r.done.text) || "Done."); refresh(); }
    catch (e) { toast(e.message); refresh(); }
  });
  $("welcome-yes").addEventListener("click", () => answerWelcome("yes"));
  $("welcome-no").addEventListener("click", () => answerWelcome("no"));
  $("yes-cancel").addEventListener("click", async () => {
    try { await api("/api/yes", { action: "cancel", id: $("yes-card").dataset.id }); toast("Left alone. Nothing was typed."); refresh(); }
    catch (e) { toast(e.message); }
  });
  $("plus-off").addEventListener("click", async () => {
    try { await api("/api/brain", { action: "plus_no" }); toast("Off. Luma is thinking at home again."); refresh(); }
    catch (e) { toast(e.message); }
  });
  $("state").addEventListener("click", () => document.getElementById("device").scrollIntoView({ behavior: "smooth" }));

  // the dock follows where you are
  const links = [...document.querySelectorAll(".dock a")];
  const watch = new IntersectionObserver((entries) => {
    for (const en of entries) if (en.isIntersecting) links.forEach((a) => a.classList.toggle("on", a.getAttribute("href") === "#" + en.target.id));
  }, { rootMargin: "-45% 0px -50% 0px" });
  ["today", "chats", "memory", "device"].forEach((id) => watch.observe($(id)));

  // ---------------------------------------------------------------- the tour ---
  // The first time the app opens: six short scenes that show how it works, each with its own light and a small
  // moving picture. Swipe, tap Next or the dots, or use the arrow keys; Escape skips. "How Luma works" replays it.
  const SEND = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 19V5M5 12l7-7 7 7"/></svg>';
  const TOUR = [
    { color: "var(--warm)", title: "Hi. I'm <em>Luma.</em>", say: "Talk to me out loud at home, or type to me here from anywhere. Same me, same memory.",
      art: () => { const a = el("div", "t-luma"); tourOrb(a); return a; } },
    { color: "var(--chat)", title: "Every talk, <em>kept as a chain.</em>", say: "Today's chats has each conversation from today. The lit dots around me are when we talked.",
      art: () => { const a = el("div", "t-chat"); a.append(el("p", "me", "what's on today?"), el("p", "lu", "Dentist at 3, then dinner with Sam at 7."), el("p", "me", "remind me at 2:30")); return a; } },
    { color: "var(--mem)", title: "I remember <em>what matters.</em>", say: "Swipe through what I know about you. Tap a card to fix it or forget it. It's all yours.",
      art: () => { const a = el("div", "t-deck"); const c1 = el("div", "c c1"); c1.append(el("span", null, "🎂"), el("b", null, "Your mom's birthday is June 3")); a.append(el("div", "c c3"), el("div", "c c2"), c1); return a; } },
    { color: "var(--warm)", title: "Your Luma, <em>at a glance.</em>", say: "See how much room is left, turn the mic off from anywhere, and see where I'm thinking.",
      art: () => { const a = el("div", "t-device"); const mic = el("div", "t-mic"); mic.append(el("i"), el("span", null, "Microphone")); a.append(dots("20"), el("div", "unit", "GB left"), mic); return a; } },
    { color: "var(--violet)", title: "I ask <em>before I act.</em>", say: "When something would send, buy or change things on your computer, I show you first and wait for your OK.",
      art: () => { const a = el("div", "t-approve"); const b = el("div", "b"); b.append(el("span", "no", "Not now"), el("span", "ok", "Send it")); a.append(el("p", "k", "Waiting for your OK"), el("p", "q", "Text Mom?"), el("p", "m", "“Happy birthday! Lunch on Sunday?”"), b, el("div", "done", "Sent ✓")); return a; } },
    { color: "var(--chat)", title: "Ready <em>when you are.</em>", say: "Ask me anything up top, or just say “hey Luma” at home.", last: true,
      art: () => { const a = el("div", "t-bar"); const send = el("b", "t-send"); send.innerHTML = SEND; a.append(el("span", "t-type", "what's on today?"), el("i", "t-caret"), send); return a; } },
  ];
  // The first slide is Luma itself: its liquid orb, moving through what it does (rest, listen, think, speak) so you
  // see it pour from one into the next. If this phone can't draw it, the warm ball and rings stand in.
  function tourOrb(host) {
    const orb = luma(host, "idle", { look: "water", size: 0.38 });
    if (!orb) { host.className = ""; host.innerHTML = '<div class="t-orb"><i></i><i></i><i></i><b></b></div><div class="t-wave"><i></i><i></i><i></i><i></i><i></i></div>'; return; }
    let calm = false;
    try { calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches; } catch (_) { /* it moves */ }
    if (calm) return;
    const round = ["idle", "listening", "thinking", "speaking"], began = performance.now();
    const beat = setInterval(() => {
      if (orb.gone) { clearInterval(beat); return; }   // the tour closed and took the orb with it
      const t = (performance.now() - began) / 1000, mood = round[Math.floor(t / 2.8) % round.length];
      const voice = Math.abs(Math.sin(t * 6.1) * Math.sin(t * 2.3));
      orb.set(mood, mood === "speaking" ? 0.25 + 0.5 * voice : mood === "listening" ? 0.4 * voice : 0);
    }, 90);
  }
  const tour = { at: 0, scenes: [], seenKey: "luma-phone-tour" };
  const tourSeen = () => { try { return localStorage.getItem(tour.seenKey) === "1"; } catch (_) { return false; } };
  function tourGo(n) {
    const next = Math.max(0, Math.min(TOUR.length - 1, n));
    const dir = next >= tour.at ? 1 : -1;
    tour.scenes.forEach((sc, i) => {
      sc.style.setProperty("--dir", dir);
      sc.classList.toggle("on", i === next);
      sc.classList.toggle("out", i < next);
      sc.classList.toggle("wait", i > next);
      sc.setAttribute("aria-hidden", String(i !== next));
      if (i === next) { sc.querySelector("h2").id = "tour-title"; void sc.offsetWidth; }
      else sc.querySelector("h2").removeAttribute("id");
    });
    tour.at = next;
    $("tour").style.setProperty("--tc", TOUR[next].color);
    [...$("tour-dots").children].forEach((d, i) => d.setAttribute("aria-selected", String(i === next)));
    $("tour-next").textContent = TOUR[next].last ? "Start" : "Next";
  }
  function tourOpen() {
    const stage = $("tour-stage"), dotsBox = $("tour-dots");
    stage.replaceChildren(); dotsBox.replaceChildren();
    tour.scenes = TOUR.map((t, i) => {
      const sc = el("section", "tour-scene wait");
      const art = el("div", "tour-art");
      art.setAttribute("aria-hidden", "true");
      art.append(t.art());
      const h = el("h2"); h.innerHTML = t.title;
      sc.append(art, h, el("p", "say", t.say));
      stage.append(sc);
      const d = el("button");
      d.type = "button";
      d.setAttribute("role", "tab");
      d.setAttribute("aria-label", `Step ${i + 1} of ${TOUR.length}`);
      d.addEventListener("click", () => tourGo(i));
      dotsBox.append(d);
      return sc;
    });
    tour.at = 0;
    $("tour").classList.remove("leaving");
    $("tour").hidden = false;
    document.body.style.overflow = "hidden";
    tourGo(0);
    $("tour-next").focus({ preventScroll: true, focusVisible: false });
  }
  function tourClose() {
    try { localStorage.setItem(tour.seenKey, "1"); } catch (_) { /* this phone forgets; it shows again next time */ }
    $("tour").classList.add("leaving");
    document.body.style.overflow = "";
    setTimeout(() => { $("tour").hidden = true; $("tour-stage").replaceChildren(); stageMount(); $("ask-text").focus({ preventScroll: true }); }, 550);
  }
  $("tour-next").addEventListener("click", () => (TOUR[tour.at].last ? tourClose() : tourGo(tour.at + 1)));
  $("tour-skip").addEventListener("click", tourClose);
  $("tour-again").addEventListener("click", tourOpen);
  $("tour").addEventListener("keydown", (e) => {
    if (e.key === "ArrowRight") { tourGo(tour.at + 1); e.preventDefault(); }
    else if (e.key === "ArrowLeft") { tourGo(tour.at - 1); e.preventDefault(); }
    else if (e.key === "Escape") { tourClose(); e.preventDefault(); }
  });
  let tourX = null;
  $("tour-stage").addEventListener("pointerdown", (e) => { tourX = e.clientX; });
  $("tour-stage").addEventListener("pointerup", (e) => {
    if (tourX == null) return;
    const dx = e.clientX - tourX;
    tourX = null;
    if (Math.abs(dx) > 40) tourGo(tour.at + (dx < 0 ? 1 : -1));
  });
  if (!tourSeen()) tourOpen(); else stageMount();

  refresh();
  const tick = () => { clearInterval(timer); timer = setInterval(() => { if (!document.hidden && !sheet.open) refresh(); }, 15000); };
  tick();
  document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
})();
