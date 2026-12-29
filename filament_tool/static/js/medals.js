// The page with the medals: what each one is for, the small pictures, and one of them large to turn around (medalart.js draws)
"use strict";
(() => {
  const num = (v, n = 0) => v.toLocaleString(NUMLOC(), { maximumFractionDigits: n, minimumFractionDigits: 0 });
  const year = (m) => String(m.year || ""), at = (v) => /^\d\d:\d\d/.test(v || "") ? fmtTime(new Date(`2026-01-01T${v}:00`)) : "";
  const FAM = { red: "Red", orange: "Orange", yellow: "Yellow", green: "Green", blue: "Blue", purple: "Purple" };
  const colorOf = (v) => v.line || v.name_en || v.color_name ? [v.line, cname(v)].filter(Boolean).join(" ") : "";
  const GROUPS = [
    { t: () => L("Distance"), s: () => L("How far does your filament reach?"), ids: ["eiffel", "km", "zug", "everest", "kanal", "mar", "all", "iss"] },
    { t: () => L("Endurance"), s: () => L("What adds up over time."), ids: ["p100", "row", "week", "h12", "leer", "belt", "chest", "year"] },
    { t: () => L("Special moments"), s: () => L("A single print can be enough."), ids: ["kg", "heavy", "light", "four", "night", "boat", "double", "spag", "come", "rain", "fav", "dry"] },
    { t: () => L("Rare"), s: () => L("Only for a short time."), ids: ["xmas", "new", "day3", "hall", "ost"] },
  ];
  // name, what it is for, the short form that is engraved on the back. v: what the server found out for this one
  const TEXT = {
    eiffel: [() => L("Eiffel Tower"), () => L("Your filament reaches up to the top of the Eiffel Tower."), () => "330 m"],
    km: [() => L("First kilometer"), () => L("{0} meters of filament, printed layer by layer.", num(1000)), () => "1 km"],
    zug: [() => L("Zugspitze"), () => L("{0} meters of filament, as high as the highest mountain in Germany.", num(2962)), () => `${num(2962)} m`],
    everest: [() => L("Mount Everest"), () => L("{0} meters of filament, up to the roof of the world.", num(8849)), () => `${num(8849)} m`],
    kanal: [() => L("English Channel"), () => L("33 kilometers of filament, once from Dover to Calais."), () => "33 km"],
    mar: [() => L("Marathon"), () => L("{0} kilometers of filament. Without a single break for water.", num(42.195, 3)), () => `${num(42.195, 3)} km`],
    all: [() => L("Into space"), () => L("Space begins at a height of 100 kilometers."), () => "100 km"],
    iss: [() => L("Space station"), () => L("400 kilometers of filament: that is how high the ISS flies."), () => "400 km"],
    p100: [() => L("A hundred prints"), () => L("A hundred prints that worked out."), () => L("100 prints")],
    row: [() => L("Fifty in a row"), () => L("50 prints one after the other without a failed one."), () => L("50 in a row")],
    week: [() => L("Seven days"), () => L("Printed every day, for a whole week."), () => L("7 days")],
    h12: [() => L("Long haul"), () => L("A single print that runs for twelve hours or longer."), () => L("12 hours")],
    leer: [() => L("Down to the last meter"), () => L("Ten spools used up completely."), () => L("10 spools")],
    belt: [() => L("Assembly line"), () => L("Ten prints on a single day."), () => L("10 in one day")],
    chest: [() => L("Treasure chest"), () => L("A hundred spools in storage. Other people collect stamps."), () => L("100 spools")],
    year: [() => L("One year in"), (v) => v.day ? L("Your first print in PixxelSpool was on {0}. One year later there is cake.", dayText(v.day)) : L("One year after your first print there is cake."), () => L("365 days")],
    kg: [() => L("Signature color"), (v, m) => m.got && colorOf(v) ? L("A whole kilo of a single color. The medal wears yours: {0}.", colorOf(v)) : L("A whole kilo of a single color. The medal takes on your color."), (v, m) => m.got && colorOf(v) ? `1 kg ${cname(v)}` : "1 kg"],
    heavy: [() => L("Heavyweight"), () => L("A single print of more than 500 grams."), () => L("over 500 g")],
    light: [() => L("Featherweight"), () => L("A print that weighs less than a gram."), () => L("under 1 g")],
    four: [() => L("Four at one stroke"), () => L("Four colors in a single print."), () => L("4 colors")],
    night: [() => L("Night shift"), () => L("Ten prints that finished between midnight and five in the morning."), () => L("10 at night")],
    boat: [() => L("Maiden voyage"), () => L("The first Benchy has been launched."), () => "Benchy"],
    double: [() => L("Double shift"), () => L("Two printers finished a print on the same day."), () => L("2 printers")],
    spag: [() => L("First spaghetti"), () => L("The first print that really went wrong. Noodles instead of a model. It happens to everyone, so there is a medal for it, too."), () => L("Enjoy your meal")],
    come: [() => L("Comeback"), () => L("A print went wrong, the next try worked."), () => L("Second try")],
    rain: [() => L("Rainbow"), (v, m) => { const left = m.got ? [] : (v.missing || []).map((f) => L(FAM[f])), said = left.join(", "); return L("Printed with red, orange, yellow, green, blue and purple.") + (left.length && left.length < 6 ? " " + L("Still missing: {0}.", said) : ""); }, () => L("6 colors")],
    fav: [() => L("Favorite piece"), () => L("The same model printed five times."), () => L("5 times the same")],
    dry: [() => L("Dry as a desert"), () => L("Filament dried in the AMS for the first time."), () => L("First drying")],
    xmas: [(m) => L("Christmas print {0}", year(m)), (v, m) => L("Only for a print between Christmas Eve and December 26, {0}.", year(m)), () => L("Merry Christmas")],
    new: [(m) => L("First print {0}", year(m)), (v, m) => L("The first print of the new year, from January 1 to 7, {0}.", year(m)), (v, m) => L("New Year {0}", year(m))],
    ost: [(m) => L("Easter egg {0}", year(m)), (v, m) => L("Only for a print between Good Friday and Easter Monday {0}.", year(m)), (v, m) => L("Easter {0}", year(m))],
    hall: [(m) => L("Halloween {0}", year(m)), (v, m) => L("Only for a print on October 31, {0}.", year(m)), (v, m) => dayText(m.days?.[0])],
    day3: [(m) => L("3D Printing Day {0}", year(m)), () => L("Printed on December 3, the day of 3D printing."), (v, m) => dayText(m.days?.[0])],
    ghost: [() => L("Witching hour"), () => L("A print that finished between midnight and one o'clock."), (v) => at(v.time)],
    moon: [() => L("Full moon"), () => L("A print that finished on a night with a full moon."), () => L("Under a full moon")],
    schnaps: [() => L("Lucky number"), (v) => L("A print whose weight is made up of one single digit. Yours weighed {0} grams.", num(v.g || 222, 1)), (v) => `${num(v.g || 222, 1)} g`],
    pi: [() => "Pi", () => L("{0} kilometers of filament in total. That calls for a piece of pie.", num(3.14, 2)), () => `${num(3.14, 2)} km`],
    fri13: [() => L("Friday the 13th"), () => L("On a Friday the 13th, of all days, a print worked out."), () => L("Lucky you")],
    twin: [() => L("Twins"), (v) => L("Two printers that finished in the same minute, both at {0}.", at(v.time)), (v) => at(v.time)],
    opa: [() => L("Methuselah"), (v) => L("This nozzle was made to last {0} hours. After {1} it is still printing and grumbling about the filament of today.", num(v.life || 0), num(v.hours || 0)), (v) => L("{0} instead of {1} hours", num(v.hours || 0), num(v.life || 0))],
    drama: [() => L("Drama queen"), () => L("A print that only failed after 95 percent. Almost done. And then this."), (v) => pctText(v.pct || 97)],
    punkt: [() => L("Precision landing"), (v) => L("The print worked out, and only {0} g were left on the spool. More courage than filament.", num(v.g || 3)), (v) => L("{0} g left over", num(v.g || 3))],
    zeit: [() => L("Time travel"), () => L("Your print ran through the night when the clocks were changed. An hour more or less, and nobody did it."), () => L("2 or 3 o'clock")],
    dorn: [() => L("Sleeping Beauty"), () => L("This spool lay untouched in storage for more than half a year. Then you printed it awake. Just five more minutes."), (v) => L("{0} days asleep", num(v.days || 0))],
    biene: [() => L("Busy bee"), () => L("A print in nothing but yellow and black. Buzz, buzz, whirr."), () => L("Buzz, buzz, whirr")],
    hamster: [() => L("Hoarder"), (v) => L("{0} new spools on a single day. They were on sale.", num(v.n || 10)), (v) => L("{0} spools", num(v.n || 10))],
    h42: [() => L("Forty-two"), () => L("A print that takes exactly 42 minutes. You know the answer. The question was the model."), () => L("42 minutes")],
    silv: [() => L("Between the years"), () => L("Started in the old year, finished in the new one. One print, two years."), (v) => (v.years || []).join(" – ")],
    fehl: [() => L("False start"), () => L("A print that was over before it had done one percent. That was quick."), () => pctText(0)],
  };
  const pctText = (v) => `${num(v)}${LANG === "en" ? "" : "\u00a0"}%`;
  const kind = (m) => m.id.split("-")[0];
  const day = (m) => m.at ? dayText(m.at.slice(0, 10)) : "";
  const name = (m) => TEXT[kind(m)][0](m), about = (m) => TEXT[kind(m)][1](m.v || {}, m), goal = (m) => TEXT[kind(m)][2](m.v || {}, m);
  // how far: hours, grams or simply a number; distances with their goal as in the text ("2.6 of 42.2 km")
  const amount = (m, v) => m.id === "h12" ? fmtMin(v) : m.id === "heavy" || m.id === "kg" ? gkg(v) : num(v);
  const share = (m) => m.goal ? Math.max(0, Math.min(1, (m.n || 0) / m.goal)) : 0;
  const way = (m) => WUNIT() === "oz" ? L("{0} of {1}", fmtLen(m.n), fmtLen(m.goal)) : m.goal < 1000 ? L("{0} of {1}", num(m.n), `${num(m.goal)}\u00a0m`) : L("{0} of {1}", num(m.n / 1000, m.goal < 10000 ? 2 : 1), `${num(m.goal / 1000, m.goal < 10000 ? 2 : 1)}\u00a0km`);
  function under(m) {      // the small line below the name
    if (m.got) return day(m) || goal(m);
    if (m.days) return m.days[0] === m.days[1] ? dayText(m.days[0]) : L("{0} to {1}", dayText(m.days[0]), dayText(m.days[1]));
    return GROUPS[0].ids.includes(m.id) && m.n ? way(m) : m.goal && m.n ? L("{0} of {1}", amount(m, Math.min(m.n, m.goal)), amount(m, m.goal)) : goal(m);
  }
  const BEST = ["row", "week", "h12", "belt", "heavy", "four"], MORE = ["p100", "night", "fav", "leer", "chest"];
  const record = (m) => !m.n ? "" : BEST.includes(m.id) ? L("Your record: {0}", amount(m, m.n)) : m.got && MORE.includes(m.id) && m.n > m.goal ? L("So far: {0}", amount(m, m.n)) : "";

  // ---- the pictures: one after the other, those in sight first; one that was drawn before is kept
  const shade = (hex, k) => "#" + [1, 3, 5].map((i) => Math.round(Math.max(0, Math.min(255, parseInt(hex.slice(i, i + 2), 16) * k))).toString(16).padStart(2, "0")).join("");
  const make = (m) => {
    const v = m.v || {}, t = /^(\d+):(\d+)/.exec(v.time || "") || [0, 22, 8], hex = /^#[0-9a-f]{6}$/i.test(v.hex || "") && m.got ? v.hex : "";
    return Medals.make(kind(m), { name: name(m), goal: goal(m), day: m.got ? day(m) : "", year: year(m), height: { zug: `${num(2962)} m`, everest: `${num(8849)} m`, mar: num(42.2, 1) }[m.id], gram: L("grams"),
      pct: pctText(v.pct || 97), left: `${num(v.g || 3)} g`, clock: [+t[1] % 12, +t[2]], tint: hex ? [hex, shade(hex, .72)] : null }, m.got);
  };
  const SIZE = 480, kept = new Map(), todo = [];
  let small = null, busy = false, dead = false;
  function studio() {      // one stage for all the small ones
    if (small || dead) return small;
    const cv = Object.assign(document.createElement("canvas"), { width: SIZE, height: SIZE });
    try { const e = Medals.engine(cv); small = e && { cv, draw: e.draw, load: e.load }; } catch (e) { console.warn(e); }
    if (!small) dead = true;
    else cv.addEventListener("webglcontextlost", () => { small = null; });      // the next picture gets a new stage
    return small;
  }
  function paint(cv, m, ry = -.34, rx = .16) {
    const s = studio(), art = make(m);
    if (!s) { Medals.flat(cv, art); cv.classList.toggle("off", !m.got); return; }
    s.load(art, 512, false); s.draw(ry, rx); show(cv, s);
  }
  const show = (cv, s) => { if (cv.width !== SIZE) cv.width = cv.height = SIZE; const x = cv.getContext("2d"); x.clearRect(0, 0, SIZE, SIZE); x.drawImage(s.cv, 0, 0); };
  const key = (m) => [m.id, m.got, m.at, LANG, JSON.stringify(m.v)].join("|");
  const blank = () => { const cv = Object.assign(document.createElement("canvas"), { width: 1, height: 1 }); cv.setAttribute("aria-hidden", "true"); return cv; };
  const push = (j) => { todo.push(j); if (!busy) { busy = true; setTimeout(work, 0); } };
  function work() {
    const i = todo.findIndex((j) => !j.early), j = todo.splice(Math.max(0, i), 1)[0]; if (!j) { busy = false; return; }
    busy = true; const k = key(j.m), t = performance.now();
    if (j.cv._m !== k && (j.early || j.cv.isConnected)) {
      try { paint(j.cv, j.m); j.cv.classList.add("there"); j.cv._m = k; } catch (e) { console.warn(e); }
      if (j.early && performance.now() - t > 120) for (let n = todo.length; n--;) if (todo[n].early) todo.splice(n, 1);      // a slow device: only what is looked at
    }
    setTimeout(work, j.early ? 16 : 0);
  }
  // makes them before anybody looks, in the order of the page
  Medals.early = (items) => {
    for (const g of GROUPS) for (const m of items) if (g.ids.includes(kind(m)) && !kept.has(key(m))) { const cv = blank(); kept.set(key(m), cv); push({ cv, m, early: true }); }
    for (const m of items) if (m.secret && !kept.has(key(m))) { const cv = blank(); kept.set(key(m), cv); push({ cv, m, early: true }); }
  };
  // puts the picture of a medal into this place
  Medals.pic = (box, m) => {
    const k = key(m), had = kept.get(k); if (box.firstChild && box.firstChild === had) return;
    const cv = had && !had.isConnected ? had : blank();
    box.replaceChildren(cv); if (cv._m === k) return;
    if (had?._m === k) { cv.width = cv.height = had.width; cv.getContext("2d").drawImage(had, 0, 0); cv.className = had.className; cv._m = k; return; }      // the same one is on the card
    kept.set(k, cv); push({ cv, m });
  };
  Medals.name = name;

  // ---- the page
  let win = null;
  const cell = (m) => `<button type="button" class="medal${m.got ? " got" : ""}" data-medal="${esc(m.id)}" aria-label="${esc([name(m), m.got ? L("Earned") : L("Not earned yet"), under(m)].filter(Boolean).join(", "))}"><span class="mdpic"></span><b>${esc(name(m))}</b><span>${esc(under(m))}</span>${m.got || !m.goal ? "" : `<i class="mdbar"><i style="width:${Math.max(3, 100 * share(m)).toFixed(1)}%"></i></i>`}</button>`;
  Medals.open = async (id) => {
    if (win) { if (id) big(id); return; }
    let d; try { d = await api("api/milestones"); } catch (e) { return toast(tr(e.message)); }
    if (win) return;
    const by = Object.fromEntries(d.items.map((m) => [m.id, m])), secret = d.items.filter((m) => m.secret).reverse();
    const part = (t, s, list) => `<section><h3>${esc(t)}</h3><p>${esc(s)}</p><div class="mdgrid">${list.map(cell).join("")}</div></section>`;
    win = winFrame("medaldlg", `<div class="mdtop"><button type="button" data-ox>${esc(L("Done"))}</button></div><div class="mdpage"><h2>${esc(L("Medals"))}</h2><p class="mdlead">${esc(L("{0} of {1} earned", d.got, d.total))}${d.metres >= 1 ? ` · ${esc(L("{0} of filament printed", fmtLen(d.metres)))}` : ""}</p>
      ${GROUPS.map((g) => part(g.t(), g.s(), d.items.filter((m) => g.ids.includes(kind(m))))).join("")}
      ${part(L("Secret"), d.hidden ? Lp(d.hidden, "{0} more is hidden. You only see it once you have it.", "{0} more are hidden. You only see them once you have them.") : L("You have found all of them."), secret)}</div>`, { layer: "medalwrap", back: true, name: L("Medals") });
    // what is ready is there with the page, the rest follows, what is in sight first
    win.box.querySelectorAll("[data-medal]").forEach((b) => { const m = by[b.dataset.medal]; if (kept.get(key(m))?._m) Medals.pic(b.querySelector(".mdpic"), m); });
    const w = win, eye = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) { eye.unobserve(e.target); Medals.pic(e.target.querySelector(".mdpic"), by[e.target.dataset.medal]); } }), { root: w.box, rootMargin: "300px" });
    w.box.querySelectorAll("[data-medal]").forEach((b) => { eye.observe(b); b.onclick = () => big(by[b.dataset.medal]); hover(b, by[b.dataset.medal]); });
    Medals.early(d.items); w.by = by; w.then(() => { eye.disconnect(); win = null; });
    if (id && by[id]) big(by[id]);
  };
  function hover(b, m) {      // with the mouse it leans towards the pointer
    let on = false;
    const cv = () => b.querySelector("canvas.there"), turn = (a, e) => { if (small && cv()) { small.draw(a, e); show(cv(), small); } };
    b.addEventListener("pointerenter", (e) => { if (e.pointerType !== "mouse" || busy || calmOn() || !cv() || !studio()) return; on = true; small.load(make(m), 512, false); });
    b.addEventListener("pointermove", (e) => { if (!on || busy) return; const r = b.firstElementChild.getBoundingClientRect(); turn(((e.clientX - r.left) / r.width - .5) * 1.3, ((e.clientY - r.top) / r.height - .5) * .9); });
    b.addEventListener("pointerleave", () => { if (on) { on = false; if (!busy) turn(-.34, .16); } });
  }

  // ---- one of them, large: it turns with the finger and swings back to the side that is closer
  function big(m) {
    if (typeof m === "string") m = win?.by[m]; if (!m) return;
    const art = make(m), still = calmOn(), said = [m.got ? day(m) ? L("Earned on {0}", day(m)) : L("Earned") : under(m), record(m)].filter(Boolean).join(" · ");
    const w = winFrame("medalbig", `<canvas class="mdfx" aria-hidden="true"></canvas><div class="mdtop"><button type="button" data-ox>${esc(L("Done"))}</button></div>
      <div class="mdone"><canvas class="mdturn" aria-hidden="true"></canvas><h3>${esc(name(m))}</h3><p>${esc(about(m))}</p><p class="sub">${esc(said)}</p><button type="button" class="mdflip">${esc(L("Turn over"))}</button></div>`, { layer: "medalwrap", back: true, name: name(m) });
    if (m.got) w.box.style.background = `radial-gradient(70vmin 70vmin at 50% 40%, color-mix(in srgb, ${art.cols[0]} 34%, #000), #000)`;
    const cv = w.box.querySelector(".mdturn"), px = () => Math.max(64, Math.round(cv.clientWidth * Math.min(devicePixelRatio || 1, 2) * fine));
    let E = null, fine = 1, on = true, raf = 0, drag = null, ry = still ? 0 : -7, rx = .1, vy = still ? 0 : .21, to = null, last = 0, slow = 0, n = 0;
    const start = () => { try { E = Medals.engine(cv); if (E) { cv.width = cv.height = px(); E.load(art, 1024); } } catch (e) { E = null; console.warn(e); } };
    // the window is there at once, its medal takes a moment to be made
    const begin = () => {
      if (!on) return;
      start(); if (E) { wake(); if (m.got && !still) party(w.box.querySelector(".mdfx"), [...art.cols, "#ffd46b", "#ffffff"], () => on); return; }
      const flat = cv.cloneNode(); cv.replaceWith(flat); Medals.flat(flat, art); flat.classList.toggle("off", !m.got); w.box.querySelector(".mdflip").remove();
    };
    const loop = (now) => {
      raf = 0; if (!on || !E) return;
      // a device that cannot keep up gets fewer pixels
      if (last && ++n > 12) { slow += now - last; if (n === 42) { if (slow / 30 > 26 && fine > .6) { fine = Math.max(.6, fine * .78); cv.width = cv.height = px(); } n = 12; slow = 0; } } last = now;
      if (!drag) {
        if (to != null) { ry += (to - ry) * (still ? 1 : .12); vy = 0; if (Math.abs(to - ry) < .01) to = null; }
        else { const t = Math.round(ry / Math.PI) * Math.PI, free = Math.abs(vy) >= .09; vy += free ? 0 : (t - ry) * .006; vy *= free ? .982 : .93; ry += vy; }
        rx += (.1 - rx) * .06;
      }
      const s = now / 1000; E.draw(ry + (drag || still ? 0 : Math.sin(s * .8) * .24), rx + (still ? 0 : Math.cos(s * .6) * .03));
      if (!still || drag || to != null || Math.abs(vy) > .0005 || Math.abs(rx - .1) > .002) wake(); else last = 0;
    };
    const wake = () => { if (!raf && on) raf = requestAnimationFrame(loop); };
    cv.addEventListener("webglcontextlost", (e) => { e.preventDefault(); E = null; });
    cv.addEventListener("webglcontextrestored", () => { if (on) { start(); wake(); } });
    cv.onpointerdown = (e) => { cv.setPointerCapture(e.pointerId); drag = [e.clientX, e.clientY]; vy = 0; to = null; wake(); };
    cv.onpointermove = (e) => { if (!drag) return; const k = 2.6 / cv.clientWidth; vy = (e.clientX - drag[0]) * k; ry += vy; rx = Math.max(-.9, Math.min(.9, rx + (e.clientY - drag[1]) * k * .6)); drag = [e.clientX, e.clientY]; wake(); };
    cv.onpointerup = cv.onpointercancel = () => { drag = null; if (still) vy = 0; wake(); };
    w.box.querySelector(".mdflip").onclick = () => { to = (Math.round((to ?? ry) / Math.PI) + 1) * Math.PI; wake(); };
    const sized = new ResizeObserver(() => { if (E && Math.abs(cv.width - px()) > 2) { cv.width = cv.height = px(); wake(); } }); sized.observe(cv);
    w.then(() => { on = false; cancelAnimationFrame(raf); sized.disconnect(); });
    w.gone = () => E && cv.getContext("webgl")?.getExtension("WEBGL_lose_context")?.loseContext();
    requestAnimationFrame(() => setTimeout(begin, 0));
  }
  // snippets of filament fly off
  function party(cv, cols, going) {
    const x = cv.getContext("2d"), q = Math.min(devicePixelRatio || 1, 2), W = cv.width = innerWidth * q, H = cv.height = innerHeight * q, u = Math.min(W, H), R = Math.random, END = 130;
    const bits = [...Array(70)].map(() => { const a = R() * Math.PI * 2, v = (.5 + R()) * u * .021; return { x: W / 2, y: H * .4, a: Math.cos(a) * v, b: Math.sin(a) * v - u * .006, l: u * (.02 + R() * .035), k: R() * 6, s: .1 + R() * .25, c: cols[R() * cols.length | 0] }; });
    let n = 0;
    const step = () => {
      x.clearRect(0, 0, W, H); if (!going() || n++ > END) return;
      x.lineCap = "round"; x.lineWidth = u * .006; x.globalAlpha = Math.max(0, Math.min(1, (END - n) / 45));
      for (const o of bits) {
        o.a *= .955; o.b = o.b * .955 + u * .00035; o.x += o.a; o.y += o.b; o.k += o.s;
        const w = Math.cos(o.k) * o.l, h = Math.sin(o.k) * o.l * .5; x.strokeStyle = o.c; x.beginPath(); x.moveTo(o.x - w, o.y - h);
        x.bezierCurveTo(o.x - w * .3, o.y + o.l * .6, o.x + w * .3, o.y - o.l * .6, o.x + w, o.y + h); x.stroke();
      }
      requestAnimationFrame(step);
    };
    step();
  }
})();
