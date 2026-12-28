// The moving picture of "Medals" (news.js): three of them, the one in the middle is a real medal in 3D (js/medalart.js, loaded with the page of the medals) that swings from side to side.
// Until it is made, and where the browser has no WebGL, its picture is there: it stands just like the first moment of the swing. newsMedals(box) shows them and gives { fit, dispose }.
function newsMedals(box) {
  box.innerHTML = [["medal1", -140, 8, 136], ["medal2", 140, 8, 136], ["medal3", 0, 0, 188]].map(([n, x, y, d]) => `<span style="--x:${x};--y:${y};--d:${d}"><img src="static/news/${n}.webp" alt=""></span>`).join("");
  const mid = box.lastChild, cv = Object.assign(document.createElement("canvas"), { className: "off" }); mid.append(cv);
  // not by CSS: that would start again when the picture moves from its tile into the topic
  if (!calmOn()) [...box.children].forEach((x, i) => x.animate([{ opacity: 0, transform: "translateY(14px) scale(.94)" }, { opacity: 1, transform: "none" }], { duration: 600, easing: "cubic-bezier(.3, 1.4, .5, 1)", delay: [250, 400, 0][i], fill: "backwards" }));
  let E = null, over = false, seen = true, raf = 0, last = 0, t = 0, fine = 1, slow = 0, n = 0;
  const px = () => Math.max(64, Math.round(cv.clientWidth * Math.min(devicePixelRatio || 1, 2) * fine)), draw = () => E.draw(-.8 * Math.cos(t * 1.15), .1 + .035 * Math.sin(t * .7));
  const fit = () => { if (E && Math.abs(cv.width - px()) > 2) { cv.width = cv.height = px(); draw(); } };
  const loop = (now) => {
    raf = 0; if (over || !E || !seen) { last = 0; return; }
    raf = requestAnimationFrame(loop);
    if (calmOn() || document.body.classList.contains("demoing")) { last = 0; return; }      // an example lies over it: it rests
    const ms = last ? now - last : 16; last = now;
    if (++n > 20 && ms < 200) { slow += ms; if (n === 60) { if (slow / 40 > 26 && fine > .6) { fine *= .78; fit(); } n = 20; slow = 0; } }      // a device that cannot keep up gets fewer pixels
    t += Math.min(ms, 50) / 1000; draw();
  };
  const go = () => { if (!raf && E && seen && !over) raf = requestAnimationFrame(loop); };
  const make = () => {
    if (over || !mid.isConnected) return;
    try {
      E = Medals.engine(cv); if (!E) return; cv.width = cv.height = px();
      E.load(Medals.make("boat", { name: "", goal: "", day: "", clock: [10, 8] }, true), px() > 420 ? 1024 : 512, false); draw(); cv.className = ""; go();
    } catch (e) { E = null; cv.className = "off"; console.warn(e); }
  };
  cv.addEventListener("webglcontextlost", (e) => { e.preventDefault(); E = null; cv.className = "off"; }); cv.addEventListener("webglcontextrestored", make);
  const eye = new IntersectionObserver((es) => { seen = es.at(-1).isIntersecting; go(); }), room = new ResizeObserver(fit); eye.observe(cv); room.observe(cv);
  const wait = setTimeout(async () => { if (await loadPart("medals")) make(); }, 900);      // making it takes a moment: not while the window comes in
  return { fit, dispose() { over = true; clearTimeout(wait); cancelAnimationFrame(raf); eye.disconnect(); room.disconnect(); E = null; cv.getContext("webgl")?.getExtension("WEBGL_lose_context")?.loseContext(); } };
}
