// Setting Luma up on a computer (the owner, Dec 16: "make mine even better ... instant control is easy to set up as
// well as connectors, one stop shop"). A short talk with Luma on its own dark stage: hello, one real thing done on the
// desktop, what Luma may do on this computer (each row has one button and ticks itself when it's true), then home,
// phone, passwords and apps in one place. Everything can be skipped; what's left waits under Getting started on Home.
//
// The page never decides what's done: /api/setup says (luma.control.setup), and this draws it. Text from the server
// is only ever set as text.
(function () {
  "use strict";

  const MARK = {
    note: '<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4M9 12h6M9 16h4"/>',
    moon: '<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/>',
    bolt: '<path d="M13 2 5 13h6l-1 9 8-11h-6z"/>',
    app: '<rect x="4" y="4" width="16" height="16" rx="4"/><path d="M9 12h6M12 9v6"/>',
    folder: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    home: '<path d="M4 11 12 4l8 7v8a1 1 0 0 1-1 1h-4v-6h-6v6H5a1 1 0 0 1-1-1z"/>',
    phone: '<rect x="7" y="2.5" width="10" height="19" rx="2.5"/><path d="M11 18h2"/>',
    key: '<circle cx="8" cy="14" r="4"/><path d="m11 11 8-8M16 6l3 3"/>',
    grid: '<rect x="4" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.5"/>',
    check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
  };
  function mark(name) {
    const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("fill", "none"); s.setAttribute("stroke", "currentColor");
    s.setAttribute("stroke-width", "1.7"); s.setAttribute("stroke-linecap", "round"); s.setAttribute("stroke-linejoin", "round");
    s.setAttribute("aria-hidden", "true");
    s.innerHTML = MARK[name] || "";   // only ever one of the drawings above
    return s;
  }
  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }
  function button(label, cls, onClick) {
    const b = el("button", "lsu-btn " + (cls || ""), label);
    b.type = "button";
    if (onClick) b.addEventListener("click", onClick);
    return b;
  }

  const NEXT = { tried: "Try one thing", instant: "Turn on instant control", home: "Connect your home", phone: "Pair your phone", passwords: "Save your passwords", apps: "Connect your apps" };
  const STEP_OF = { tried: "try", instant: "computer", home: "connect", phone: "connect", passwords: "connect", apps: "connect" };
  const ORDER = ["hello", "try", "computer", "connect"];
  let showing = null;

  // ---------------------------------------------------------------- the talk ---
  async function open(deps, opts) {
    opts = opts || {};
    if (showing) return showing;
    let view;
    try { view = (await deps.api("/api/setup?mac=1")).setup; } catch (e) { if (opts.loud) deps.toast(e.message); return null; }

    const root = el("div", "lsu");
    root.setAttribute("role", "dialog"); root.setAttribute("aria-modal", "true"); root.setAttribute("aria-label", "Set up Luma");
    const top = el("header", "lsu-top");
    const body = el("span", "lsu-orb");
    const orb = deps.orb ? deps.orb(body) : null;
    const skip = button(view.finished ? "Close" : "Skip for now", "lsu-quiet", () => close(true));
    top.append(body, el("span", "lsu-name", "Luma"), skip);
    const talk = el("main", "lsu-talk");
    talk.setAttribute("aria-live", "polite");
    const col = el("div", "lsu-col");
    talk.append(col);
    const foot = el("footer", "lsu-foot");
    const dashes = el("div", "lsu-dashes");
    dashes.setAttribute("aria-hidden", "true");
    for (let i = 0; i < ORDER.length; i++) dashes.append(el("i"));
    const acts = el("div", "lsu-acts");
    foot.append(acts, dashes);
    root.append(top, talk, foot);
    document.body.append(root);
    document.body.classList.add("setting-up");

    let timer = null, alive = true, at = null;
    const mood = (m) => { try { if (orb && orb.set) orb.set(m); } catch (_) { /* the orb is decoration */ } };
    const warm = () => { mood("speaking"); setTimeout(() => alive && mood("idle"), 1400); };
    const say = (text, big) => { const p = el("p", big ? "lsu-say lsu-big" : "lsu-say", text); col.append(p); p.scrollIntoView({ block: "end", behavior: "smooth" }); return p; };
    const you = (text) => col.append(el("p", "lsu-you", text));
    const footer = (...buttons) => { acts.replaceChildren(...buttons.filter(Boolean)); };
    const progress = (step) => { at = step; const n = ORDER.indexOf(step); [...dashes.children].forEach((d, i) => d.classList.toggle("on", i === n)); };
    const refresh = async (mac) => { try { view = (await deps.api("/api/setup" + (mac ? "?mac=1" : ""))).setup; } catch (_) { /* Luma isn't answering: keep what we had */ } return view; };
    const watch = (fn, ms) => { clearInterval(timer); timer = setInterval(() => { if (alive && !document.hidden) fn(); }, ms); };
    async function close(skipped) {
      if (!alive) return;
      alive = false; clearInterval(timer);
      try { await deps.api("/api/setup", { action: "finish" }); } catch (_) { /* asked again next time */ }
      try { if (orb && orb.stop) orb.stop(); } catch (_) { /* gone already */ }
      root.remove(); document.body.classList.remove("setting-up");
      showing = null;
      if (deps.closed) deps.closed(skipped === true);
    }
    root.addEventListener("keydown", (e) => { if (e.key === "Escape" && !document.querySelector(".sheet-backdrop:not([hidden])")) close(true); });

    // One row of a card: what it is in a few words, and one button that becomes a tick when it's true.
    function row(icon, title, sub) {
      const r = el("div", "lsu-row"), what = el("div", "lsu-what"), side = el("div", "lsu-side"), more = el("div", "lsu-more");
      const m = el("span", "lsu-mark"); m.append(mark(icon));
      what.append(el("strong", null, title), el("span", null, sub));
      r.append(m, what, side);
      const wrap = el("div", "lsu-item"); wrap.append(r, more);
      const api = {
        wrap, more,
        ask(label, onClick) { const b = button(label, "lsu-allow", async () => { b.disabled = true; try { await onClick(b); } catch (e) { deps.toast(e.message); } finally { if (b.isConnected) b.disabled = false; } }); side.replaceChildren(b); return b; },
        busy(label) { const s = el("span", "lsu-busy", label); side.replaceChildren(s); },
        done(label) { const s = el("span", "lsu-done", label || "Done"); s.prepend(mark("check")); side.replaceChildren(s); wrap.classList.add("is-done"); },
        cant(label) { side.replaceChildren(el("span", "lsu-busy", label)); },
        note(text) { more.replaceChildren(...(text ? [el("p", "lsu-hint", text)] : [])); },
      };
      return api;
    }
    function card(...rows) { const c = el("div", "lsu-card"); c.append(...rows.map((r) => r.wrap)); col.append(c); c.scrollIntoView({ block: "end", behavior: "smooth" }); return c; }

    // ---- 1. hello
    function hello() {
      progress("hello");
      say(view.name ? `Hey, ${view.name}.` : "Hey. I'm Luma.", true);
      say("I'm here on this computer with you. Give me two minutes and I'll show you what I can do, then you choose what I'm allowed to. Skip anything you like.");
      if (view.name) return footer(button("Continue", "lsu-main", () => tryOne()));
      const form = el("form", "lsu-ask"), input = el("input");
      Object.assign(input, { type: "text", placeholder: "What should I call you?", maxLength: 40, autocomplete: "given-name" });
      input.setAttribute("aria-label", "What should I call you?");
      const go = button("Continue", "lsu-main"); go.type = "submit";
      form.append(input);
      col.append(form);
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        const name = input.value.trim();
        if (name) { try { await deps.api("/api/profile", { name }); await refresh(); } catch (err) { return deps.toast(err.message); } you(name); say(`Good to meet you, ${view.name || name}.`); }
        form.remove(); tryOne();
      });
      footer(go); go.addEventListener("click", () => form.requestSubmit());
      input.focus();
    }

    // ---- 2. one real thing, done on their desktop because they tapped
    function tryOne() {
      progress("try");
      say("First, one small thing, so you can see how this works. Pick one.");
      const picks = el("div", "lsu-picks");
      const pick = (icon, label, run) => {
        const b = el("button", "lsu-pick"); b.type = "button";
        b.append(mark(icon), el("span", null, label));
        b.addEventListener("click", async () => {
          for (const x of picks.children) x.disabled = true;
          mood("thinking");
          try { await run(label); picks.remove(); } catch (e) { mood("idle"); deps.toast(e.message); for (const x of picks.children) x.disabled = false; }
        });
        picks.append(b);
      };
      pick("note", "Leave a note on my Desktop", async (label) => {
        const r = (await deps.api("/api/setup", { action: "note" })).setup;
        view = r; you(label); warm();
        say(`Done. It's on your ${r.note.where === "Desktop" ? "Desktop" : "computer"}.`);
        const f = el("div", "lsu-file"), m = el("span", "lsu-mark"); m.append(mark("note"));
        const w = el("div", "lsu-what"); w.append(el("strong", null, r.note.name), el("span", null, "A note"));
        f.append(m, w, button("Show in Finder", "lsu-allow", () => deps.api("/api/setup", { action: "reveal" }).catch((e) => deps.toast(e.message))));
        col.append(f);
        say("That was me doing something on your computer, because you tapped. Nothing happens here without you.");
        footer(button("Continue", "lsu-main", () => computer()));
      });
      if (deps.theme) pick("moon", deps.theme.dark() ? "Change the app to light" : "Change the app to dark", async (label) => {
        deps.theme.set(deps.theme.dark() ? "light" : "dark"); you(label); warm();
        say("Done. Say “go back to how it was” any time, or change it in Settings.");
        footer(button("Continue", "lsu-main", () => computer()));
      });
      col.append(picks); picks.scrollIntoView({ block: "end", behavior: "smooth" });
      footer(button("Not now", "lsu-quiet", () => { picks.remove(); computer(); }));
    }

    // ---- 3. what Luma may do on this computer: one button a row, and each ticks itself
    function computer() {
      progress("computer");
      say("What should I be able to do on this computer? Turn on what you want. You can change any of it later in Settings.");
      const instant = row("bolt", "Do what I say, right away", "Say “click Send”, “type hello” or “new tab” and it's done. Paying and deleting still ask. Anyone in the room can say it.");
      const apps = row("app", "Open apps", "Like “open Notes” or “open Spotify”.");
      const folders = row("folder", "Look in my folders", "Desktop, Documents and Downloads. I find and read files. I never change or delete them.");
      const waiting = () => {
        instant.busy("Waiting for macOS");
        instant.note("macOS is asking. Find Luma in the list it opened and flip its switch. I'll notice by myself.");
        const again = button("Open that page again", "lsu-link", async () => { try { if (deps.desk && deps.desk.macAccess) await deps.desk.macAccess(true); else await deps.api("/api/setup", { action: "ask" }); } catch (e) { deps.toast(e.message); } });
        instant.more.append(again);
      };
      // macOS keeps a second yes, for the clicks and keys themselves ("Luma wants access to control System Events").
      // Luma asks for it here, right after the first, so it never comes up in the middle of "click send".
      let asked2 = "";
      const second = (no) => {
        const now = no ? "no" : "asking";
        if (asked2 === now) return;
        asked2 = now;
        instant.busy(no ? "One switch left" : "One more yes");
        instant.note(no ? "macOS said no to the last part. In the page I opened, find Luma and switch on System Events. I'll notice by myself."
          : "Nearly there. macOS is asking if Luma may control System Events. Choose Allow.");
        if (no) instant.more.append(button("Open that page", "lsu-link", async () => { try { view = (await deps.api("/api/setup", { action: "events" })).setup; } catch (e) { deps.toast(e.message); } }));
      };
      const paint = () => {
        const i = view.instant;
        if (!i.can) { instant.cant("On a Mac for now"); }
        else if (i.done) { if (!instant.wrap.classList.contains("is-done")) { instant.done(); instant.note(""); warm(); } }
        else if (i.on && i.allowed) { second(i.events === false); }
        else if (i.on) { if (!instant.more.childElementCount) waiting(); }
        else {
          instant.ask("Allow", async () => {
            const inApp = Boolean(deps.desk && deps.desk.macAccess);
            view = (await deps.api("/api/setup", { action: "instant", quiet: inApp })).setup;
            if (inApp) { try { await deps.desk.macAccess(true); } catch (_) { /* the page still opens from Luma's side next */ } await refresh(true); }
            paint();
          });
        }
        if (view.computer.apps) apps.done(); else apps.ask("Allow", async () => { view = (await deps.api("/api/setup", { action: "open_apps" })).setup; paint(); });
        if (view.computer.folders) folders.done(); else folders.ask("Allow", async () => { view = (await deps.api("/api/setup", { action: "folders" })).setup; paint(); });
      };
      card(instant, apps, folders);
      paint();
      watch(async () => { if (at === "computer" && view.instant.on && !view.instant.done) { await refresh(true); paint(); } }, 1500);
      footer(button("Continue", "lsu-main", () => connect()));
    }

    // ---- 4. their things, in one place
    function connect() {
      progress("connect");
      say("Now your things. Each one is a single step, and you can add more any time.");
      const home = row("home", "Your home", "TVs, speakers, lights and plugs on your Wi-Fi.");
      const phone = row("phone", "Your phone", "It confirms a payment or an open door with one tap.");
      const pass = row("key", "Your passwords", "Sealed on this computer. Never sent anywhere.");
      const apps = row("grid", "Your apps", "Email, calendar, notes and more.");
      const paint = () => {
        if (view.home) { home.done(`${view.home} connected`); if (!home.more.childElementCount) home.more.append(button("See them", "lsu-link", () => deps.sheets.home())); }
        else if (!home.wrap.dataset.looking) home.ask("Find my devices", async () => {
          home.wrap.dataset.looking = "1"; home.busy("Looking on your Wi-Fi"); mood("thinking");
          let r = null;
          try { r = await deps.api("/api/house", { action: "connect_all" }); } catch (e) { deps.toast(e.message); }
          delete home.wrap.dataset.looking; mood("idle");
          await refresh();
          const found = r && r.found ? r.found.length : 0, steps = r && r.found ? r.found.filter((f) => !f.connected).length : 0;
          if (!view.home) home.note(found ? `Found ${found}. ${steps === 1 ? "It needs" : "They need"} one step each.` : "Nothing answered yet. Check this computer and your devices are on the same Wi-Fi, then try again.");
          if (!view.home && found) home.more.append(button("Finish connecting", "lsu-link", () => deps.sheets.home()));
          if (view.home) warm();
          paint();
        });
        if (view.phone) { phone.done("Paired"); phone.note(""); }
        else if (!phone.more.childElementCount) phone.ask("Pair", async () => {
          const st = await deps.api("/api/state"), ph = st.phone || {};
          if (!ph.origin) {
            if (!(ph.addresses || []).length) throw new Error("Connect this computer to your home Wi-Fi first.");
            await deps.api("/api/phone/start", { host: ph.addresses[0] });
          }
          const d = await deps.api("/api/phone/invite", {});
          const img = el("img", "lsu-qr");
          Object.assign(img, { src: d.qr, alt: "Scan with your phone's camera to pair it", width: 168, height: 168 });
          phone.busy("Waiting for your phone");
          phone.more.replaceChildren(img, el("p", "lsu-hint", "Point your phone's camera at this. Same Wi-Fi as this computer. The first time, your phone says it doesn't know this connection: that's your own computer, so go on."));
          img.scrollIntoView({ block: "end", behavior: "smooth" });
        });
        if (view.passwords.keys || view.passwords.signins) pass.done(view.passwords.signins ? `${view.passwords.signins} saved` : "Set");
        else pass.ask("Set up", async () => { await deps.sheets.passwords(); });
        if (view.apps) apps.done(`${view.apps} connected`);
        else apps.ask("Choose", async () => { await close(false); deps.go("apps"); });
      };
      card(home, phone, pass, apps);
      paint();
      watch(async () => { if (at === "connect") { await refresh(); paint(); } }, 2500);
      footer(button("Finish", "lsu-main", () => finish()));
    }

    // ---- done
    async function finish() {
      clearInterval(timer);
      await refresh(true);
      at = "done"; [...dashes.children].forEach((d) => d.classList.add("on"));
      warm();
      say(view.name ? `You're set, ${view.name}.` : "You're set.", true);
      const left = view.list.filter((i) => !i.done).length;
      say(left ? `${view.done} of ${view.of} ready. The rest waits under Getting started, whenever you want it.` : "Everything's ready. Just talk to me.");
      skip.hidden = true;
      footer(button("Talk to Luma", "lsu-main", async () => { await close(false); if (deps.talk) deps.talk(); }), button("Go to Home", "lsu-quiet", () => close(false)));
    }

    const start = { hello, try: tryOne, computer, connect }[opts.at] || hello;
    if (start !== hello) { say(view.name ? `Hey, ${view.name}.` : "Hey.", true); }
    start();
    showing = { close };
    return showing;
  }

  // ------------------------------------------------- Getting started, on Home ---
  // One slim card: how far along, and the next thing. Gone when everything's done or they put it away.
  function card(view, deps) {
    if (!view || view.hidden || view.done >= view.of) return null;
    const next = view.list.find((i) => !i.done);
    const c = el("section", "lsu-start");
    c.setAttribute("aria-label", "Getting started");
    const head = el("div", "lsu-start-head");
    head.append(el("strong", null, "Getting started"), el("span", null, `${view.done} of ${view.of}`));
    const bar = el("div", "lsu-bar"), fill = el("i");
    fill.style.width = Math.round((view.done / view.of) * 100) + "%";
    bar.append(fill);
    const go = button(NEXT[next.id] || "Continue", "lsu-start-go", () => open(deps, { at: STEP_OF[next.id], loud: true }));
    const hide = button("", "lsu-start-x", async () => { try { await deps.api("/api/setup", { action: "hide" }); } catch (_) { /* it stays */ } c.remove(); });
    hide.setAttribute("aria-label", "Put Getting started away");
    hide.textContent = "×";
    c.append(head, bar, go, hide);
    return c;
  }

  window.LumaSetup = { open, card };
})();
