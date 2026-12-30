// Walk through the house. The light is already in the pictures on the model, so phones can show it easily.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { Reflector } from 'three/addons/objects/Reflector.js';
window.started = true;
const $ = q => document.querySelector(q), view = $('#view'), phone = matchMedia('(pointer:coarse)').matches, SIZE = phone ? 'm' : 'l', calm = matchMedia('(prefers-reduced-motion:reduce)').matches, EYE = 1.6;
const fail = s => { clearTimeout(late); $('.load p').textContent = s; };
let r; try { r = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' }); } catch { fail('This browser cannot show the 3D view. Try Chrome, Edge or Safari.'); throw new Error('no webgl'); }
r.outputColorSpace = THREE.LinearSRGBColorSpace; // the pictures already hold final screen colours
r.setPixelRatio(Math.min(devicePixelRatio, phone ? 1.5 : 2)); view.append(r.domElement);
const scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(65, 1, .04, 500); cam.rotation.order = 'YXZ';
const TL = new THREE.TextureLoader(), cache = {}, tex = n => cache[n] ||= TL.loadAsync(`walk/${SIZE}/${n}.webp`).then(t => { t.colorSpace = THREE.NoColorSpace; t.flipY = false; t.anisotropy = 8; return t; }, e => { delete cache[n]; throw e; });
const blank = new THREE.DataTexture(new Uint8Array([190, 188, 182, 255]), 1, 1); blank.needsUpdate = true;
const dull = new THREE.DataTexture(new Uint8Array([0, 255, 0, 255]), 1, 1); dull.needsUpdate = true;
const mixer = { value: 1 }, mats = {}, uni = () => ({ A: { value: blank }, B: { value: blank }, k: mixer });
// what is around you, shared by every surface: a picture of the room for reflections, where it was taken, and the room's box
const none = new THREE.CubeTexture(); const env = { E: { value: none }, on: { value: 0 }, probe: { value: new THREE.Vector3() }, lo: { value: new THREE.Vector3() }, hi: { value: new THREE.Vector3() }, soft: { value: phone ? 5 : 6 } };
const scan = {}; for (const n of ['wood', 'plaster', 'cloth', 'stone']) { scan[n] = { value: dull }; TL.loadAsync(`walk/scan/${n}.webp`).then(t => { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.NoColorSpace; t.anisotropy = r.capabilities.getMaxAnisotropy(); scan[n].value = t; }); } scan.real = { value: 1 };
const lit = (flr = 0, lawn = 0) => new THREE.ShaderMaterial({ side: THREE.DoubleSide, uniforms: { ...uni(), ...env, ...scan, G: { value: dull }, flr: { value: flr }, lawn: { value: lawn } }, vertexShader: 'varying vec2 u;varying vec3 w;void main(){u=uv;vec4 q=modelMatrix*vec4(position,1.);w=q.xyz;gl_Position=projectionMatrix*viewMatrix*q;}', fragmentShader: `
varying vec2 u; varying vec3 w; uniform sampler2D A, B, G; uniform float k, on, soft, real, flr, lawn; uniform sampler2D wood, plaster, cloth, stone; uniform samplerCube E; uniform vec3 probe, lo, hi;
float h(vec3 p) { p = fract(p * .3183099 + .1); p *= 17.; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
float grain(vec3 p) { vec3 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(mix(h(i), h(i + vec3(1, 0, 0)), f.x), mix(h(i + vec3(0, 1, 0)), h(i + vec3(1, 1, 0)), f.x), f.y), mix(mix(h(i + vec3(0, 0, 1)), h(i + vec3(1, 0, 1)), f.x), mix(h(i + vec3(0, 1, 1)), h(i + vec3(1, 1, 1)), f.x), f.y), f.z); }
float streaks(vec3 p, float wide) { // p.x runs along the grain: long thin pores and broader bands, each fading before it could shimmer
  float f = 1. - smoothstep(.25, .9, wide * 420.), n = 1. - smoothstep(.25, .9, wide * 110.), r = 0.;
  if (f > 0.) r += .17 * f * (grain(p * vec3(16., 420., 420.)) - .55); if (n > 0.) r += .16 * n * (grain(p * vec3(5., 110., 110.) + 7.) - .5); return r;
}
void main() {
  if (lawn > .5 && w.y < -.045) discard; // the lawn itself is in the garden picture
  vec3 c = mix(texture2D(A, u).rgb, texture2D(B, u).rgb, k), g = texture2D(G, u).rgb; float t = (g.b - .1) * 5., wide = max(length(dFdx(w)), length(dFdy(w))); vec3 face = cross(dFdx(w), dFdy(w));
  float fy = w.y - flr; vec3 F_ = normalize(face), an = abs(F_), tilt = vec3(0.); float worn = 0.;
  if (real > .5 && t > .5 && t < 4.25) { // real scans: colour detail and surface slope, laid at true size
    vec3 sc;
    if (t > 1.5 && t < 2.7) {
      vec3 p = t < 1.8 ? w.xyz : t < 2.2 ? w.zxy : w.yxz, m = t < 1.8 ? an.xyz : t < 2.2 ? an.zxy : an.yxz; float across = m.y > m.z ? p.z : p.y;
      bool board = fy < .03 && fy > -.03 && an.y > .7; vec2 q = vec2(across / 1.5, p.x / (board ? 3.2 : 2.1)), dx = dFdx(q), dy = dFdy(q);
      if (board) { float row = floor((t < 1.8 ? w.z : w.x) / .16); q += vec2(row * .377, h(vec3(row, 3., 7.))); } // every board gets its own piece of the scan
      sc = textureGrad(wood, q, dx, dy).rgb; sc = mix(vec3(.5), sc, board ? .5 : .62);
      if (board) { float e = abs(fract((t < 1.8 ? w.z : w.x) / .16 + .5) - .5) * .16, ww = max(wide, .0004); sc.r *= 1. - .5 * (1. - smoothstep(.0007, .0007 + ww * 1.3, e)) * min(1., .0016 / ww); }
    } else {
      float z = t < 1.5 ? 1. / .11 : t < 3.5 ? 1. / 1.5 : 1. / 1.1; vec3 b = pow(an, vec3(6.)); b /= b.x + b.y + b.z; vec2 qx = w.zy * z, qy = w.xz * z, qz = w.xy * z;
      sc = t < 1.5 ? texture2D(cloth, qx).rgb * b.x + texture2D(cloth, qy).rgb * b.y + texture2D(cloth, qz).rgb * b.z : t < 3.4 ? texture2D(stone, qx).rgb * b.x + texture2D(stone, qy).rgb * b.y + texture2D(stone, qz).rgb * b.z : texture2D(plaster, qx).rgb * b.x + texture2D(plaster, qy).rgb * b.y + texture2D(plaster, qz).rgb * b.z;
    }
    vec2 n = sc.gb * 2. - 1.; c *= sc.r * 2. * (1. + dot(n, vec2(.45, .6))); tilt = (an.y > .7 ? vec3(n.x, 0., n.y) : an.x > an.z ? vec3(0., n.y, n.x) : vec3(n.x, n.y, 0.)) * .35; t = 0.;
  }
  if (real > .5) { // life: worn paths and thin scuffs on floors, a little dust on flat tops
    float near = 1. - smoothstep(.0008, .005, wide);
    if (fy < .03 && fy > -.03 && an.y > .7) { float a = grain(w * 1.1 + 4.), b = grain(w * 3.7); vec2 r1 = vec2(w.x * .8 + w.z * .6, w.z * .8 - w.x * .6), r2 = vec2(w.x * .35 - w.z * .94, w.z * .35 + w.x * .94); worn = smoothstep(.42, .75, a * .65 + b * .35); float sc = smoothstep(.80, .90, grain(vec3(r1 * vec2(3.2, 210.), 1.))) * smoothstep(.55, .7, grain(vec3(r1 * 2.3, 9.))) + smoothstep(.82, .92, grain(vec3(r2 * vec2(4.1, 260.), 5.))) * smoothstep(.58, .7, grain(vec3(r2 * 2.9, 2.))); c *= 1. - .035 * worn; c = mix(c, c * .86 + .03, clamp(sc, 0., 1.) * near * .55); }
    else if (F_.y * F_.y > .8 && fy > .3 && fy < 1.6) { float l = dot(c, vec3(.3, .6, .1)), d = smoothstep(.45, .8, grain(w * 5.)) * .5 + smoothstep(.80, .95, grain(w * 330.)) * near; c += d * .028 * (1. - smoothstep(.1, .6, l)); }
  }
  // grain too fine for the pictures: cloth, wood, stone, plaster. It fades out before it could shimmer
  if (t > 4.25) { // herringbone, the same sums as the baked floor
    vec2 q = vec2(w.x + w.z, w.x - w.z) * 7.0710678, i = floor(q); float d = mod(i.x - i.y, 10.), n = step(4.5, d), a = mix(q.x - i.x + d, q.y - i.y + 9. - d, n), b = n > .5 ? q.x - i.x : q.y - i.y;
    c *= 1. + streaks(vec3(a, b, dot(i, vec2(.37, .73)) * .1) * .1 + (n > .5 ? i.x : i.y) * .37, wide);
    float e = min(min(b, 1. - b), min(a, 5. - a)) * .1; c *= 1. - .5 * (1. - smoothstep(.0008, .0008 + max(.0012, wide * 1.2), e)) * min(1., .0016 / max(wide, .0001));
  } else if (t > 1.5 && t < 2.5) c *= 1. + streaks(t < 1.8 ? w.xyz : t < 2.2 ? w.zxy : w.yxz, wide);
  else if (t > .5) { float s = t < 1.5 ? 420. : t < 2.5 ? 150. : t < 3.5 ? 240. : 110., a = t < 1.5 ? .14 : t < 2.5 ? .035 : t < 3.5 ? .05 : .03; vec3 p = w * s; float far = 1. - smoothstep(.25, .9, wide * s); if (far > 0.) c *= 1. + a * far * (grain(p) - .5) * 2.; }
  float s = max(0., g.r * .6 - .012) * (1. - .4 * worn);
  if (on > 0. && s > 0.) {
    vec3 V = normalize(w - cameraPosition), N = F_; if (dot(N, V) > 0.) N = -N; N = normalize(N + tilt);
    float d = 1. - g.g, F = s + (1. - s) * pow(clamp(1. + dot(N, V), 0., 1.), 5.) * d * d; vec3 R = reflect(V, N) + 1e-5, m = max((hi - w) / R, (lo - w) / R), q = min(w - lo, hi - w);
    float in_ = smoothstep(-.3, 0., min(q.x, min(q.y, q.z))); // the picture only fits the room you are in
    vec3 e = textureLod(E, mix(R, w + R * min(m.x, min(m.y, m.z)) - probe, in_), g.g * soft).rgb; c += (e - c * .5) * F * on * mix(.35, 1., in_);
  }
  gl_FragColor = vec4(c, 1.);
}` });
mats.sky = new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, uniforms: uni(), vertexShader: 'varying vec3 d;void main(){d=position;gl_Position=projectionMatrix*mat4(mat3(modelViewMatrix))*vec4(position,1.);}', fragmentShader: 'varying vec3 d;uniform sampler2D A,B;uniform float k;void main(){vec3 n=normalize(d);vec2 u=vec2(fract(atan(n.x,-n.z)/6.2831853+.5),.5-asin(n.y)/3.14159265);gl_FragColor=vec4(mix(textureLod(A,u,0.).rgb,textureLod(B,u,0.).rgb,k),1.);}' });
// scanned plants: their own photograph times the light measured on each leaf
const vegs = {}; for (const [n, m] of [['leaves', [.265, .343, .126]], ['bark', [.3, .32, .117]]]) vegs[n] = new THREE.ShaderMaterial({ side: THREE.DoubleSide, uniforms: { T: { value: blank }, m: { value: new THREE.Vector3(...m) } }, vertexShader: 'attribute vec4 tint;varying vec2 u;varying vec3 c;void main(){u=uv;c=tint.rgb;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}', fragmentShader: 'varying vec2 u;varying vec3 c;uniform sampler2D T;uniform vec3 m;void main(){vec4 t=texture2D(T,u);if(t.a<.45)discard;gl_FragColor=vec4(c*mix(vec3(1.),t.rgb/m,.85),1.);}' });
let greens; async function plant(k) {
  if (!W.veg?.[k]) return; const b = await fetch(`walk/veg-${k}.bin`).then(q => q.arrayBuffer()), g = new THREE.Group();
  for (const v of W.veg[k]) { let o = v.at; const q = new THREE.BufferGeometry(), put = (n, A, s, norm) => { q.setAttribute(n, new THREE.BufferAttribute(new A(b, o, v.n * s), s, norm)); o += v.n * s * A.BYTES_PER_ELEMENT; }; put('position', Float32Array, 3); put('uv', Float32Array, 2); put('tint', Uint8Array, 4, true); q.setIndex(new THREE.BufferAttribute(new Uint32Array(b, o, v.i), 1)); g.add(new THREE.Mesh(q, vegs[v.tex])); }
  if (greens) scene.remove(greens); scene.add(greens = g);
}
const sky = new THREE.Mesh(new THREE.SphereGeometry(300, 48, 24), mats.sky); sky.renderOrder = -1; sky.frustumCulled = false; scene.add(sky);
let W, house, marker, LV = {}, ST = [], lv, x, y, z = 0, yaw = 0, pitch = 0, path = [], hour, bob = 0;

