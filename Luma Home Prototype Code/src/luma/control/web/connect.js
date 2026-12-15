// Your home, connected: one screen both apps draw (the owner, Dec 15: "everything connectable needs to be one step";
// "have the connectors section look beautiful"). A big count of what's connected, one button that looks on the Wi-Fi
// and connects everything that needs nothing, a row of shelves (TVs, Speakers, Lights, ...), a row a thing with one
// line and one pill, and a search box. What needs a step of its own says which: the bridge's button, or one sign-in.
// The garage and the locks keep their own two buttons: that tap is the owner's yes.
//
// Everything a device calls itself is a stranger's text: it's only ever set as text, never as markup.
(function () {
  "use strict";
  const SHELVES = [["tv", "TVs"], ["speaker", "Speakers"], ["light", "Lights"], ["plug", "Plugs"], ["climate", "Climate"], ["door", "Doors"], ["hub", "Hubs"], ["other", "Other"]];
  const ONE = { tv: "TV", speaker: "Speaker", light: "Light", plug: "Plug", climate: "Thermostat", door: "Door", hub: "Hub", other: "Device" };
  const VIA = { ha: "Home Assistant", hue: "Philips Hue", roku: "Roku" };
  const DRAWN = {
    tv: '<rect x="3" y="5" width="18" height="12" rx="2"/><path d="M8 21h8M12 17v4"/>',
    speaker: '<rect x="6" y="3" width="12" height="18" rx="3"/><circle cx="12" cy="14" r="3"/><path d="M12 7.5h.01"/>',
    light: '<path d="M9 18h6M10 21h4"/><path d="M12 3a6 6 0 0 0-3.6 10.8c.6.5 1 1.2 1.1 2h5c.1-.8.5-1.5 1.1-2A6 6 0 0 0 12 3z"/>',
    plug: '<path d="M9 3v5M15 3v5"/><path d="M6 8h12v3a6 6 0 0 1-12 0z"/><path d="M12 17v4"/>',
    climate: '<path d="M10 4a2 2 0 0 1 4 0v9.3a4 4 0 1 1-4 0z"/><path d="M12 9v7"/>',
    door: '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
    hub: '<path d="M4 11l8-7 8 7"/><path d="M6 10v10h12V10"/><path d="M10 20v-5h4v5"/>',
    other: '<circle cx="6" cy="6" r="1.5"/><circle cx="18" cy="6" r="1.5"/><circle cx="6" cy="18" r="1.5"/><circle cx="18" cy="18" r="1.5"/><circle cx="12" cy="12" r="1.5"/>',
    find: '<circle cx="11" cy="11" r="6"/><path d="M20 20l-4.5-4.5"/>',
    done: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  };
  function el(tag, cls, text) { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; }
  function drawn(name) {
    const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    for (const [k, v] of [["viewBox", "0 0 24 24"], ["fill", "none"], ["stroke", "currentColor"], ["stroke-width", "1.7"], ["stroke-linecap", "round"], ["stroke-linejoin", "round"], ["aria-hidden", "true"]]) s.setAttribute(k, v);
    s.innerHTML = DRAWN[name] || DRAWN.other;      // one of the drawings above, never anything read from a device
    return s;
  }
  function pill(label, cls, press, name) {
    const b = el("button", "cx-pill" + (cls ? " " + cls : ""), label);
    b.type = "button";
    if (name) b.setAttribute("aria-label", name);
    b.addEventListener("click", () => press(b));
    return b;
  }

  // open(host, deps): deps = { api(path, body), toast(text), go(url), changed(), more(host, page, again), touch }
  async function open(host, deps) {
    const state = host._cx || (host._cx = { found: [], shelf: "all", q: "", note: "" });
    host.classList.add("cx");
    host.classList.toggle("cx-touch", !!deps.touch);
    let page;
    try { page = (await deps.api("/api/house")).house; } catch (e) { host.replaceChildren(el("p", "cx-note", e.message)); return; }
    if (!page || !page.devices) { host.replaceChildren(el("p", "cx-note", "Ask a grown-up to set up the house.")); return; }
    const again = () => open(host, deps);
    const send = async (body, done) => {
      try {
        const r = await deps.api("/api/house", body);
        if (r.go) { deps.go(r.go); return r; }
        if (done || r.done) deps.toast(r.done || done);
        if (deps.changed) deps.changed();
        return r;
      } catch (e) { deps.toast(e.message); return null; }
    };
    const hubs = {};
    for (const h of page.hubs) hubs[h.hub] = h;
    const items = [];
    for (const d of page.devices) {
      const hub = hubs[d.via] || {};
      const via = VIA[hub.kind] || "Wi-Fi";
      items.push({ name: d.name, shelf: d.shelf || "other", line: `${ONE[d.shelf] || "Device"} · ${hub.ok === false ? "not answering just now" : via}`, device: d });
    }
    for (const f of state.found) {
      if (f.connected || (f.hub === "ha" && hubs.ha) || (f.hub === "hue" && hubs.hue)) continue;
      items.push({ name: f.name, shelf: f.shelf || "other", line: f.what ? `${f.what}. ${f.how}` : f.step === "none" ? "Found on your Wi-Fi." : f.how, found: f });
    }
    const using = page.devices.filter((d) => d.use).length;
    host.replaceChildren();

    // -- the count, and the one button ------------------------------------------------------------------------------
    const hero = el("div", "cx-hero");
    const words = el("div", "cx-words");
    words.append(el("h3", "cx-title", !using ? "Connect your home" : using === 1 ? "thing connected" : "things connected"),
      el("p", "cx-lead", using
        ? "Just say it: “turn the TV up”, “dim the lights”, “play jazz in the kitchen”."
        : "Connect once and it stays connected. One press looks on your Wi-Fi and connects your TV, speakers, lights and plugs."));
    if (using) hero.append(el("p", "cx-count", String(using)));
    hero.append(words);
    const find = pill(using || state.found.length ? "Find more" : "Find my devices", "cx-main", async () => {
      find.disabled = true; find.lastChild.textContent = "Looking on your Wi-Fi…";
      let r;
      try { r = await deps.api("/api/house", { action: "connect_all" }); } catch (e) { deps.toast(e.message); return again(); }
      state.found = r.found || [];
      const added = r.added || [], failed = r.failed || [], have = (r.house && r.house.hubs || []).map((h) => h.kind), waiting = state.found.filter((f) => !f.connected && (f.step === "button" || f.step === "signin") && !have.includes(f.hub)).length;
      state.note = added.length ? `Connected ${added.length}: ${added.join(", ")}.` : state.found.length ? "Nothing new to connect." : "Nothing found yet. Check this and your devices are on the same Wi-Fi.";
      if (waiting) state.note += ` ${waiting} more ${waiting === 1 ? "needs" : "need"} one step.`;
      state.why = failed.map((f) => `${f.name}: ${f.why}`);
      if (deps.changed) deps.changed();
      again();
    });
    find.prepend(drawn("find"));
    host.append(hero, find);
    if (state.note) { const note = el("p", "cx-note cx-said", state.note); note.setAttribute("role", "status"); host.append(note); }
    for (const why of state.why || []) host.append(el("p", "cx-note", why));
    if (page.hubs.length && !page.on) {
      const off = el("div", "cx-row");
      off.append(el("div", "cx-what", "Home is switched off, so Luma isn't using any of this."), pill("Turn on", "cx-dark", async () => { await send({ action: "on" }, "Home is on."); again(); }));
      host.append(off);
    }

    // -- the shelves ---------------------------------------------------------------------------------------------------
    const counts = {};
    for (const it of items) counts[it.shelf] = (counts[it.shelf] || 0) + 1;
    if (state.shelf !== "all" && !counts[state.shelf]) state.shelf = "all";
    const list = el("ul", "cx-list");
    if (items.length) {
      const chips = el("div", "cx-chips");
      chips.setAttribute("role", "tablist");
      chips.setAttribute("aria-label", "Kinds of thing");
      for (const [key, label] of [["all", "All"], ...SHELVES.filter(([k]) => counts[k])]) {
        const chip = pill(label, "cx-chip" + (state.shelf === key ? " on" : ""), () => { state.shelf = key; again(); });
        chip.setAttribute("role", "tab");
        chip.setAttribute("aria-selected", String(state.shelf === key));
        chip.append(el("span", "cx-n", String(key === "all" ? items.length : counts[key])));
        chips.append(chip);
      }
      host.append(chips);
    }

    // -- a row a thing ---------------------------------------------------------------------------------------------------
    const shown = () => {
      const q = state.q.trim().toLowerCase();
      list.replaceChildren();
      const rows = items.filter((it) => (state.shelf === "all" || it.shelf === state.shelf) && (!q || (it.name + " " + it.line).toLowerCase().includes(q)));
      for (const it of rows.slice(0, 120)) {
        const li = el("li", "cx-row"), what = el("div", "cx-what"), does = el("div", "cx-does");
        const mark = el("span", "cx-mark"); mark.append(drawn(it.shelf));
        const line = el("small", null, it.line);
        what.append(el("strong", null, it.name), line);
        const d = it.device, f = it.found;
        if (d && d.opens) {            // the garage and the locks: the tap is the yes
          does.append(pill(d.kind === "lock" ? "Lock" : "Close", "", async () => { await send({ action: "close", id: d.id }, "Done."); }, `${d.kind === "lock" ? "Lock" : "Close"} ${d.name}`),
            pill(d.kind === "lock" ? "Unlock" : "Open", "cx-dark", async () => { await send({ action: "open", id: d.id }, "Done."); }, `${d.kind === "lock" ? "Unlock" : "Open"} ${d.name}`));
        } else if (d) {
          const b = pill(d.use ? "Connected" : "Off", d.use ? "cx-on" : "cx-quiet", async () => { await send({ action: "use", id: d.id, on: !d.use }); again(); },
            `${d.name}: ${d.use ? "connected. Press to stop Luma using it" : "off. Press to let Luma use it"}`);
          if (d.use) b.prepend(drawn("done"));
          does.append(b);
        } else if (f.step === "none") {
          does.append(pill("Connect", "cx-dark", async () => { const r = await send({ action: "connect", hub: f.hub, where: f.where }, `${f.name} is connected.`); if (r) f.connected = true; again(); }, `Connect ${f.name}`));
        } else if (f.step === "button") {
          does.append(pill("Pair", "cx-dark", async (b) => {
            b.disabled = true;
            for (let i = 0; i < 20; i++) {        // asked every few seconds until the bridge's button is pressed: a minute at most
              const got = await send({ action: "hue", where: f.where });
              if (!got) break;
              if (!got.waiting) { deps.toast("Your lights are connected."); f.connected = true; return again(); }
              line.textContent = got.text; b.textContent = "Waiting…";
              await new Promise((ok) => setTimeout(ok, 3000));
              if (!host.isConnected) return;
            }
            again();
          }, `Pair ${f.name}`));
        } else if (f.step === "signin" || !hubs.ha) {
          const ha = state.found.find((x) => x.hub === "ha");
          does.append(pill("Sign in", "cx-dark", () => send({ action: "ha_start", where: (f.hub === "ha" ? f.where : ha && ha.where) || "" }), f.hub === "ha" ? "Sign in to Home Assistant" : `Sign in to Home Assistant to use ${f.name}`));
        } else {
          does.append(pill("Check again", "", async () => { await send({ action: "refresh" }, "Checked Home Assistant again."); again(); }, `Check Home Assistant again for ${f.name}`));
        }
        li.append(mark, what, does);
        list.append(li);
      }
      if (!rows.length && items.length) list.append(el("li", "cx-none", "Nothing by that name."));
    };
    shown();
    host.append(list);
    if (items.length > 5) {
      const search = el("input", "cx-search");
      Object.assign(search, { type: "search", placeholder: "Search your home", value: state.q, autocomplete: "off", spellcheck: false });
      search.setAttribute("aria-label", "Search your home");
      search.addEventListener("input", () => { state.q = search.value; shown(); });
      host.append(search);
    }

    // -- the rest, one tap further ---------------------------------------------------------------------------------------
    const more = el("details", "cx-more");
    more.append(el("summary", null, "More"));
    if (page.hubs.length) {
      more.append(el("h4", null, "Connected"));
      for (const h of page.hubs) {
        const row = el("div", "cx-row");
        const what = el("div", "cx-what");
        what.append(el("strong", null, h.name), el("small", null, h.ok === false ? "Not answering just now." : `${h.count} ${h.count === 1 ? "thing" : "things"}`));
        row.append(what, pill("Forget", "", async () => { await send({ action: "forget", hub: h.hub }, `${h.name} forgotten.`); again(); }, `Forget ${h.name}`));
        more.append(row);
      }
    }
    more.append(el("h4", null, "Home Assistant somewhere else"));
    const other = el("div", "cx-row"), where = el("input", "cx-search");
    Object.assign(where, { type: "url", placeholder: "https://…", autocomplete: "off", spellcheck: false });
    where.setAttribute("aria-label", "Home Assistant address");
    other.append(where, pill("Sign in", "", () => send({ action: "ha_start", where: where.value.trim() }), "Sign in to Home Assistant at that address"));
    more.append(other,
      el("p", "cx-note", "Chromecast, Apple TV, HomeKit, Matter, a thermostat, a lock or a garage door come in through Home Assistant: sign in once and everything it knows is here."),
      el("p", "cx-note", "An older TV with no Wi-Fi: a small infrared remote (a Broadlink RM4 mini, about $25) added to Home Assistant makes it one of Luma's devices."));
    host.append(more);
    if (deps.more) await deps.more(host, page, again);
  }
  window.LumaConnect = { open };
})();
