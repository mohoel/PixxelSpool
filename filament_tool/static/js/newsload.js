// The moving picture of "Loading spools made easy" (news.js): the AMS in 3D of the window itself (js/loadscene.js, loaded with it).
// One spool after the other goes into its slot, then the lid closes. newsLoad(box, still) shows it and gives { fit, dispose }.
// still(): the drawing instead, where the 3D view cannot be loaded or the browser has no WebGL
function newsLoad(box, still) {
  const cv = document.createElement("canvas"), all = [["blue", "#4c9dff", .64], ["orange", "#ff8a56", .82], ["white", "#f4f3ef", .95], ["pink", "#e72d72", .5]].map(([key, hex, fill]) => ({ key, hex, fill, dark: false }));
  let sc = null, over = false, timer = 0, at = 0, seen = true; cv.className = "nlcv"; box.append(cv);
  const inside = (n) => Object.fromEntries(all.slice(0, n).map((l, g) => [g, l])), ok = (n) => Object.fromEntries(all.slice(1, n).map((l, g) => [g + 1, "ok"]));
  // what is shown, and for how long: three times over its slot, then in it; all in, the lid closes; they go again
  const STEPS = [...[1, 2, 3].flatMap((g) => [[{ slots: inside(g), air: { gid: g, look: all[g] }, mark: { ...ok(g), [g]: "now" }, eye: g }, 2300], [{ slots: inside(g + 1), mark: ok(g + 1), eye: g }, 1500]]),
    [{ slots: inside(4), mark: ok(4), all: true }, 3600], [{ slots: inside(1), mark: {}, eye: 1 }, 1900]];
  const go = () => {
    clearTimeout(timer); if (over || !sc) return;
    if (calmOn()) return sc.show({ ...STEPS[6][0], dark: true });
    if (document.body.classList.contains("demoing")) { sc.show({ slots: inside(4), mark: ok(4), all: true, dark: true }); at = 7; timer = setTimeout(go, 1500); return; }      // an example lies over it: it rests
    if (seen) { sc.show({ ...STEPS[at][0], dark: true }); at = (at + 1) % STEPS.length; }
    timer = setTimeout(go, STEPS[(at + STEPS.length - 1) % STEPS.length][1]);
  };
  const eye = new IntersectionObserver((es) => { seen = es.at(-1).isIntersecting; sc?.sleep?.(!seen); }), room = new ResizeObserver(() => sc?.wake());
  eye.observe(cv); room.observe(cv);
  (async () => {
    const there = await loadPart("loading"); if (over) return;
    try { sc = there ? Loading.scene(cv) : null; } catch (e) { console.warn(e); }
    if (!sc) { box.innerHTML = still(); return; }
    sc.day(false, true); sc.units([{ slots: [0, 1, 2, 3].map((gid) => ({ gid })) }]); go();
  })();
  return { fit: () => sc?.wake(), dispose() { over = true; clearTimeout(timer); eye.disconnect(); room.disconnect(); sc?.stop(); } };
}
