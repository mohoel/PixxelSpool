// Putting in the spools before a print: the AMS units and their spools in 3D
// The stage only knows slots, looks and where the eye should be; what is to be done says loading.js. A spool can never cut
// through its neighbor: it turns and moves to the side only above their tops (LoadPose), further down it goes straight.
"use strict";
var Loading = {};
// Where a spool is at a height y over its place: r its radius, w half its width, step from slot to slot. All in cm
Loading.POSE = { r: 10, w: 3.25, step: 7.9, axle: 11.6, clear: 20.7, up: 25, away: 38 };
Loading.pose = (y, side = 0, t = 0, calm = false) => {
  const P = Loading.POSE, s = (a, b) => { const k = Math.max(0, Math.min(1, (y - a) / (b - a))); return k * k * (3 - 2 * k); }, free = s(P.clear, P.up);
  return { y: P.axle + y + (calm ? 0 : Math.sin(t * 0.9) * 0.1 * s(P.clear + 1, P.up)), x: side * 30 * s(P.up, P.away), yaw: free * (0.8 + (calm ? 0 : Math.sin(t * 0.45) * 0.025)), roll: 0.3 + y * 0.09 };
};
// A holder beside a printer: one neutral stand for all of them, whatever the real one looks like. The spool hangs on a peg, so it comes
// down beside it and goes on from the side; the same height y as above, away from the post by hang at most
Loading.HANG = { side: 8, on: 5, over: 17 };
Loading.hang = (y, side = 0, t = 0, calm = false) => {
  const P = Loading.POSE, H = Loading.HANG, s = (a, b) => { const k = Math.max(0, Math.min(1, (y - a) / (b - a))); return k * k * (3 - 2 * k); }, q = Loading.pose(y, side, t, calm);
  return { ...q, x: q.x + H.side * s(0, H.on + 1) * (1 - s(H.over, P.up)), y: q.y - y + (y >= P.up ? y : Math.max(0, y - H.on) / (P.up - H.on) * P.up) };
};
Loading.scene = (cv) => {
  const gl = cv.getContext("webgl2", { antialias: true, alpha: true, premultipliedAlpha: true }); if (!gl) return null;
  const P = Loading.POSE, MAX = 8, FOV = 0.5, EMPTY_R = 4.7, FULL_R = 8.75;
  let G, F, SPOOL, WIND, LED, SHADE, bodies = {}, raf = 0, last = 0, dead = false, lost = false, VP = null, units = [], byGid = {}, marks = {}, focus = null, whole = false, fit = null, lidTo = 1, day = 0, dayTo = 0, first = true;
  const spools = [], pad = { l: 0, r: 0, t: 0, b: 0 }, cam = { x: 0, y: 14, d: 190, p: 0.42, w: 0 }, vel = {}, glow = { x: 0, y: 6, c: [0, 0, 0], to: [0, 0, 0] };

  const VS = `#version 300 es
  layout(location=0) in vec3 p; layout(location=1) in vec3 n; layout(location=2) in float k; uniform mat4 vp, m; uniform float grow; out vec3 W, N, O; out float K;
  void main() { vec3 q = vec3(p.x, p.yz * grow); vec4 w = m * vec4(q, 1.); W = w.xyz; N = mat3(m) * n; O = q; K = k; gl_Position = vp * w; }`;
  const FS = `#version 300 es
  precision highp float; in vec3 W, N, O; in float K; uniform vec3 col, col2, eye, lp, lc; uniform mat4 m; uniform sampler2D ink; uniform vec3 inkb, lean; uniform float day, al, mir, dim, fill, heat; uniform vec4 un[${MAX}]; uniform int nu; out vec4 o;
  const vec3 L = normalize(vec3(-.42, .80, .52));
  vec3 env(vec3 r) {      // a softbox above, two strips at the sides
    vec3 c = mix(vec3(.035, .04, .055), vec3(.50, .53, .60), day) + mix(vec3(.12, .14, .19), vec3(.36), day) * smoothstep(-.4, 1., r.y);
    vec2 q = r.xz / max(r.y, .04); float s = smoothstep(1.5, 1., abs(q.x + .35)) * smoothstep(.95, .55, abs(q.y + .25)) * smoothstep(.04, .2, r.y);
    float st = smoothstep(.13, .02, abs(r.x + .86)) * smoothstep(-.25, .25, r.y) + .6 * smoothstep(.10, .02, abs(r.x - .9)) * smoothstep(-.2, .3, r.y);
    return c + s * mix(vec3(1.25, 1.3, 1.4), vec3(1.1), day) + st * mix(vec3(.85, .92, 1.1), vec3(.7), day);
  }
  void main() {
    vec3 n = normalize(N), v = normalize(eye - W), b; float rough = .5, spec = .04, R = length(O.yz), A = atan(O.z, O.y); if (dot(n, v) < 0.) n = -n;
    vec3 fil = mix(col, col2, smoothstep(-.35, .35, sin(A * 1.5 + O.x * .25))), pl = mix(mix(vec3(.62, .62, .63), vec3(.80, .795, .785), day), vec3(.055, .056, .06), heat); b = fil;
    if (K < 1.5) {                                                  // the winding: turns of filament beside each other
      float w = fwidth(O.x) * 5.7, f = smoothstep(3., .8, w * 3.14); n = normalize(n + vec3(1., 0., 0.) * sin(O.x * 17.95) * .42 * f); b *= .86 + .14 * cos(O.x * 17.95) * f; spec = .055; rough = .34;
    } else if (K < 2.5) {                                           // the side of a spool by Bambu Lab: a square grid of round holes, large in the middle and tiny at the edges, four pairs at the rim
      vec2 fw = fwidth(O.yz), c = (floor(O.yz * 2.) + .5) * .5, d = O.yz - c, q = abs(O.yz), sl; float e = max(length(fw) * .75, .004), rc = length(c), big = smoothstep(4.0, 6.0, rc) * smoothstep(9.5, 7.4, rc), hr = rc < 4.7 || rc > 8.9 || big < .03 ? 0. : .205 * (.24 + .7 * big);
      q = q.y > q.x ? q : q.yx; if (R > 8.95) { d = q - vec2(1.55, 9.3); hr = R > 9.05 ? .19 : 0.; rc = 9.4; }
      vec3 vo = transpose(mat3(m)) * v; sl = vo.yz / max(abs(vo.x), .12) * .24;      // how far the eye looks past the edge of a hole
      float far = smoothstep(.15, .34, e), hole = hr > 0. ? mix(1. - smoothstep(hr - e * .5, hr + e * .5, length(d)), min(1., 12.57 * hr * hr), far) : 0., deep = hr > 0. ? mix(1. - smoothstep(hr - e * .5, hr + e * .5, length(d - sl)), .8, far) : 0.;
      vec3 in_ = mix(fil * (.62 + .16 * cos(R * 35.9) * smoothstep(1.2, .3, fwidth(R) * 11.4)), pl * mix(.20, .40, day), smoothstep(fill - e, fill + e, rc)), wall = pl * mix(.40, .60, day);
      float hub = smoothstep(4.30, 4.42, R) * smoothstep(4.62, 4.50, R) * smoothstep(.16, .05, e); n = normalize(n + (mat3(m) * vec3(0., O.yz / R)) * hub * .8);      // the raised ring around the bore
      b = mix(pl * (R < 4.4 ? 1.05 : 1.), mix(wall, in_, deep), hole); rough = mix(.42, .7, hole); spec = mix(.05, .015, hole);
    } else if (K < 3.5) { b = mix(vec3(.27, .285, .32), vec3(.80, .815, .84), day); rough = .40; spec = .05; }      // the housing
    else if (K < 4.5) b = vec3(0.);
    else if (K > 5.5) { b = pl; rough = .45; }                                                                     // the core and the rim
    float ao = 1.; for (int i = 0; i < nu; i++) { vec2 d = abs(vec2(W.x - un[i].x, W.z)), e = max(d - vec2(un[i].y - 4.7, 8.9), 0.); if (length(e) < 3.2 && W.y < un[i].z) ao = mix(.22, 1., pow(clamp((W.y - .5) / (un[i].z - .5), 0., 1.), 1.3)); }
    float dl = max(dot(n, L), 0.), f = pow(1. - max(dot(n, v), 0.), 5.); vec3 r = reflect(-v, n), h = normalize(L + v);
    vec3 amb = mix(mix(vec3(.20, .21, .25), vec3(.66, .69, .78), n.y * .5 + .5), mix(vec3(.70, .70, .715), vec3(.95, .955, .97), n.y * .5 + .5), day);
    vec3 c = b * (amb + dl * mix(1.0, .62, day)) * ao + env(r) * (spec + (1. - spec) * f * (1. - rough) * .9) * mix(1.5, .8, rough) * ao;
    c += pow(max(dot(n, h), 0.), mix(140., 26., rough)) * (1. - rough) * .30 * ao;
    vec3 d = lp - W; c += lc * (b + .05) * (max(dot(n, normalize(d)), 0.) * .8 + .2) * 46. / (14. + dot(d, d));
    if (K > 3.5 && K < 4.5) c = col;                                // a light
    if (inkb.x > 0. && K > 2.5 && K < 3.5 && O.z > 9. && n.z > .3) c = mix(c, mix(vec3(.80, .82, .87), vec3(.09, .095, .11), day), inkb.z * texture(ink, vec2((O.x - (W.x - lean.x) * lean.y * (O.y - lean.z)) / inkb.x * .5 + .5, 1. - O.y / inkb.y)).r);      // the numbers on its front, set upright: the perspective would make them look italic
    c = mix(c, mix(vec3(.10, .11, .14), vec3(.86, .875, .90), day), dim * mix(.55, .42, day));
    c = c / (1. + max(max(c.r, c.g), c.b) * .16); c = pow(c, vec3(mix(.80, .92, day)));
    float a = al; if (K > 4.5 && K < 5.5) { float g = smoothstep(.7, 2.2, env(r).g); a = (mix(.10, .085, day) + .5 * f + g * mix(.16, .13, day)) * al; c = mix(vec3(.10, .11, .13), vec3(.72, .74, .78), day * .55) * .7 + env(r) * mix(.5, .34, day); }
    a *= mir > 0. ? smoothstep(-15., 0., W.y) * mix(.17, .20, day) : 1.; o = vec4(c * a, a);
  }`;
  const FV = `#version 300 es
  layout(location=0) in vec3 p; uniform mat4 vp; out vec2 q; void main() { q = p.xz * 420.; gl_Position = vp * vec4(q.x, 0., q.y, 1.); }`, FF = `#version 300 es
  precision highp float; in vec2 q; uniform vec4 un[${MAX}]; uniform int nu; uniform float day; uniform vec3 lc, lp; out vec4 o;
  void main() { float s = 0.; for (int i = 0; i < nu; i++) { vec2 d = max(abs(q - vec2(un[i].x, 0.)) - vec2(un[i].y - 3., 10.5), 0.); float l = length(d); s = max(s, .62 * exp(-l * .55) + .28 * exp(-l * .11)); }
    vec2 e = q - lp.xz; o = vec4(lc * .14 / (1. + dot(e, e) * .012), s * mix(.9, .40, day)); }`;

  // ------------------------------------------------------------ shapes
  function mesh(build) {
    const V = [], I = []; build((p, n, k) => { V.push(...p, ...n, k); return V.length / 7 - 1; }, (...i) => I.push(...i));
    const va = gl.createVertexArray(); gl.bindVertexArray(va); gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(V), gl.STATIC_DRAW);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint32Array(I), gl.STATIC_DRAW);
    [[3, 0], [3, 12], [1, 24]].forEach(([n, at], i) => { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, gl.FLOAT, false, 28, at); }); gl.bindVertexArray(null); return { va, n: I.length };
  }
  // a profile [[x, r], …] turned around the axle
  const lathe = (v, t, pts, k, seg = 112) => { for (let i = 0; i + 1 < pts.length; i++) { const [x0, r0] = pts[i], [x1, r1] = pts[i + 1], l = Math.hypot(x1 - x0, r1 - r0) || 1, nx = -(r1 - r0) / l, nr = (x1 - x0) / l; let was = null;
    for (let j = 0; j <= seg; j++) { const a = j / seg * Math.PI * 2, c = Math.cos(a), s = Math.sin(a), n = [nx, nr * c, nr * s], q = [v([x0, r0 * c, r0 * s], n, k), v([x1, r1 * c, r1 * s], n, k)]; if (was) t(was[0], was[1], q[1], was[0], q[1], q[0]); was = q; } } };
  // a box with round edges: middle c, half its size h, radius r
  const box = (v, t, c, h, r, k) => { const E = [0, 0.13, 0.3, 0.5, 0.7, 0.87, 1], co = (H) => [...E.map((e) => -H + r * (1 - Math.cos(e * Math.PI / 2))), ...E.map((e) => H - r * (1 - Math.cos((1 - e) * Math.PI / 2)))];
    for (let ax = 0; ax < 3; ax++) for (const sg of [-1, 1]) { const u = (ax + 1) % 3, w = (ax + 2) % 3, A = co(h[u]), B = co(h[w]), id = [];
      for (const a of A) for (const b of B) { const p = []; p[ax] = sg * h[ax]; p[u] = a; p[w] = b; const q = p.map((x, i) => Math.max(-(h[i] - r), Math.min(h[i] - r, x))), d = p.map((x, i) => x - q[i]), l = Math.hypot(...d) || 1, n = d.map((x) => x / l); id.push(v(q.map((x, i) => c[i] + x + n[i] * r), n, k)); }
      for (let i = 0; i + 1 < A.length; i++) for (let j = 0; j + 1 < B.length; j++) { const a = id[i * B.length + j], d = id[(i + 1) * B.length + j]; t(a, a + 1, d + 1, a, d + 1, d); } } };
  // a round-cornered outline carried along a profile [[outwards, up], …]: the housing in one piece
  const shell = (v, t, hx, hz, r, prof, k) => {
    const out = []; for (let q = 0; q < 4; q++) for (let i = 0; i <= 14; i++) { const a = (q + i / 14) * Math.PI / 2; out.push([(q === 0 || q === 3 ? 1 : -1) * (hx - r), (q < 2 ? 1 : -1) * (hz - r), Math.cos(a), Math.sin(a)]); }
    const nn = prof.map((_p, i) => { const a = prof[Math.max(0, i - 1)], b = prof[Math.min(prof.length - 1, i + 1)], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; return [(b[1] - a[1]) / l, -(b[0] - a[0]) / l]; });
    let was = null; for (let j = 0; j <= out.length; j++) { const [x, z, c, s] = out[j % out.length], q = prof.map(([d, y], i) => v([x + c * (r + d), y, z + s * (r + d)], [c * nn[i][0], nn[i][1], s * nn[i][0]], k)); if (was) for (let i = 0; i + 1 < q.length; i++) t(was[i], was[i + 1], q[i + 1], was[i], q[i + 1], q[i]); was = q; }
  };
  // rings [{hx, hz, r, y}] of round-cornered outlines on top of each other: the glass, from the edge of the housing to its ridge
  const loft = (v, t, rings, k) => { const M = 14, pt = rings.map((g) => { const o = [], r = Math.min(g.r, g.hz * 0.96, g.hx); for (let q = 0; q < 4; q++) for (let i = 0; i <= M; i++) { const a = (q + i / M) * Math.PI / 2; o.push([(q === 0 || q === 3 ? 1 : -1) * (g.hx - r) + Math.cos(a) * r, g.y, (q < 2 ? 1 : -1) * (g.hz - r) + Math.sin(a) * r]); } return o; }), N = pt[0].length;
    const id = pt.map((o, i) => o.map((p, j) => { const g = rings[i], a = j % (M + 1) / M * Math.PI / 2 + Math.floor(j / (M + 1)) * Math.PI / 2, up = pt[Math.min(i + 1, pt.length - 1)][j], dn = pt[Math.max(i - 1, 0)][j], d = up.map((x, m) => x - dn[m]), e = [-Math.sin(a), 0, Math.cos(a)];
      let n = [d[1] * e[2] - d[2] * e[1], d[2] * e[0] - d[0] * e[2], d[0] * e[1] - d[1] * e[0]]; if (g.hz < 0.05) n = [0, 1, 0]; const l = Math.hypot(...n) || 1; return v(p, n.map((x) => x / l), k); }));
    for (let i = 0; i + 1 < id.length; i++) for (let j = 0; j < N; j++) { const m = (j + 1) % N; t(id[i][j], id[i + 1][j], id[i + 1][m], id[i][j], id[i + 1][m], id[i][m]); } };
  const DEEP = 13.5;      // half the depth of housing and lid: one outline for both
  const half = (n) => n * P.step / 2 + 2.2, tall = (u) => u.ext ? 2.2 : u.open ? 9.2 : 11.2, pose = (s, ...a) => (byGid[s.gid].u.ext ? Loading.hang : Loading.pose)(s.y, s.side, ...a);
  // the stand of an external spool: a foot, a post with a round head, and the peg the bore of the spool lies on
  const stand = () => ({ body: mesh((v, t) => {
    box(v, t, [0, 0.55, 0], [5.6, 0.55, 9.8], 0.5, 3); box(v, t, [0, 1.1, 9.2], [5.6, 1.1, 1.1], 0.55, 3); box(v, t, [-4.85, 6.4, 0], [0.5, 6.2, 2.2], 0.45, 3);
    lathe((p, n, k) => v([p[0], p[1] + 12.1, p[2]], n, k), t, [[-5.45, 0], [-5.45, 3], [-5.2, 3.35], [-4.4, 3.35], [-4.15, 3.1], [-4.15, 2.15], [3.5, 2.15], [3.8, 1.95], [3.9, 1.6], [3.9, 0]], 3, 72);
  }) });
  function bodyOf(u) {      // one shape for each number of slots, with a lid or open (AMS lite)
    if (u.ext) return bodies.ext ||= stand();
    const key = u.slots.length + (u.open ? "o" : ""), n = u.slots.length, H = tall(u), hx = half(n);
    return bodies[key] ||= {
      body: mesh((v, t) => {
        shell(v, t, hx, 13.6, 4.6, [[-3.2, 0], [-2.2, 0.1], [-1.4, 0.45], [-0.95, 1.1], [-0.8, 2], [-0.1, H - 1.8], ...(u.open ? [[-0.1, H - 1], [-0.3, H - 0.4], [-0.7, H - 0.05], [-1.15, H], [-1.55, H - 0.15], [-1.8, H - 0.6]] : [[-0.1, H - 0.3], [-0.14, H - 0.12], [-0.28, H - 0.02], [-0.5, H], [-1.5, H], [-1.72, H - 0.08], [-1.8, H - 0.3]]), [-1.85, H - 1.2], [-2.2, 3], [-2.6, 2], [-3.4, 1.5], [-4.5, 1.4]], 3);
        box(v, t, [0, 1, 0], [hx - 3.4, 0.45, 10.2], 0.3, 3); box(v, t, [0, 0.4, 0], [hx - 2.7, 0.3, 10.9], 0.28, 3); for (let i = 1; i < n; i++) box(v, t, [(i - n / 2) * P.step, H * 0.375, 0], [0.2, H * 0.357, 10.4], 0.18, 3);
        for (let i = 0; i < n; i++) for (const z of [-5, 5]) lathe((p, q, k) => v([p[0] + (i - (n - 1) / 2) * P.step, p[1] + 1.8, p[2] + z], q, k), t, [[-2.7, 0], [-2.7, 0.8], [-2.55, 0.95], [2.55, 0.95], [2.7, 0.8], [2.7, 0]], 6, 28);      // the rollers a spool stands on
      }),
      // it stands on the housing with the same outline: a frame, then the glass that bends over the spools
      frame: u.open ? null : mesh((v, t) => { const y0 = 0.62;
        shell(v, t, hx, 13.6, 4.6, [[-0.9, 0.12], [-0.3, 0.12], [-0.14, 0.18], [-0.1, 0.3], [-0.1, y0], [-0.2, y0 + 0.1], [-0.75, y0 + 0.1], [-0.9, y0], [-0.9, 0.12]], 3); box(v, t, [0, 0.4, 13.62], [2.6, 0.2, 0.3], 0.18, 3); }),
      lid: u.open ? null : mesh((v, t) => { const X = hx - 0.1, T = 12.3, y0 = 0.62, rings = [];
        for (let i = 0; i <= 36; i++) { const a = i / 36 * Math.PI / 2, s = Math.sin(a) ** 0.86, c = Math.max(0, Math.cos(a)) ** 0.86; rings.push({ hx: X - 0.12 - 1.5 * (1 - Math.sqrt(1 - Math.min(1, s) ** 7)), hz: Math.max(0.01, (DEEP - 0.12) * c), r: 4.4, y: y0 + 0.05 + (T - y0) * s }); }
        loft(v, t, rings, 5); }) };
  }
  function init() {      // also after the browser took the 3D away (phones do that in the background)
    const prog = (v, f, names) => { const p = gl.createProgram(); for (const [t, s] of [[gl.VERTEX_SHADER, v], [gl.FRAGMENT_SHADER, f]]) { const h = gl.createShader(t); gl.shaderSource(h, s); gl.compileShader(h); gl.attachShader(p, h); } gl.linkProgram(p);
      if (!gl.getProgramParameter(p, gl.LINK_STATUS) && !gl.isContextLost()) throw new Error(gl.getProgramInfoLog(p) || "WebGL"); return Object.fromEntries([["p", p], ...names.split(" ").map((n) => [n, gl.getUniformLocation(p, n)])]); };
    G = prog(VS, FS, "vp m grow col col2 eye lp lc day al mir dim fill un nu heat ink inkb lean"); F = prog(FV, FF, "vp un nu day lc lp"); bodies = {}; for (const u of units) u.tex = u.sig = null;
    const W = P.w;
    SPOOL = mesh((v, t) => { for (const s of [-1, 1]) { const x = s * W, y = s * (W - 0.3), r = P.r; lathe(v, t, [[x - s * 0.12, r], [x, r - 0.14], [x, 2.9], [x - s * 0.12, 2.75]], 2); lathe(v, t, [[y, r], [x - s * 0.12, r]], 6); lathe(v, t, [[y, EMPTY_R], [y, r]], 2); }
      lathe(v, t, [[-W + 0.3, EMPTY_R], [W - 0.3, EMPTY_R]], 6); lathe(v, t, [[-W, 2.75], [W, 2.75]], 6); });
    WIND = mesh((v, t) => lathe(v, t, [[-W + 0.32, 1], [W - 0.32, 1]], 1));
    LED = mesh((v, t) => box(v, t, [0, 0, 0], [1.5, 0.17, 0.16], 0.15, 4));
    SHADE = mesh((v, t) => { const q = [[-1, 0, -1], [1, 0, -1], [1, 0, 1], [-1, 0, 1]].map((p) => v(p, [0, 1, 0], 0)); t(q[0], q[1], q[2], q[0], q[2], q[3]); });
  }
  init();
  cv.addEventListener("webglcontextlost", (e) => { e.preventDefault(); lost = true; cancelAnimationFrame(raf); raf = 0; });
  cv.addEventListener("webglcontextrestored", () => { lost = false; if (!dead) { init(); wake(); } });

  // ------------------------------------------------------------ numbers
  const mul = (a, b) => { const o = new Float32Array(16); for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) { let s = 0; for (let k = 0; k < 4; k++) s += a[k * 4 + j] * b[i * 4 + k]; o[i * 4 + j] = s; } return o; };
  const move = (x, y, z) => [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, y, z, 1], turnY = (a) => { const c = Math.cos(a), s = Math.sin(a); return [c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0, 0, 0, 0, 1]; }, turnX = (a) => { const c = Math.cos(a), s = Math.sin(a); return [1, 0, 0, 0, 0, c, s, 0, 0, -s, c, 0, 0, 0, 0, 1]; };
  const rgb = (h) => { const m = /^#?([0-9a-f]{6})/i.exec(h || ""); return m ? [0, 2, 4].map((i) => Math.pow(parseInt(m[1].slice(i, i + 2), 16) / 255, 1.7)) : [0.3, 0.3, 0.32]; };
  const near = (k, dt) => 1 - Math.exp(-k * dt);
  function glide(o, k, to, w, dt, V = o) {      // as fast as it can without ever going past its goal
    const v = V["v" + k] || 0, c = v + w * (o[k] - to), e = Math.exp(-w * dt); o[k] = to + (o[k] - to + c * dt) * e; V["v" + k] = (v - c * w * dt) * e;
  }
  // where the eye goes: the unit in question with its neighbors, or all that this print uses
  function goal() {
    const w = cv.clientWidth || 1, h = cv.clientHeight || 1, fw = Math.max(0.3, (w - pad.l - pad.r) / w), fh = Math.max(0.16, (h - pad.t - pad.b) / h), k = 1 / (2 * Math.tan(FOV / 2)), a = w / h, u = !whole && byGid[focus]?.u;
    if (!u) { const use = units.filter((x) => x.slots.some((s) => marks[s.gid])), l = !use.length || units.at(-1).x + units.at(-1).hx - units[0].x + units[0].hx < 100 ? units : use; if (!l.length) return cam;
      const x0 = Math.min(...l.map((x) => x.x - x.hx)), x1 = Math.max(...l.map((x) => x.x + x.hx)); return { x: (x0 + x1) / 2, y: 10.5, d: Math.max((x1 - x0 + 8) / (a * fw), 34 / fh) * k + 12, p: 0.34, w: 0 }; }
    if (fit) { const l = units.filter((x) => x.slots.some((s) => fit.includes(s.gid))), x0 = l[0].x - l[0].hx, x1 = l.at(-1).x + l.at(-1).hx; if (l.length > 1) return { x: (x0 + x1) / 2, y: 20.4, d: Math.max((x1 - x0 + 5) / (a * fw), 49.5 / fh) * k + 10, p: 0.32, w: 0 }; }
    const s = byGid[focus].x, d = Math.max((u.hx * 2 + 3) / (a * fw), 49.5 / fh) * k + 6, see = (d - 8) / k * a * fw, x0 = units[0].x - units[0].hx - 4, x1 = units.at(-1).x + units.at(-1).hx + 4;
    const all = x1 - x0 <= see, x = all ? (x0 + x1) / 2 + (s - (x0 + x1) / 2) * 0.16 : Math.max(Math.min(u.x + (s - u.x) * 0.45, x1 - see / 2), x0 + see / 2);
    return { x: see >= u.hx * 2 + 3 ? x : u.x, y: 20.4, d, p: 0.32, w: units.length > 1 || !all ? (u.x > (x0 + x1) / 2 ? -1 : 1) * 0.12 : 0.1 };
  }

  // ------------------------------------------------------------ drawing
  let onTags = null, hov = null, picks = false; const NUM = 4.15, print = { nos: 1 };      // the numbers under the lights: not from afar, and not while buttons lie there
  function inkOf(u) {
    const n = u.slots.length, sig = u.slots.map((s) => +!!marks[s.gid]).join(""); if (u.tex && u.sig === sig) return u.tex; u.sig = sig;
    const k = 44, H = tall(u), c = document.createElement("canvas"), x = c.getContext("2d"); c.width = Math.ceil(u.hx * 2 * k); c.height = Math.ceil(H * k); x.fillStyle = "#000"; x.fillRect(0, 0, c.width, c.height);
    x.textBaseline = "middle"; x.textAlign = "center"; x.font = `600 ${1.95 * k}px ${getComputedStyle(cv).fontFamily}`; if (n > 1) u.slots.forEach((s, i) => { x.fillStyle = marks[s.gid] ? "#fff" : "#adadad"; x.setTransform(0.91, 0, 0, 1, ((i - (n - 1) / 2) * P.step + u.hx) * k, (H - NUM) * k); x.fillText(String(i + 1), 0, 0); });      // narrower: the front leans away from the eye
    u.tex ||= gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, u.tex); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, c); gl.generateMipmap(gl.TEXTURE_2D); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR); for (const w of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, w, gl.CLAMP_TO_EDGE);
    return u.tex;
  }
  let asleep = false; const wake = () => { if (!raf && !dead && !lost && !asleep) { last = 0; raf = requestAnimationFrame(frame); } };
  function frame(now) {
    raf = 0; if (dead || lost || asleep || !cv.isConnected) return; const calm = calmOn(), dt = last ? Math.min(0.05, (now - last) / 1000) : 0.016, T = now / 1000; last = now;
    let busy = false; const to = goal();
    for (const k of ["x", "y", "d", "p", "w"]) if (calm || first === true) { cam[k] = to[k] * (first && !calm && k === "d" ? 1.22 : 1); vel["v" + k] = 0; } else glide(cam, k, to[k], 4.2, dt, vel);
    first = false; if (Math.abs(cam.x - to.x) + Math.abs(cam.y - to.y) + Math.abs(cam.d - to.d) > 0.02) busy = true;
    for (let i = spools.length; i--;) { const s = spools[i];
      const shut = byGid[s.gid].u.lid < 0.92 && !byGid[s.gid].u.open && (s.wait || s.y < 0.3 && s.to > 0);      // nothing goes through a lid that is still closing or opening
      if (calm) { s.y = s.to; s.ox = 0; s.a = s.gone ? 0 : 1; } else if (shut) busy = true; else { if (!s.wait || !spools.some((o) => o !== s && !o.wait && o.a > 0.06 && (o.gid === s.gid || o.y > 1 && !s.low))) { s.wait = false; glide(s, "ox", 0, 5, dt); if (Math.abs(s.ox) < 0.05 && !(s.to < 5 && s.y > P.clear && spools.some((o) => o !== s && o.gid === s.gid && !o.wait && o.a > 0.06)) || s.to >= P.up) glide(s, "y", s.to, s.to ? 6.5 : 6, dt); s.y = Math.max(0, s.y); s.a += ((s.gone && s.y > (s.low ? 1 : P.up) ? 0 : 1) - s.a) * near(s.gone ? 9 : 6, dt); } s.dim += (s.dimTo - s.dim) * near(6, dt); }
      if (calm) s.dim = s.dimTo; if (s.gone && s.a < 0.03) { spools.splice(i, 1); continue; }
      if (Math.abs(s.y - s.to) > 0.01 || Math.abs(s.ox) > 0.01 || s.to > 5 && !calm || Math.abs(s.dim - s.dimTo) > 0.01 || s.a < 0.98) busy = true;
      if (s.land && s.y < 0.25) { s.land(); s.land = null; } }
    for (const u of units) { const t = spools.some((s) => byGid[s.gid]?.u === u && s.y > 0.3) ? 1 : lidTo; u.lid ??= t; if (calm) u.lid = t; else glide(u, "lid", t, 5, dt); if (Math.abs(u.lid - t) > 0.002) busy = true; }
    glow.c = glow.c.map((c, i) => c + (glow.to[i] - c) * near(7, dt)); if (glow.c.some((c, i) => Math.abs(c - glow.to[i]) > 0.01)) busy = true;
    day = calm ? dayTo : day + (dayTo - day) * near(8, dt); if (Math.abs(day - dayTo) > 0.004) busy = true; else day = dayTo;
    const cm = (cv.clientHeight || 1) / (2 * Math.tan(FOV / 2)) / Math.max(20, to.d - 13), nos = picks || cm < 5 ? 0 : 1; print.nos = calm || !units.shown ? nos : print.nos + (nos - print.nos) * near(8, dt); if (Math.abs(print.nos - nos) > 0.004) busy = true; else print.nos = nos; units.shown = true;
    const waits = Object.values(marks).includes("now"); if (waits && !calm) busy = true;
    draw(T, calm); if (busy) raf = requestAnimationFrame(frame); else last = 0;
  }
  const lidAt = (u) => mul(move(u.x, tall(u), -DEEP), mul(turnX(-u.lid * 1.72), move(0, 0, DEEP)));      // it turns around its back edge
  function draw(T, calm) {
    const r = Math.min(2, devicePixelRatio || 1), w = Math.round(cv.clientWidth * r), h = Math.round(cv.clientHeight * r); if (!w || !h) return; if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
    const cp = Math.cos(cam.p), sp = Math.sin(cam.p), f = 1 / Math.tan(FOV / 2), n = 10, z = 1400, eye = [cam.x + cam.d * cp * Math.sin(cam.w), cam.y + cam.d * sp, cam.d * cp * Math.cos(cam.w)];
    const view = mul(move(0, 0, -cam.d), mul(turnX(cam.p), mul(turnY(-cam.w), move(-cam.x, -cam.y, 0)))), pr = [f * h / w, 0, 0, 0, 0, f, 0, 0, -(pad.l - pad.r) * r / w, -(pad.b - pad.t) * r / h, (z + n) / (n - z), -1, 0, 0, 2 * z * n / (n - z), 0]; VP = mul(pr, view);
    gl.viewport(0, 0, w, h); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); gl.enable(gl.DEPTH_TEST); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    const seen = units.slice().sort((a, b) => Math.abs(a.x - cam.x) - Math.abs(b.x - cam.x)).slice(0, MAX), un = new Float32Array(MAX * 4); seen.forEach((u, i) => un.set([u.x, u.hx, u.ext ? 0.55 : tall(u) - 0.2, 0], i * 4));
    const pulse = calm ? 1 : 0.86 + 0.14 * Math.sin(T * 3.2), lc = glow.c.map((c) => c * pulse), lp = [glow.x, glow.y, 3], sorted = spools.filter((s) => s.a > 0.02).sort((a, b) => b.a - a.a);
    const put = (g, m) => { gl.uniformMatrix4fv(G.m, false, m); gl.bindVertexArray(g.va); gl.drawElements(gl.TRIANGLES, g.n, gl.UNSIGNED_INT, 0); };
    const scene = (vp, mir) => {
      gl.useProgram(G.p); gl.uniformMatrix4fv(G.vp, false, vp); gl.uniform3fv(G.eye, mir ? [eye[0], -eye[1], eye[2]] : eye); gl.uniform3fv(G.lp, lp); gl.uniform3fv(G.lc, lc); gl.uniform4fv(G.un, un); gl.uniform1i(G.nu, seen.length);
      for (const [k, v] of [["day", day], ["mir", mir], ["al", 1], ["dim", 0], ["grow", 1], ["fill", FULL_R]]) gl.uniform1f(G[k], v);
      const solid = () => { for (const u of units) { gl.uniform3f(G.col, 0, 0, 0); gl.bindTexture(gl.TEXTURE_2D, inkOf(u)); gl.uniform3f(G.inkb, u.hx, tall(u), print.nos); gl.uniform3f(G.lean, cam.x, -(Math.sin(cam.p) + 0.095 * Math.cos(cam.p)) / Math.max(20, cam.d - 13), tall(u) - NUM); put(bodyOf(u).body, move(u.x, 0, 0)); gl.uniform3f(G.inkb, 0, 1, 0); if (bodyOf(u).frame) put(bodyOf(u).frame, lidAt(u));
        for (const s of u.slots) { const m = marks[s.gid]; gl.uniform3fv(G.col, m === "now" ? [0.10 * pulse, 0.52 * pulse, 1.25 * pulse] : m === "ok" ? [0.15, 0.95, 0.36] : hov === s.gid ? [0.24, 0.50, 1.0] : day > 0.5 ? [0.42, 0.44, 0.48] : [0.20, 0.21, 0.24]); put(LED, move(byGid[s.gid].x, u.ext ? 1.2 : tall(u) - 2.4, u.ext ? 10.32 : u.open ? 13.42 : 13.46)); } }
      for (const s of sorted) { const q = pose(s, T + s.at, calm), m = mul(move(byGid[s.gid].x + s.ox + q.x, q.y, 0), mul(turnY(q.yaw), turnX(q.roll))), fr = EMPTY_R + 0.05 + (FULL_R - EMPTY_R) * Math.sqrt(s.look.fill);
        gl.uniform1f(G.al, s.a); gl.uniform1f(G.dim, s.dim); gl.uniform3fv(G.col, s.look.c1); gl.uniform3fv(G.col2, s.look.c2); gl.uniform1f(G.fill, fr); gl.uniform1f(G.heat, s.look.dark ? 1 : 0); put(SPOOL, m); gl.uniform1f(G.grow, fr); put(WIND, m); gl.uniform1f(G.grow, 1); } gl.uniform1f(G.al, 1); gl.uniform1f(G.dim, 0); gl.uniform1f(G.heat, 0); };
      if (mir) { gl.colorMask(false, false, false, false); solid(); gl.colorMask(true, true, true, true); gl.depthFunc(gl.LEQUAL); }      // the reflection is thin: only what is in front may show in it
      solid(); gl.depthFunc(gl.LESS); gl.uniform1f(G.al, 1); gl.uniform1f(G.dim, 0); gl.uniform3f(G.col, 0.5, 0.5, 0.5); gl.depthMask(false);
      for (const u of units) { const l = bodyOf(u).lid; if (l) put(l, lidAt(u)); } gl.depthMask(true);
    };
    scene(mul(VP, [1, 0, 0, 0, 0, -1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]), 1); gl.clear(gl.DEPTH_BUFFER_BIT);
    gl.useProgram(F.p); gl.uniformMatrix4fv(F.vp, false, VP); gl.uniform4fv(F.un, un); gl.uniform1i(F.nu, seen.length); gl.uniform1f(F.day, day); gl.uniform3fv(F.lc, lc); gl.uniform3fv(F.lp, lp);
    gl.disable(gl.DEPTH_TEST); gl.bindVertexArray(SHADE.va); gl.drawElements(gl.TRIANGLES, SHADE.n, gl.UNSIGNED_INT, 0); gl.enable(gl.DEPTH_TEST); scene(VP, 0); gl.bindVertexArray(null); onTags?.();
  }
  // a place on the housing in points of the picture: x, y, the slope there and how large a centimeter is
  const at = (x, y, z) => { const w = cv.clientWidth, h = cv.clientHeight, p = (X) => { const q = [0, 1, 3].map((i) => VP[i] * X + VP[4 + i] * y + VP[8 + i] * z + VP[12 + i]); return [(q[0] / q[2] * 0.5 + 0.5) * w, (0.5 - q[1] / q[2] * 0.5) * h]; }, a = p(x - 3), b = p(x + 3), m = p(x); return { x: m[0], y: m[1], slope: Math.atan2(b[1] - a[1], b[0] - a[0]), cm: (b[0] - a[0]) / 6 }; };
  const BLUE = [0.05, 0.42, 1.15], GREEN = [0.08, 0.9, 0.3], NONE = [0, 0, 0];

  return {
    pad, wake, sleep(on) { asleep = on; if (on) { cancelAnimationFrame(raf); raf = 0; } else wake(); }, at: (gid, what) => { const s = byGid[gid]; if (!VP || !s) return null; if (what === "slot") return s.u.ext ? at(s.x, 5.4, 10) : at(s.x, tall(s.u) - NUM, 13.3);
      const q = at(s.u.x, 0.7, s.u.ext ? 18.5 : 16.5); return { ...q, wide: s.u.hx * 2 * q.cm }; },      // its name floats before the housing
    hover(g) { if (hov !== g) { hov = g; wake(); } },
    hit(px, py) {      // the slot at a point of the picture: its place in the housing, and the spool over it
      if (VP) for (const [gid, s] of Object.entries(byGid)) { const a = at(s.x, 0.5, 13.5), b = at(s.x, 23, 0); if (py > a.y || py < b.y) continue; const k = (a.y - py) / (a.y - b.y || 1); if (Math.abs(px - a.x - (b.x - a.x) * k) < P.step / 2 * (a.cm + (b.cm - a.cm) * k)) return +gid; }
      return null;
    },
    halo: () => { const s = spools.find((x) => x.to > 15 && !x.gone && x.a > 0.4); if (!s || !VP) return null; const q = pose(s); return at(byGid[s.gid].x + s.ox + q.x, q.y, 0); },
    set tags(f) { onTags = f; },
    units(list) {      // [{slots: [{gid}], open, ext}] from the left to the right; ext: a holder beside the printer
      const sig = JSON.stringify(list.map((u) => [u.slots.map((s) => s.gid), u.open, u.ext])); if (sig === units.sig) return; const was = byGid; for (const u of units) if (u.tex) gl.deleteTexture(u.tex); units = list.map((u) => ({ ...u, hx: half(u.slots.length) })); units.sig = sig; byGid = {};
      const gap = (u) => u === units.at(-1) ? 0 : u.ext ? 11 : 7, wide = units.reduce((n, u) => n + u.hx * 2 + gap(u), 0); let x = -wide / 2; for (const u of units) { u.x = x + u.hx; x += u.hx * 2 + gap(u); u.slots.forEach((s, i) => { byGid[s.gid] = { u, x: u.x + (i - (u.slots.length - 1) / 2) * P.step }; }); }
      const same = Object.keys(was).find((g) => byGid[g]); if (same) { const d = byGid[same].x - was[same].x; cam.x += d; glow.x += d; }      // a holder came or went: the others stay where they are in the picture
      for (let i = spools.length; i--;) if (!byGid[spools[i].gid]) spools.splice(i, 1); wake();
    },
    // slots: {gid: look}, look: {key, hex, hex2, fill 0..1}; air: {gid, look} the one to be put in; lift: the slot whose spool is to go; marks: {gid: "now" | "ok"}
    show({ slots, air, lift, mark, eye: e, all, dark, bright, fit: f, picks: p }) {
      fit = f || null; picks = !!p; marks = mark || {}; whole = !!all; focus = e ?? focus; lidTo = all ? 0 : 1; dayTo = dark ? 0 : 1; const want = { ...slots };
      const look = (l) => ({ ...l, c1: rgb(l.hex), c2: rgb(l.hex2 || l.hex), fill: Math.max(0.02, Math.min(1, l.fill ?? 1)) });
      const go = (s, gid) => { s.ox += byGid[s.gid].x - byGid[gid].x; s.gid = gid; };
      for (const s of spools) { if (s.gone) continue; if (s.y > P.clear && want[s.gid]?.key !== s.key) { const g = Object.keys(want).find((k) => want[k].key === s.key); if (g != null && byGid[g]) go(s, +g); }      // it was put into another slot than planned
        const here = want[s.gid], flies = air && !air.done && air.look.key === s.key && (air.gid === s.gid || s.y > P.clear);
        if (flies && air.gid !== s.gid) go(s, air.gid);
        if (here && here.key === s.key) { if (s.to > 15) s.land = this.landed; s.to = lift === s.gid ? 11 : 0; s.look = look(here); delete want[s.gid]; }
        else if (flies && !here) { s.to = P.up; s.look = look(air.look); air = { ...air, done: true }; }
        else {      // it goes up and away; with another one waiting over the slots only a little up, and fades
          s.gone = true; s.low = s.y < 5 && (!!air || spools.some((o) => o !== s && !o.gone && o.y > 5)); s.to = s.low ? 3 : P.away; s.side = byGid[s.gid].u.x < 0 ? -1 : 1; } }
      const add = (gid, l, y, to, low) => byGid[gid] && spools.push({ key: l.key, gid: +gid, look: look(l), y, to, ox: 0, side: 0, a: first || !y ? 1 : 0, dim: 0, dimTo: 0, at: Math.random() * 6, wait: !first, low });
      for (const [gid, l] of Object.entries(want)) { const low = !!air || lift != null && lift !== +gid; add(gid, l, first ? 0 : low ? 4 : P.up + 6, lift === +gid ? 11 : 0, low); }      // one that came before its turn: seen right over its slot, the one in the air stays
      if (air && !air.done) add(air.gid, air.look, P.up + 13, P.up);
      for (const s of spools) s.dimTo = all || s.to > 5 || s.gone || marks[s.gid] || bright?.includes(s.gid) ? 0 : 1;
      const b = byGid[focus]; if (b) { glow.x = b.x; glow.y = 5; } glow.to = all ? NONE : marks[focus] === "ok" ? GREEN : marks[focus] === "now" ? BLUE : NONE; wake();
    },
    landed: null, day: (v, quick) => { dayTo = v ? 1 : 0; if (quick) day = dayTo; wake(); },
    // for the tests: what stands where right now
    poses: (t = 0) => spools.map((s) => { const q = pose(s, t + s.at); return { gid: s.gid, a: s.a, x: byGid[s.gid].x + s.ox + q.x, y: q.y, yaw: q.yaw, h: s.y }; }),
    stop() { dead = true; cancelAnimationFrame(raf); gl.getExtension("WEBGL_lose_context")?.loseContext(); },
  };
};