// ---- where people can stand. lv is a level's id, or 'stair:0' while on a staircase
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
function along(s, px, py) { // nearest point on a staircase's centre line: distance walked, distance away, height
  let best = null; s.seg.forEach(({ a, b, n, run }, i) => {
    const t = ((px - a[0]) * (b[0] - a[0]) + (py - a[1]) * (b[1] - a[1])) / n, c = clamp(t, 0, n), e = Math.hypot(a[0] + (b[0] - a[0]) * c / n - px, a[1] + (b[1] - a[1]) * c / n - py);
    if (!best || e < best.e - 1e-9) best = { s: run + (i === 0 ? Math.min(t, n) : i === s.seg.length - 1 ? Math.max(t, 0) : c), e, z: a[2] + (b[2] - a[2]) * c / n };
  }); return best;
}
function mouth(s, end, px, py) { // the strip where a staircase meets its floor: metres past the edge (+ is on the stairs)
  const g = end ? s.seg.at(-1) : s.seg[0], [p, q] = end ? [g.b, g.a] : [g.a, g.b], ux = (q[0] - p[0]) / g.n, uy = (q[1] - p[1]) / g.n, d = (px - p[0]) * ux + (py - p[1]) * uy, side = Math.abs((px - p[0]) * uy - (py - p[1]) * ux);
  return side < s.width / 2 - .02 && d > -.45 && d < .5 ? d : null;
}
const level = (px, py, l) => l.startsWith('stair') ? clamp(along(ST[+l.slice(6)], px, py).z, ...ST[+l.slice(6)].span) : LV[l].z;
const cell = (px, py, l) => LV[l].grid.rows[Math.floor((py - LV[l].grid.y0) * 10)]?.[Math.floor((px - LV[l].grid.x0) * 10)] === '1';
const ends = l => ST.flatMap((s, i) => [s.from === l && [s, 0, i], s.to === l && [s, 1, i]].filter(Boolean));
const open = (px, py, l) => cell(px, py, l) || LV[l].mouths.some(([s, e]) => mouth(s, e, px, py) !== null);
function free(px, py, l = lv) {
  if (l.startsWith('stair')) { const s = ST[+l.slice(6)], q = along(s, px, py); return q.s < 0 || q.s > s.long ? Math.abs(q.s < 0 ? q.s : q.s - s.long) < .5 && q.e < s.width / 2 : q.e < s.width / 2 - .17; }
  for (let a = 0; a < 8; a++) if (!open(px + Math.cos(a * .7854) * .18, py + Math.sin(a * .7854) * .18, l)) return false; return true;
}
function cross() { // step on or off a staircase
  if (lv.startsWith('stair')) { const s = ST[+lv.slice(6)], q = along(s, x, y); if (q.s < .02) lv = s.from; else if (q.s > s.long - .02) lv = s.to; }
  else for (const [s, e, i] of LV[lv].mouths) { const d = mouth(s, e, x, y); if (d !== null && d > .1) { lv = 'stair:' + i; break; } }
}
// ---- find the way around walls and furniture
function route(ax, ay, tx, ty, l) {
  const g = LV[l].grid, w = Math.floor(g.w / 2), h = Math.floor(g.h / 2), memo = LV[l].memo ||= new Int8Array(w * h), P = (i, j) => [g.x0 + (i + .5) / 5, g.y0 + (j + .5) / 5], ok = (i, j) => { if (i < 0 || j < 0 || i >= w || j >= h) return false; const n = j * w + i; return (memo[n] ||= free(...P(i, j), l) ? 1 : 2) === 1; };
  const near = (px, py) => { const a = Math.floor((px - g.x0) * 5), b = Math.floor((py - g.y0) * 5); let best = null; for (let R = 0; R < 9; R++) { for (let i = a - R; i <= a + R; i++) for (let j = b - R; j <= b + R; j++) if (Math.max(Math.abs(i - a), Math.abs(j - b)) === R && ok(i, j)) { const d = (i - a) ** 2 + (j - b) ** 2; if (!best || d < best[2]) best = [i, j, d]; } if (best) return best; } return null; };
  const s = near(ax, ay), e = near(tx, ty); if (!s || !e) return null;
  const prev = new Int32Array(w * h).fill(-1), q = [s[1] * w + s[0]], goal = e[1] * w + e[0]; prev[q[0]] = q[0];
  for (let k = 0; k < q.length && prev[goal] < 0; k++) { const i = q[k] % w, j = (q[k] - i) / w; for (const [a, b] of [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]]) { const n = (j + b) * w + i + a; if (ok(i + a, j + b) && prev[n] < 0 && (!a || !b || (ok(i + a, j) && ok(i, j + b)))) { prev[n] = q[k]; q.push(n); } } }
  if (prev[goal] < 0) return null; const L = [P(goal % w, Math.floor(goal / w))]; for (let n = goal; n !== prev[n];) { n = prev[n]; L.unshift(P(n % w, Math.floor(n / w))); }
  const clear = (p, t) => { const n = Math.ceil(Math.hypot(t[0] - p[0], t[1] - p[1]) / .07); for (let i = 0; i <= n; i++) if (!free(p[0] + (t[0] - p[0]) * i / n, p[1] + (t[1] - p[1]) * i / n, l)) return false; return true; };
  if (free(tx, ty, l) && clear(L.at(-1), [tx, ty])) L.push([tx, ty]);
  const out = []; let at = [ax, ay], i = 0; while (i < L.length) { let j = L.length - 1; while (j > i && !clear(at, L[j])) j--; at = L[j]; out.push([...at, l]); i = j + 1; } return out;
}
const spot = (s, e) => { const g = e ? s.seg.at(-1) : s.seg[0], [p, q] = e ? [g.b, g.a] : [g.a, g.b]; return [p[0] - (q[0] - p[0]) / g.n * .3, p[1] - (q[1] - p[1]) / g.n * .3]; };
function climb(i, a, b) { const s = ST[i], l = 'stair:' + i, P = [...s.seg.map(g => [g.run, g.a]), [s.long, s.seg.at(-1).b]], out = (a < b ? P : [...P].reverse()).filter(([d]) => a < b ? d > a + .03 && d < b - .03 : d < a - .03 && d > b + .03).map(([, p]) => [p[0], p[1], l]); const g = s.seg.findLast(q => q.run <= b + 1e-6) || s.seg[0], t = (b - g.run) / g.n; out.push([g.a[0] + (g.b[0] - g.a[0]) * t, g.a[1] + (g.b[1] - g.a[1]) * t, l]); return out; }
function go(tx, ty, tl) {
  const Q = []; // shortest chain of floors and staircases, then a path along each
  const start = lv.startsWith('stair') ? (s => [[s.from, climb(+lv.slice(6), along(s, x, y).s, 0), spot(s, 0)], [s.to, climb(+lv.slice(6), along(s, x, y).s, s.long), spot(s, 1)]])(ST[+lv.slice(6)]) : [[lv, [], [x, y]]];
  const seen = {}; for (const [l, p, at] of start) { Q.push([l, p.length ? [...p, [...at, l]] : p, at]); }
  let best = null; while (Q.length) {
    const [l, p, at] = Q.shift(); if (seen[l]) continue; if (l === tl) { const e = route(...at, tx, ty, l); if (e) { best = [...p, ...e]; break; } } if (!start.some(s => s[0] === l) || start.length === 1) seen[l] = 1;
    if (p.length > 400) break;
    for (const [s, e, i] of LV[l].mouths) { const n = e ? s.from : s.to; if (seen[n]) continue; const a = route(...at, ...spot(s, e), l); if (!a) continue; const c = climb(i, e ? s.long : 0, e ? 0 : s.long), o = spot(s, 1 - e); Q.push([n, [...p, ...a, [...(e ? s.seg.at(-1).b : s.seg[0].a).slice(0, 2), l], ...c, [...o, n]], o]); }
  }
  if (!best) return false; path = best; const e = path.at(-1); marker.position.set(e[0], level(...e) + .03, -e[1]); marker.visible = true; return true;
}
const walkTo = (...a) => { if (!go(...a)) note('There is no way to walk there from here.'); };
const ray = new THREE.Raycaster();
function pick(d) { ray.set(cam.position, d); const h = ray.intersectObject(house, true)[0]; if (!h) return null; const X = h.point.x, Y = -h.point.z, Z = h.point.y; for (const s of ST) { const q = along(s, X, Y); if (q.e < s.width / 2 && q.s > .2 && q.s < s.long - .2 && Math.abs(q.z - Z) < .25) { const up = lv === s.from || (lv !== s.to && q.s > s.long / 2); return [...spot(s, up ? 1 : 0), up ? s.to : s.from]; } } for (const l of W.levels) if (Math.abs(Z - l.z) < .1) return [X, Y, l.id]; return null; }
// ---- light
async function light(h, first) {
  if (h === hour && !first) return; const old = hour, mark = v => document.querySelectorAll('.seg button').forEach(b => b.setAttribute('aria-pressed', b.dataset.h === v)); mark(h); if (!first) note('Changing the light');
  try { const N = [...W.parts, 'sky'], T = await Promise.all(N.map(p => tex(`${p}-${h}`))); N.forEach((p, i) => { const u = mats[p]?.uniforms; if (u) { u.A.value = first ? T[i] : u.B.value; u.B.value = T[i]; } }); hour = h; plant(h).catch(console.error); beams(h); forget(); mixer.value = first ? 1 : 0; if (!first) $('.note').classList.remove('on'); }
  catch (e) { if (first) throw e; mark(old); note('That light could not load. Try again.'); }
}
let nt; function note(s) { const n = $('.note'); n.textContent = s; n.classList.add('on'); clearTimeout(nt); nt = setTimeout(() => n.classList.remove('on'), 6000); }
// ---- keys, dragging, tapping, round pad
const keys = {}, K = { KeyW: 'f', ArrowUp: 'f', KeyS: 'b', ArrowDown: 'b', KeyA: 'l', KeyD: 'r', ArrowLeft: 'tl', ArrowRight: 'tr' };
addEventListener('keydown', e => { if (!K[e.code] || e.ctrlKey || e.metaKey || e.altKey || e.target.closest('select')) return; keys[K[e.code]] = 1; path = []; e.preventDefault(); }); addEventListener('keyup', e => { if (K[e.code]) keys[K[e.code]] = 0; }); addEventListener('blur', () => { for (const k in keys) keys[k] = 0; });
let grab = null; const turnBy = () => 2 * Math.tan(cam.fov * Math.PI / 360) / view.clientHeight;
view.addEventListener('pointerdown', e => { view.setPointerCapture(e.pointerId); grab = [e.clientX, e.clientY, 0, e.pointerId]; view.classList.add('on'); });
view.addEventListener('pointermove', e => { if (!grab || e.pointerId !== grab[3]) return; const dx = e.clientX - grab[0], dy = e.clientY - grab[1]; grab[2] += Math.abs(dx) + Math.abs(dy); yaw += dx * turnBy(); pitch = clamp(pitch + dy * turnBy(), -1.3, 1.3); grab[0] = e.clientX; grab[1] = e.clientY; });
view.addEventListener('pointercancel', () => { grab = null; view.classList.remove('on'); });
view.addEventListener('pointerup', e => { view.classList.remove('on'); if (!grab || e.pointerId !== grab[3]) return; const tap = grab[2] < 8; grab = null; if (!tap || !house) return; const b = view.getBoundingClientRect(), t = pick(new THREE.Vector3((e.clientX - b.left) / b.width * 2 - 1, 1 - (e.clientY - b.top) / b.height * 2, .5).unproject(cam).sub(cam.position).normalize()); if (t) walkTo(...t); });
const stick = $('#stick'), knob = stick.firstChild; let js = [0, 0]; const push = e => { const b = stick.getBoundingClientRect(); let a = (e.clientX - b.left) / b.width * 2 - 1, c = (e.clientY - b.top) / b.height * 2 - 1; const l = Math.hypot(a, c); if (l > 1) { a /= l; c /= l; } js = [a, -c]; path = []; knob.style.transform = `translate(${a * 34}px,${c * 34}px)`; };
stick.onpointerdown = e => { stick.setPointerCapture(e.pointerId); push(e); }; stick.onpointermove = e => { if (stick.hasPointerCapture(e.pointerId)) push(e); }; stick.onpointerup = stick.onpointercancel = () => { js = [0, 0]; knob.style.transform = ''; };
// ---- reflections: one picture of each room, taken by the page the first time you walk in
const shots = {}; let want = null, held = null; const mirrors = [], rays = [];
function forget() { for (const n in shots) { shots[n].dispose(); delete shots[n]; } want = null; }
function look() {
  const s = lv.startsWith('stair') ? null : W.rooms.findIndex(q => q.level === lv && q.poly && hit(q.poly, x, y)); if (s === null || s < 0 || !W.gloss) return; want = s;
}
function shoot(i) {
  const q = W.rooms[i], Z = LV[q.level].z, H = LV[q.level].height || 2.8, X = q.poly.map(p => p[0]), Y = q.poly.map(p => p[1]), t = shots[i] ||= new THREE.WebGLCubeRenderTarget(phone ? 128 : 256, { generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter });
  env.probe.value.set(q.at[0], Z + 1.4, -q.at[1]); env.lo.value.set(Math.min(...X), Z, -Math.max(...Y)); env.hi.value.set(Math.max(...X), Z + H, -Math.min(...Y));
  if (!t.done) { const c = new THREE.CubeCamera(.05, 400, t), hide = [marker, ...mirrors, ...rays], was = hide.map(o => o.visible); hide.forEach(o => { o.visible = false; }); env.on.value = 0; env.E.value = none; c.position.copy(env.probe.value); scene.add(c); c.updateMatrixWorld(true); c.update(r, scene); scene.remove(c); hide.forEach((o, j) => { o.visible = was[j]; }); t.done = true; }
  env.E.value = t.texture; held = i;
}
let beat = 0;
function reflect(dt) { // fade the old room out, swap, fade the new one in
  if (++beat % 8 === 1) look(); if (want === null) { env.on.value = Math.max(0, env.on.value - dt * 4); if (!env.on.value) held = null; return; }
  if (held !== want) { env.on.value = Math.max(0, env.on.value - dt * 5); if (!env.on.value && mixer.value >= 1) shoot(want); } else env.on.value = Math.min(1, env.on.value + dt * 3);
}
// ---- sunbeams: thin sheets of light from each sunny window, following the sun to the floor or wall
const dust = { t: { value: 0 }, power: { value: 0 } };
const beamMat = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcColorFactor, uniforms: { ...dust, k: mixer }, vertexShader: 'attribute vec3 face;varying vec2 u;varying vec3 w,f;void main(){u=uv;w=position;f=face;gl_Position=projectionMatrix*viewMatrix*vec4(position,1.);}', fragmentShader: `
varying vec2 u; varying vec3 w, f; uniform float t, power, k;
float h(vec2 p) { return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5); } float n(vec2 p) { vec2 i = floor(p), q = fract(p); q = q * q * (3. - 2. * q); return mix(mix(h(i), h(i + vec2(1, 0)), q.x), mix(h(i + vec2(0, 1)), h(i + 1.), q.x), q.y); }
void main() { vec3 v = w - cameraPosition; float l = length(v), a = power * k * smoothstep(0., .12, u.y) * smoothstep(1., .88, u.y) * smoothstep(0., .03, u.x) * pow(1. - u.x, .8) * (.55 + .9 * n(vec2(u.x * 5. - t * .05, u.y * 3. + w.x * 2.))) * (.25 + .75 * abs(dot(v / l, f))) * smoothstep(.2, 1.2, l); gl_FragColor = vec4(max(vec3(0.), vec3(1., .84, .62) * a + (h(gl_FragCoord.xy + u * 91.) - .5) / 90.), 1.); }` });
function beams(h) {
  for (const m of rays) { scene.remove(m); m.geometry.dispose(); } rays.length = 0; const s = W.sun?.[h]; if (!s || !house) return; dust.power.value = h === 'gold' ? .034 : .02;
  const d = new THREE.Vector3(s[0], s[2], -s[1]), up = new THREE.Vector3(0, 1, 0), P = [], U = [], F = [], I = [];
  for (const [a, b, c, wd, ht, t, side] of W.windows || []) {
    const out = new THREE.Vector3(-Math.sin(t) * side, 0, -Math.cos(t) * side), along_ = new THREE.Vector3(Math.cos(t), 0, -Math.sin(t)), mid = new THREE.Vector3(a, c, -b); if (d.dot(out) > -.12) continue;
    const reach = y0 => { const o = mid.clone().addScaledVector(along_, wd * .21).addScaledVector(up, y0).addScaledVector(d, .3 / -d.dot(out)); ray.set(o, d); ray.far = 9; const q = ray.intersectObject(house, true)[0]; ray.far = Infinity; return Math.min(9, (q ? q.distance : 9) + .3 / -d.dot(out)); };
    const top = reach(ht * .42), low = reach(-ht * .42); if (Math.max(top, low) < .9) continue; const n = Math.max(3, Math.round(wd / .3)), face = along_.clone().sub(d.clone().multiplyScalar(along_.dot(d))).normalize();
    for (let i = 0; i < n; i++) { const o = mid.clone().addScaledVector(along_, wd * ((i + .5) / n - .5) * .94), B = P.length / 3; for (const [y0, L] of [[-ht * .48, low], [ht * .48, top]]) for (const e of [0, 1]) { const p = o.clone().addScaledVector(up, y0).addScaledVector(d, L * e); P.push(p.x, p.y, p.z); U.push(e, y0 > 0 ? 1 : 0); F.push(face.x, face.y, face.z); } I.push(B, B + 1, B + 3, B, B + 3, B + 2); }
  }
  if (!P.length) return; const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(U, 2)); g.setAttribute('face', new THREE.Float32BufferAttribute(F, 3)); g.setIndex(I); const m = new THREE.Mesh(g, beamMat); m.frustumCulled = false; m.renderOrder = 3; rays.push(m); scene.add(m);
}
// ---- the map in the corner: outlines of the rooms, a dot for you, select a room to walk there
const plan = $('#plan'), svg = $('#plan svg'), mapBtn = $('.map button'); let onMap = null, you, inRoom;
const hit = (P, px, py) => { let c = false; for (let i = 0, j = P.length - 1; i < P.length; j = i++) { const [a, b] = P[i], [d, e] = P[j]; if ((b > py) !== (e > py) && px < (d - a) * (py - b) / (e - b) + a) c = !c; } return c; };
const el = (n, a, up = svg) => { const e = document.createElementNS('http://www.w3.org/2000/svg', n); for (const k in a) e.setAttribute(k, a[k]); up.append(e); return e; };
const fold = on => { plan.hidden = !on; mapBtn.setAttribute('aria-expanded', on); mapBtn.textContent = on ? 'Hide map' : 'Map'; };
mapBtn.onclick = () => { fold(plan.hidden); $('.note').classList.remove('on'); };
function drawMap(l) {
  onMap = l; inRoom = undefined; svg.replaceChildren(); const R = W.rooms.filter(q => q.level === l && q.poly); if (!R.length) return;
  const X = R.flatMap(q => q.poly.map(p => p[0])), Y = R.flatMap(q => q.poly.map(p => -p[1])), a = Math.min(...X) - .3, b = Math.min(...Y) - .3; svg.setAttribute('viewBox', `${a} ${b} ${Math.max(...X) + .3 - a} ${Math.max(...Y) + .3 - b}`);
  const k = (Math.max(...Y) - b) / 29; for (const q of R) { const e = el('path', { d: 'M' + q.poly.map(p => `${p[0]} ${-p[1]}`).join('L') + 'Z' }); q.shape = e; e.onclick = () => { walkTo(...q.at, q.level); if (phone) fold(false); }; e.onpointerenter = () => { $('#plan p').textContent = q.name; }; e.onpointerleave = () => { inRoom = undefined; }; }
  you = el('g', { class: 'you' }); const g = el('g', { transform: `scale(${Math.max(.45, k)})` }, you); el('polygon', { points: '0,0 -1.3,-2.3 1.3,-2.3' }, g); el('circle', { r: .55 }, g);
}
function mapTick() {
  if (plan.hidden) return; const s = lv.startsWith('stair') && ST[+lv.slice(6)], l = s ? (along(s, x, y).s > s.long / 2 ? s.to : s.from) : lv; if (l !== onMap) drawMap(l); if (!you) return;
  you.setAttribute('transform', `translate(${x} ${-y}) rotate(${-yaw * 180 / Math.PI})`); const q = W.rooms.find(o => o.shape && o.level === l && hit(o.poly, x, y)) || null;
  if (q !== inRoom && (q || inRoom === undefined)) { inRoom = q; for (const o of W.rooms) o.shape?.classList.toggle('here', o === q); if (!svg.matches(':hover')) $('#plan p').textContent = q ? q.name : LV[l].name; }
}
// ---- every frame
let last = 0, slow = 0;
function move(dt) {
  const f = (keys.f || 0) - (keys.b || 0) + js[1], s = (keys.r || 0) - (keys.l || 0) + js[0], onS = lv.startsWith('stair'), V = onS ? 1.15 : 1.75; yaw += ((keys.tl || 0) - (keys.tr || 0)) * dt * 1.6; let vx = 0, vy = 0;
  if (f || s) {
    const n = Math.max(1, Math.hypot(f, s)); vx = (-Math.sin(yaw) * f + Math.cos(yaw) * s) / n * V; vy = (Math.cos(yaw) * f + Math.sin(yaw) * s) / n * V; marker.visible = false; const ox = x, oy = y;
    if (free(x + vx * dt, y + vy * dt)) { x += vx * dt; y += vy * dt; } else if (free(x + vx * dt, y)) x += vx * dt; else if (free(x, y + vy * dt)) y += vy * dt;
    if (Math.hypot(x - ox, y - oy) < Math.hypot(vx, vy) * dt * .3) { const m = Math.hypot(vx, vy), a = vx / m, b = vy / m; out: for (const o of [.06, .12, .18, .24, .3]) for (const q of [1, -1]) if (free(x - b * o * q + a * .1, y + a * o * q + b * .1) && free(x - b * dt * .8 * q, y + a * dt * .8 * q)) { x -= b * dt * .8 * q; y += a * dt * .8 * q; break out; } }
    cross();
  } else if (path.length) {
    const [a, b, l] = path[0], d = Math.hypot(a - x, b - y); lv = l; if (d < .05) { path.shift(); if (!path.length) marker.visible = false; } else { const v = Math.min(V, d / dt); vx = (a - x) / d * v; vy = (b - y) / d * v; x += vx * dt; y += vy * dt; if (!grab && d > .3) { const w = Math.atan2(-(a - x), b - y) - yaw; yaw += Math.atan2(Math.sin(w), Math.cos(w)) * Math.min(1, dt * (onS ? 3.4 : 2.4)); pitch *= 1 - dt; } }
  }
  z += (level(x, y, lv) - z) * Math.min(1, dt * 12); if (vx || vy) bob += dt * 7; return vx || vy;
}
// the photographic finish: glow round bright lights, a gentle film curve, colour, softer darker corners, fine grain
const film = { on: !new URLSearchParams(location.search).has('plain'), T: new THREE.WebGLRenderTarget(4, 4, { samples: 4, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter }), cam: new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1), scene: new THREE.Scene() };
film.mat = new THREE.ShaderMaterial({ depthTest: false, depthWrite: false, uniforms: { T: { value: film.T.texture }, px: { value: new THREE.Vector2() }, t: { value: 0 } }, vertexShader: 'varying vec2 u;void main(){u=uv;gl_Position=vec4(position.xy,0.,1.);}', fragmentShader: `
varying vec2 u; uniform sampler2D T; uniform vec2 px; uniform float t;
float h(vec2 p) { vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec3 halo(float l) { vec2 d = exp2(l) / px * .5; vec3 s = vec3(0.); for (int i = 0; i < 4; i++) { vec3 a = textureLod(T, u + d * vec2(i < 2 ? -1. : 1., i == 0 || i == 2 ? -1. : 1.), l).rgb; s += a * smoothstep(.72, 1., max(a.r, a.g)); } return s * .25; }
void main() {
  vec2 q = u - .5; float asp = px.x / px.y, e = dot(q * vec2(asp, 1.), q * vec2(asp, 1.)) / (.25 * asp * asp + .25);
  vec2 o = q * e * .0011; vec3 c = vec3(texture2D(T, u + o).r, texture2D(T, u).g, texture2D(T, u - o).b); // a real lens splits colour a touch at the edge
  c = mix(c, textureLod(T, u, 1.4).rgb, smoothstep(.55, 1.1, e) * .45);
  vec3 g = halo(2.) * .3 + halo(4.) * .4 + halo(5.5) * .5; c = 1. - (1. - c) * (1. - clamp(g * vec3(1., .86, .68) * .22, 0., 1.));
  float l = dot(c, vec3(.2126, .7152, .0722)); c = mix(c, c * c * (3. - 2. * c), .26); c = mix(vec3(l), c, .97);
  c += mix(vec3(-.006, .0, .010), vec3(.010, .003, -.010), smoothstep(.15, .8, l)); c = c * .985 + .008;
  c *= 1. - .20 * e * e; float n = h(gl_FragCoord.xy + floor(t * 24.) * 17.13) + h(gl_FragCoord.yx + floor(t * 24.) * 9.7 + 31.) - 1.; c += n * .021 * (1. - .6 * l);
  gl_FragColor = vec4(c, 1.);
}` });
film.scene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), film.mat)); film.scene.children[0].frustumCulled = false;
function expose(now) {
  if (!film.on) return r.render(scene, cam);
  r.getDrawingBufferSize(film.mat.uniforms.px.value); const { x: a, y: b } = film.mat.uniforms.px.value; if (film.T.width !== a || film.T.height !== b) film.T.setSize(a, b);
  if (!calm) film.mat.uniforms.t.value = (now / 1000) % 60; r.setRenderTarget(film.T); r.render(scene, cam); r.setRenderTarget(null); r.render(film.scene, film.cam);
}
function tick(now) {
  const dt = Math.min(.05, (now - last) / 1000); last = now; const m = move(dt); mixer.value = Math.min(1, mixer.value + dt / 1.2);
  cam.position.set(x, z + EYE + (m && !calm ? Math.sin(bob) * .012 : 0), -y); cam.rotation.set(pitch, yaw, 0); reflect(dt); if (!calm) dust.t.value += dt; expose(now); mapTick();
  if (dt > .034) { if (++slow === 90 && r.getPixelRatio() > 1) { r.setPixelRatio(Math.max(1, r.getPixelRatio() * .75)); slow = 0; size(); } } else slow = Math.max(0, slow - 1);
}
function size() { const w = view.clientWidth, h = view.clientHeight; r.setSize(w, h); cam.aspect = w / h; cam.fov = w < h ? 78 : 62; cam.updateProjectionMatrix(); const t = $('.top').offsetHeight; $('.map').style.top = t + 14 + 'px'; $('.note').style.top = t + (w < 760 ? 66 : 14) + 'px'; } addEventListener('resize', size); size();
try {
  const [glb, w] = await Promise.all([new GLTFLoader().setDRACOLoader(new DRACOLoader().setDecoderPath(base + 'examples/jsm/libs/draco/gltf/')).loadAsync('walk/house.glb'), fetch('walk/walk.json').then(q => q.json())]); W = w;
  ST = W.stairs.map(s => { let run = 0; const seg = s.line.slice(1).map((b, i) => { const a = s.line[i], n = Math.hypot(b[0] - a[0], b[1] - a[1]), g = { a, b, n, run }; run += n; return g; }); return { ...s, seg, long: run, span: [s.line[0][2], s.line.at(-1)[2]] }; });
  for (const l of W.levels) LV[l.id] = { ...l, mouths: ends(l.id) };
  glb.scene.traverse(o => { if (o.isMesh) { const n = W.parts.find(p => p === o.name || p === o.parent?.name), f = W.levels[+/^l(\d+)/.exec(n)?.[1]]; o.material = mats[n] ||= lit(f ? f.z : 0, n === 'ext' && W.ground === 'garden' ? 1 : 0); } }); scene.add(house = glb.scene);
  const pane = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, premultipliedAlpha: true, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, uniforms: { ...env }, vertexShader: 'attribute vec2 size;varying vec3 w,n;varying vec2 q,z;void main(){vec4 p=modelMatrix*vec4(position,1.);w=p.xyz;n=mat3(modelMatrix)*normal;q=(uv-.5)*size;z=size*.5;gl_Position=projectionMatrix*viewMatrix*p;}', fragmentShader: `
varying vec3 w, n; varying vec2 q, z; uniform samplerCube E; uniform float on; uniform vec3 probe, lo, hi;
float h(vec2 p) { vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float ns(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(h(i), h(i + vec2(1, 0)), f.x), mix(h(i + vec2(0, 1)), h(i + vec2(1, 1)), f.x), f.y); }
void main() { // clear 10 mm glass: two faces reflect 4% each head on and far more at an angle; the body is faintly green
  vec3 V = normalize(w - cameraPosition), N = normalize(n); if (dot(N, V) > 0.) N = -N; float c0 = clamp(-dot(N, V), 0., 1.), f = .04 + .96 * pow(1. - c0, 5.), F = min(.6, 2. * f / (1. + f));
  vec3 R = reflect(V, N) + 1e-5, m = max((hi - w) / R, (lo - w) / R), g = min(w - lo, hi - w); float in_ = smoothstep(-.3, 0., min(g.x, min(g.y, g.z)));
  vec3 a = textureLod(E, mix(R, w + R * min(m.x, min(m.y, m.z)) - probe, in_), .6).rgb, e = mix(vec3(.62, .58, .53), a, on * in_);
  float edge = 1. - smoothstep(.0, .012, min(z.x - abs(q.x), z.y - abs(q.y))), smear = smoothstep(.52, .85, ns(q * vec2(5., 7.) + z * 3.) * .6 + ns(q * 23.) * .4) * smoothstep(.6, 1., w.y) * (1. - smoothstep(1.35, 1.8, w.y)), body = (.014 + .035 * smear * (.6 + .8 * ns(vec2(q.x * 60. + q.y * 45., q.y * 300.)))) / max(c0, .3); F *= 1. - .3 * smear; vec3 tint = vec3(.60, .72, .66);
  gl_FragColor = vec4(e * F + tint * (body + edge * .35) * .8, clamp(F + body + edge * .35, 0., 1.));
}` });
  for (const [a, b, c, wd, ht, t] of W.glass) { const m = new THREE.Mesh(new THREE.PlaneGeometry(wd, ht), pane); m.geometry.setAttribute('size', new THREE.BufferAttribute(new Float32Array([wd, ht, wd, ht, wd, ht, wd, ht]), 2)); m.position.set(a, c, -b); m.rotation.y = t; m.renderOrder = 2; scene.add(m); }
  for (const [a, b, c, wd, ht, t] of W.mirrors || []) { const m = new Reflector(new THREE.PlaneGeometry(wd, ht), { color: new THREE.Color().setRGB(.5, .5, .5, THREE.LinearSRGBColorSpace), textureWidth: phone ? 512 : 1024, textureHeight: phone ? 512 : 1024, clipBias: .003 }); m.position.set(a, c, -b); m.rotation.y = t; mirrors.push(m); scene.add(m); }
  if (W.gloss) await Promise.all(W.parts.map(p => tex(`${p}-gloss`).then(q => { if (mats[p]?.uniforms.G) mats[p].uniforms.G.value = q; })));
  for (const n of ['leaves', 'bark']) TL.loadAsync(`walk/scan/${n}.webp`).then(t => { t.colorSpace = THREE.NoColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8; vegs[n].uniforms.T.value = t; });
  marker = new THREE.Mesh(new THREE.RingGeometry(.16, .2, 40).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: .85 })); marker.visible = false; scene.add(marker);
  [lv, x, y] = [W.start.level, ...W.start.at]; yaw = (W.start.look || 0) * Math.PI / 180; z = LV[lv].z;
  for (const [k, n] of W.hours) { const b = document.createElement('button'); b.dataset.h = k; b.textContent = n; b.onclick = () => light(k); $('.seg').append(b); } $('.seg').hidden = W.hours.length < 2;
  const sel = $('#rooms'); sel.append(new Option('Choose a room', '')); for (const l of W.levels) { const g = document.createElement('optgroup'); g.label = l.name; W.rooms.forEach((q, i) => { if (q.level === l.id) g.append(new Option(q.name, i)); }); sel.append(g); }
  sel.onchange = () => { const q = W.rooms[sel.value]; sel.value = ''; if (q) walkTo(...q.at, q.level); };
  await light((W.hours.find(h => h[0] === 'gold') || W.hours[0])[0], true); clearTimeout(late); fold(innerWidth > 700); r.setAnimationLoop(tick); $('.load').classList.add('off'); note(phone ? 'Drag to look. Tap the floor or use the round pad to walk.' : 'Drag to look. Select a spot on the floor to walk there, or use W, A, S and D.');
  window.walk = { film, scan, env, rays, mirrors, go, move, free, rooms: W.rooms, levels: W.levels, keys, at: () => [x, y, lv, z, path.length], path: () => path, set: (a, b, c, d, l = lv) => { [x, y, yaw, pitch, lv] = [a, b, c, d, l]; z = level(x, y, lv); path = []; } };
} catch (e) { console.error(e); fail('The house could not load. Refresh to try again.'); }
