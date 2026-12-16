import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';

// ---------- materials ----------
const MATS = [
  { key: 'paint', name: '기체 도장', color: null, kind: 'opaque' },
  { key: 'glass', name: '캐노피', color: '#e6c36a', kind: 'glass' },
  { key: 'dark', name: '레이돔·흡입구', color: '#2a2f35', kind: 'opaque' },
  { key: 'nozzle', name: '노즐', color: '#5b616a', kind: 'opaque' },
  { key: 'accent', name: '꼬리 마킹', color: '#ff5a36', kind: 'opaque' },
  { key: 'missile', name: '미사일', color: '#eef0f2', kind: 'opaque' },
  { key: 'navR', name: '항법등 (좌)', color: '#ff2a2a', kind: 'glow' },
  { key: 'navG', name: '항법등 (우)', color: '#2aff6a', kind: 'glow' },
  { key: 'gear', name: '랜딩기어', color: '#cfd3d8', kind: 'opaque' },
  { key: 'tire', name: '타이어', color: '#202328', kind: 'opaque' },
  { key: 'seat', name: '사출 좌석', color: '#4f5240', kind: 'opaque' },
  { key: 'panel', name: '계기판·조종간', color: '#1d2126', kind: 'opaque' },
  { key: 'engine', name: '엔진', color: '#8e959e', kind: 'opaque' },
  { key: 'flame', name: '화염', color: '#ff8a2a', kind: 'glow' },
  { key: 'core', name: '화염 중심', color: '#fff0b0', kind: 'glow' },
];
const M = Object.fromEntries(MATS.map((m, i) => [m.key, i]));
const PAINTS = [
  ['라이트 그레이', '#8c96a0'], ['다크 그레이', '#4d565f'], ['올리브', '#5b6b3e'], ['네이비', '#2b3a55'],
  ['데저트', '#c2a878'], ['화이트', '#e4e8eb'], ['에어쇼 레드', '#c8302b'], ['블랙', '#25282d'],
];

// ---------- jet shape (meters: x nose-forward, y up, z right) ----------
const YC = 1.55;
const GEAR_PIVOT = YC - 0.35, FLAME_X = -4.3;
const BOUNDS = { x: [-5.7, 4.6], y: [0, 4.0], z: [-3.9, 3.9] };

function fus(x) {
  if (x > 4.5 || x < -4.3) return null;
  if (x > 2.4) { const t = Math.pow((4.5 - x) / 2.1, 0.65); return [0.55 * t, 0.58 * t, YC - (x - 2.4) * 0.06]; }
  if (x < -3.4) { const t = 1 - ((-3.4 - x) / 0.9) * 0.25; return [0.5 * t, 0.55 * t, YC]; }
  return [0.55, 0.6, YC];
}
const wingLE = (az) => 1.0 - 2.4 * ((az - 0.5) / 3.1);

// returns airframe region code: 1 fuselage, 2 canopy, 3 intake, 4 wing, 5 h-stab, 6 fin, 7 missile, 8 nozzle
function airAt(x, y, z, s) {
  const az = Math.abs(z), h = s * 0.5;
  if (x < -4.0 && x > -4.6) {
    const r = Math.hypot(y - YC, z);
    if (r < 0.46 && r > 0.46 - Math.max(0.1, s * 1.1)) return 8;
  }
  const f = fus(x);
  if (f && ((y - f[2]) / f[0]) ** 2 + (z / f[1]) ** 2 <= 1) return 1;
  if (y > YC + 0.2 && ((x - 1.9) / 1.25) ** 2 + ((y - YC - 0.35) / 0.5) ** 2 + (z / 0.36) ** 2 <= 1) return 2;
  if (x > -0.6 && x < 1.7 && az > 0.4 && az < 0.88 && y > YC - 0.5 && y < YC + 0.12) {
    const mouth = x > 1.3 && az > 0.5 && az < 0.8 && y > YC - 0.42 && y < YC + 0.04;
    return mouth ? 0 : 3;
  }
  if (az >= 0.5 && az <= 3.6) {
    const t = (az - 0.5) / 3.1, xt = -2.6 + 0.2 * t, th = Math.max(0.13 - 0.08 * t, h);
    if (x >= xt && x <= wingLE(az) && Math.abs(y - (YC - 0.1)) <= th) return 4;
  }
  if (az > 3.5 && x > -2.7 && x < -0.5 && Math.hypot(y - (YC - 0.1), az - 3.68) <= Math.max(0.09, h)) return 7;
  if (az >= 0.4 && az <= 2.0) {
    const t = (az - 0.4) / 1.6, xl = -2.9 - 0.75 * t, xt = -4.25 + 0.15 * t, th = Math.max(0.08 - 0.04 * t, h);
    if (x >= xt && x <= xl && Math.abs(y - (YC - 0.05)) <= th) return 5;
  }
  if (y > YC + 0.25 && y < YC + 2.2) {
    const t = (y - YC - 0.3) / 1.9, zc = 0.5 + t * 0.4, xl = -2.3 - 1.2 * t, xt = -4.05 + 0.05 * t;
    if (x >= xt && x <= xl && Math.abs(az - zc) <= Math.max(0.08 - 0.03 * t, h)) return 6;
  }
  return 0;
}
function gearAt(x, y, z, s) {
  const az = Math.abs(z), h = s * 0.5;
  if (Math.hypot(x - 2.6, y - 0.22) < 0.22 && Math.abs(z) < Math.max(0.08, h)) return M.tire;
  if (Math.abs(x - 2.6) < Math.max(0.06, h) && Math.abs(z) < Math.max(0.06, h) && y > 0.3 && y < YC - 0.35) return M.gear;
  const r = Math.hypot(x + 0.7, y - 0.28);
  if (r < 0.28 && Math.abs(az - 1.0) < Math.max(0.1, h)) return r < 0.12 ? M.gear : M.tire;
  if (Math.abs(x + 0.7) < Math.max(0.07, h) && Math.abs(az - 1.0) < Math.max(0.07, h) && y > 0.4 && y < YC - 0.2) return M.gear;
  return -1;
}
function flameAt(x, y, z) {
  if (x > FLAME_X || x < -5.6) return -1;
  const rr = 0.38 * (1 - ((FLAME_X - x) / 1.3) * 0.75), r = Math.hypot(y - YC, z);
  return r > rr ? -1 : r < rr * 0.5 ? M.core : M.flame;
}
function surfaceMat(x, y, z, s, k) {
  const az = Math.abs(z), e = Math.max(0.08, s * 0.8);
  switch (k) {
    case 8: return M.nozzle;
    case 2: return Math.abs(x - 1.25) < e * 0.6 ? M.paint : M.glass;
    case 7: return x > -0.75 || x < -2.45 ? M.dark : M.missile;
    case 3: return x > 1.2 ? M.dark : M.paint;
    case 6: return y > YC + 2.2 - e * 1.5 ? M.accent : M.paint;
    case 4: return az > 3.25 && x > wingLE(az) - 0.5 ? (z > 0 ? M.navG : M.navR) : M.paint;
    case 1: return x > 3.9 ? M.dark : x < -3.9 ? M.nozzle : M.paint;
    default: return M.paint;
  }
}
function interiorMat(x, y, z, s) {
  const az = Math.abs(z), t = Math.max(0.06, s * 0.55);
  if (x > -4.0 && x < -0.9 && Math.hypot(y - YC, z) < 0.33) return M.engine;
  if (x > 1.35 && x < 1.85 && az < 0.24 && y > YC - 0.25 && y < YC + 0.75 && (x < 1.55 || y < YC + 0.05)) return M.seat;
  if (x > 2.35 && x < 2.6 && az < 0.32 && y > YC + 0.05 && y < YC + 0.4) return M.panel;
  if (Math.abs(x - 2.05) < t && az < t && y > YC - 0.2 && y < YC + 0.25) return M.panel;
  return -1;
}

const key = (i, j, k) => i + ',' + j + ',' + k;
const hash = (i, j, k) => {
  let h = Math.imul(i * 73856093 ^ j * 19349663 ^ k * 83492791, 0x9e3779b1);
  h ^= h >>> 15; h = Math.imul(h, 0x85ebca6b); h ^= h >>> 13;
  return (h >>> 0) / 4294967296;
};
const mkVox = (i, j, k, m, p) => ({ i, j, k, m, p, h: hash(i, j, k) });

function generate(s) {
  const x0 = Math.floor(BOUNDS.x[0] / s), z0 = Math.floor(BOUNDS.z[0] / s);
  const W = Math.ceil(BOUNDS.x[1] / s) - x0, H = Math.ceil(BOUNDS.y[1] / s), D = Math.ceil(BOUNDS.z[1] / s) - z0;
  const sol = new Uint8Array(W * H * D);
  const I = (a, b, c) => a + W * (b + H * c);
  const map = new Map();
  const put = (a, b, c, m, p) => map.set(key(a + x0, b, c + z0), mkVox(a + x0, b, c + z0, m, p));
  for (let c = 0; c < D; c++) for (let b = 0; b < H; b++) for (let a = 0; a < W; a++) {
    const x = (a + x0 + 0.5) * s, y = (b + 0.5) * s, z = (c + z0 + 0.5) * s;
    const k = airAt(x, y, z, s);
    if (k) { sol[I(a, b, c)] = k; continue; }
    let m = gearAt(x, y, z, s);
    if (m >= 0) { put(a, b, c, m, 1); continue; }
    m = flameAt(x, y, z);
    if (m >= 0) put(a, b, c, m, 2);
  }
  for (let c = 0; c < D; c++) for (let b = 0; b < H; b++) for (let a = 0; a < W; a++) {
    const k = sol[I(a, b, c)];
    if (!k) continue;
    const x = (a + x0 + 0.5) * s, y = (b + 0.5) * s, z = (c + z0 + 0.5) * s;
    const inner = a > 0 && b > 0 && c > 0 && a < W - 1 && b < H - 1 && c < D - 1 &&
      sol[I(a - 1, b, c)] && sol[I(a + 1, b, c)] && sol[I(a, b - 1, c)] &&
      sol[I(a, b + 1, c)] && sol[I(a, b, c - 1)] && sol[I(a, b, c + 1)];
    if (!inner) put(a, b, c, surfaceMat(x, y, z, s, k), 0);
    else { const m = interiorMat(x, y, z, s); if (m >= 0) put(a, b, c, m, 0); }
  }
  return { map, s, dims: [W, H, D], maxO: H + 2 };
}

// ---------- state ----------
const S = {
  size: 0.1, mode: 'orbit', brush: M.paint, paint: PAINTS[0][1], explode: 0, axis: 'z', slice: 1,
  build: 1, fly: false, night: false, outline: true, gap: false, auto: false,
};
let model = null;
const undo = [];

// ---------- three setup ----------
const $ = (id) => document.getElementById(id);
const view = $('view'), canvas = $('c');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(38, 1, 0.1, 400);
const HOME = new THREE.Vector3(10.5, 5.2, 10.5), TARGET = new THREE.Vector3(0, 1.5, 0);
camera.position.copy(HOME);
const controls = new OrbitControls(camera, canvas);
controls.target.copy(TARGET);
controls.enableDamping = true;
controls.maxPolarAngle = Math.PI * 0.495;
controls.minDistance = 3;
controls.maxDistance = 40;
controls.autoRotateSpeed = 1.0;

const hemi = new THREE.HemisphereLight(0xffffff, 0x556070, 1.3);
scene.add(hemi);
const sun = new THREE.DirectionalLight(0xffffff, 2.4);
sun.position.set(6, 12, 5);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -7, right: 7, top: 7, bottom: -7, near: 1, far: 40 });
sun.shadow.bias = -0.0005;
scene.add(sun);
const ground = new THREE.Mesh(new THREE.PlaneGeometry(120, 120), new THREE.ShadowMaterial({ opacity: 0.28 }));
ground.rotation.x = -Math.PI / 2;
ground.receiveShadow = true;
scene.add(ground);
const grid = new THREE.GridHelper(80, 80, 0x8a939b, 0x8a939b);
grid.material.transparent = true;
grid.material.opacity = 0.3;
grid.position.y = 0.001;
scene.add(grid);

const edgeTex = (() => {
  const cv = document.createElement('canvas');
  cv.width = cv.height = 64;
  const g = cv.getContext('2d');
  g.fillStyle = '#fff'; g.fillRect(0, 0, 64, 64);
  g.strokeStyle = 'rgba(0,0,0,0.32)'; g.lineWidth = 6; g.strokeRect(0, 0, 64, 64);
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  return t;
})();
const mats = {
  opaque: new THREE.MeshStandardMaterial({ map: edgeTex, roughness: 0.55, metalness: 0.12 }),
  glass: new THREE.MeshStandardMaterial({ transparent: true, opacity: 0.5, roughness: 0.05, metalness: 0.5, depthWrite: false }),
  glow: new THREE.MeshBasicMaterial({ map: edgeTex }),
};

// part 0 airframe, 1 landing gear, 2 afterburner flame
const jet = new THREE.Group();
scene.add(jet);
const PIVOTS = [[0, 0], [0, GEAR_PIVOT], [FLAME_X, YC]];
const parts = PIVOTS.map(([px, py]) => { const g = new THREE.Group(); g.position.set(px, py, 0); jet.add(g); return g; });
parts[2].visible = false;

const lamp = (color, x, y, z) => { const l = new THREE.PointLight(color, 0, 2.2, 2); l.position.set(x, y, z); jet.add(l); return l; };
const navR = lamp(0xff2020, -1.2, YC, -3.8), navG = lamp(0x20ff60, -1.2, YC, 3.8);
const burner = lamp(0xff8a2a, -5.0, YC, 0);
burner.distance = 10;
const landing = new THREE.SpotLight(0xfff1c8, 0, 30, 0.4, 0.6, 1);
landing.position.set(2.8, 0.7, 0);
landing.target.position.set(14, 0, 0);
jet.add(landing, landing.target);

let boxGeo = null;
let meshes = [];
const baseCols = MATS.map((m) => new THREE.Color(m.color || '#ffffff'));

function buildMeshes() {
  for (const m of meshes) { m.parent.remove(m); m.dispose(); }
  meshes = [];
  if (boxGeo) boxGeo.dispose();
  boxGeo = new THREE.BoxGeometry(model.s, model.s, model.s);
  const buckets = new Map();
  for (const v of model.map.values()) {
    const b = v.p + '|' + MATS[v.m].kind;
    if (!buckets.has(b)) buckets.set(b, []);
    buckets.get(b).push(v);
  }
  for (const [b, list] of buckets) {
    const [p, kind] = b.split('|');
    const mesh = new THREE.InstancedMesh(boxGeo, mats[kind], list.length);
    mesh.castShadow = kind === 'opaque';
    mesh.receiveShadow = kind === 'opaque';
    mesh.renderOrder = kind === 'glass' ? 2 : 0;
    mesh.userData = { list, ids: new Array(list.length) };
    mesh.setColorAt(0, baseCols[0]);
    parts[+p].add(mesh);
    meshes.push(mesh);
  }
}

const _m = new THREE.Matrix4(), _c = new THREE.Color();
function updateInstances() {
  const s = model.s, sc = S.gap ? 0.84 : 1;
  const [lo, hi] = BOUNDS[S.axis], cut = lo + S.slice * (hi - lo);
  const ax = { x: 0, y: 1, z: 2 }[S.axis];
  const bt = S.build * (model.maxO + 2);
  baseCols[M.paint].set(S.paint);
  let shown = 0;
  for (const mesh of meshes) {
    const { list, ids } = mesh.userData;
    let n = 0;
    for (const v of list) {
      const wx = (v.i + 0.5) * s, wy = (v.j + 0.5) * s, wz = (v.k + 0.5) * s;
      if (S.slice < 1 && [wx, wy, wz][ax] > cut) continue;
      const t = bt - (v.j + v.h * 2);
      if (t <= 0) continue;
      const drop = t < 1 ? (1 - t) * (1 - t) * 2.5 : 0;
      const [px, py] = PIVOTS[v.p];
      let ox = 0, oy = 0, oz = 0;
      if (S.explode) {
        const dx = wx, dy = wy - YC, dz = wz;
        const e = (S.explode * (0.6 + v.h * 1.6)) / (Math.hypot(dx, dy, dz) || 1);
        ox = dx * e; oy = dy * e + S.explode * 0.8; oz = dz * e;
      }
      _m.makeScale(sc, sc, sc).setPosition(wx + ox - px, wy + oy + drop - py, wz + oz);
      mesh.setMatrixAt(n, _m);
      _c.copy(baseCols[v.m]).multiplyScalar(0.9 + v.h * 0.16);
      mesh.setColorAt(n, _c);
      ids[n++] = v;
    }
    mesh.count = n;
    shown += n;
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    mesh.computeBoundingSphere();
  }
  $('shown').textContent = shown.toLocaleString();
}

// ---------- stats ----------
function updateStats() {
  const counts = MATS.map(() => 0);
  for (const v of model.map.values()) counts[v.m]++;
  const max = Math.max(...counts);
  $('total').textContent = model.map.size.toLocaleString();
  $('dims').textContent = model.dims.join(' × ');
  $('sub').textContent = `격자 ${model.s.toFixed(2)} m · 복셀 ${model.map.size.toLocaleString()}개`;
  $('bars').innerHTML = MATS.map((m, i) => counts[i] ? `<div class="bar"><span><i style="background:${i === M.paint ? S.paint : m.color}"></i>${m.name}</span><b>${counts[i].toLocaleString()}</b><em style="width:${(counts[i] / max) * 100}%"></em></div>` : '').join('');
}
function rebuild() { buildMeshes(); updateInstances(); updateStats(); }
function regenerate() {
  model = generate(S.size);
  undo.length = 0;
  $('undo').disabled = true;
  rebuild();
}

// ---------- editing ----------
const ray = new THREE.Raycaster(), ptr = new THREE.Vector2();
const cursor = new THREE.LineSegments(
  new THREE.EdgesGeometry(new THREE.BoxGeometry(1, 1, 1)),
  new THREE.LineBasicMaterial({ color: 0xff5a36, depthTest: false }),
);
cursor.renderOrder = 9;
cursor.visible = false;
scene.add(cursor);

function pick(ev) {
  const r = canvas.getBoundingClientRect();
  ptr.set(((ev.clientX - r.left) / r.width) * 2 - 1, -((ev.clientY - r.top) / r.height) * 2 + 1);
  ray.setFromCamera(ptr, camera);
  const hit = ray.intersectObjects(meshes.filter((m) => m.count && m.parent.visible), false).find((h) => h.instanceId != null);
  if (!hit) return null;
  const v = hit.object.userData.ids[hit.instanceId];
  const n = hit.face.normal;
  return { v, mesh: hit.object, id: hit.instanceId, n: [Math.round(n.x), Math.round(n.y), Math.round(n.z)] };
}
const _p = new THREE.Vector3();
function showCursor(h) {
  if (!h || S.mode === 'orbit') { cursor.visible = false; return; }
  h.mesh.getMatrixAt(h.id, _m);
  _p.setFromMatrixPosition(_m);
  if (S.mode === 'add') _p.addScaledVector(new THREE.Vector3(...h.n), model.s);
  h.mesh.parent.localToWorld(_p);
  cursor.position.copy(_p);
  h.mesh.parent.getWorldQuaternion(cursor.quaternion);
  cursor.scale.setScalar(model.s * 1.04);
  cursor.material.color.set(S.mode === 'remove' ? 0xff3b3b : 0xff5a36);
  cursor.visible = true;
}
function apply(op, rec = true) {
  const { type, v, m } = op;
  const k = key(v.i, v.j, v.k);
  if (type === 'add') model.map.set(k, v);
  else if (type === 'remove') model.map.delete(k);
  else model.map.get(k).m = m;
  if (rec) { undo.push(op); $('undo').disabled = false; }
  rebuild();
}
function edit(h) {
  const { v } = h;
  if (S.mode === 'remove') apply({ type: 'remove', v });
  else if (S.mode === 'paint') { if (v.m !== S.brush) apply({ type: 'paint', v, m: S.brush, was: v.m }); }
  else if (S.mode === 'add') {
    const [i, j, k] = [v.i + h.n[0], v.j + h.n[1], v.k + h.n[2]];
    if (j < 0 || model.map.has(key(i, j, k))) return;
    apply({ type: 'add', v: mkVox(i, j, k, S.brush, v.p) });
  }
}
function undoLast() {
  const op = undo.pop();
  if (!op) return;
  if (op.type === 'add') apply({ type: 'remove', v: op.v }, false);
  else if (op.type === 'remove') apply({ type: 'add', v: op.v }, false);
  else apply({ type: 'paint', v: op.v, m: op.was }, false);
  $('undo').disabled = !undo.length;
}

let down = null, hoverEv = null;
canvas.addEventListener('pointerdown', (e) => { down = [e.clientX, e.clientY]; });
canvas.addEventListener('pointermove', (e) => { hoverEv = e; });
canvas.addEventListener('pointerleave', () => { hoverEv = null; cursor.visible = false; });
canvas.addEventListener('pointerup', (e) => {
  if (!down || S.mode === 'orbit') return;
  const moved = Math.hypot(e.clientX - down[0], e.clientY - down[1]);
  down = null;
  if (moved > 6) return;
  const h = pick(e);
  if (h) { edit(h); showCursor(pick(e)); }
});

// ---------- UI ----------
function setMode(m) {
  S.mode = m;
  document.querySelectorAll('[data-mode]').forEach((b) => b.setAttribute('aria-pressed', b.dataset.mode === m));
  canvas.style.cursor = m === 'orbit' ? 'grab' : 'crosshair';
  $('brushbox').hidden = !(m === 'add' || m === 'paint');
  if (m === 'orbit') cursor.visible = false;
}
document.querySelectorAll('[data-mode]').forEach((b) => b.addEventListener('click', () => setMode(b.dataset.mode)));

$('brush').innerHTML = MATS.map((m, i) => `<button class="chip" data-b="${i}" aria-pressed="${i === S.brush}" title="${m.name}"><i style="background:${m.color || S.paint}"></i>${m.name}</button>`).join('');
$('brush').addEventListener('click', (e) => {
  const b = e.target.closest('[data-b]');
  if (!b) return;
  S.brush = +b.dataset.b;
  $('brush').querySelectorAll('[data-b]').forEach((x) => x.setAttribute('aria-pressed', x === b));
});
$('paints').innerHTML = PAINTS.map(([n, c], i) => `<button class="sw" data-c="${c}" aria-pressed="${i === 0}" title="${n}" aria-label="${n}" style="background:${c}"></button>`).join('');
$('paints').addEventListener('click', (e) => {
  const b = e.target.closest('[data-c]');
  if (!b) return;
  S.paint = b.dataset.c;
  $('paints').querySelectorAll('[data-c]').forEach((x) => x.setAttribute('aria-pressed', x === b));
  const chip = $('brush').querySelector(`[data-b="${M.paint}"] i`);
  if (chip) chip.style.background = S.paint;
  updateInstances(); updateStats();
});

const size = $('size');
size.addEventListener('input', () => { $('sizev').textContent = (+size.value).toFixed(2) + ' m'; });
size.addEventListener('change', () => { S.size = +size.value; regenerate(); });
$('explode').addEventListener('input', (e) => { S.explode = +e.target.value; $('explodev').textContent = Math.round((S.explode / 1.5) * 100) + '%'; updateInstances(); });
$('slice').addEventListener('input', (e) => { S.slice = +e.target.value; $('slicev').textContent = Math.round(S.slice * 100) + '%'; updateInstances(); });
document.querySelectorAll('[data-axis]').forEach((b) => b.addEventListener('click', () => {
  S.axis = b.dataset.axis;
  document.querySelectorAll('[data-axis]').forEach((x) => x.setAttribute('aria-pressed', x === b));
  updateInstances();
}));
const toggles = {
  fly: () => {},
  night: (on) => {
    document.body.classList.toggle('night', on);
    hemi.intensity = on ? 0.3 : 1.3;
    sun.intensity = on ? 0.15 : 2.4;
    navR.intensity = navG.intensity = on ? 2 : 0;
    landing.intensity = on ? 80 : 0;
  },
  outline: (on) => { mats.opaque.map = mats.glow.map = on ? edgeTex : null; mats.opaque.needsUpdate = mats.glow.needsUpdate = true; },
  gap: () => updateInstances(),
  auto: (on) => { controls.autoRotate = on; },
};
document.querySelectorAll('[data-t]').forEach((b) => b.addEventListener('click', () => {
  const k = b.dataset.t;
  S[k] = !S[k];
  b.setAttribute('aria-pressed', S[k]);
  toggles[k](S[k]);
}));

let buildStart = -1;
$('build').addEventListener('click', () => { buildStart = performance.now(); S.build = 0; updateInstances(); });
$('undo').addEventListener('click', undoLast);
$('reset').addEventListener('click', () => {
  Object.assign(S, { explode: 0, slice: 1, build: 1 });
  $('explode').value = 0; $('explodev').textContent = '0%';
  $('slice').value = 1; $('slicev').textContent = '100%';
  regenerate();
});
const VIEWS = { persp: HOME.toArray(), front: [17, 2.2, 0.001], side: [0.001, 2.5, 17], top: [0.001, 19, 0.002] };
let camTo = null;
document.querySelectorAll('[data-v]').forEach((b) => b.addEventListener('click', () => { camTo = new THREE.Vector3(...VIEWS[b.dataset.v]); }));

addEventListener('keydown', (e) => {
  if (e.target.closest('input')) return;
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') { e.preventDefault(); undoLast(); return; }
  const m = { 1: 'orbit', 2: 'add', 3: 'remove', 4: 'paint' }[e.key];
  if (m) setMode(m);
});

// ---------- loop ----------
const ro = new ResizeObserver(() => {
  const w = view.clientWidth, h = view.clientHeight;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.fov = w / h < 1 ? 60 : 38;
  camera.updateProjectionMatrix();
});
ro.observe(view);

const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const ALT = 2.4;
let last = performance.now(), dist = 0, flyT = 0;
renderer.setAnimationLoop((now) => {
  const dt = Math.min(0.05, (now - last) / 1000);
  last = now;
  if (buildStart >= 0) {
    S.build = reduce ? 1 : Math.min(1, (now - buildStart) / 3600);
    if (S.build >= 1) buildStart = -1;
    updateInstances();
  }
  const goal = S.fly ? 1 : 0;
  if (flyT !== goal) {
    const prev = flyT;
    flyT = reduce ? goal : goal > flyT ? Math.min(1, flyT + dt * 0.6) : Math.max(0, flyT - dt * 0.6);
    controls.target.y += (flyT - prev) * ALT;
    camera.position.y += (flyT - prev) * ALT;
  }
  const e = flyT * flyT * (3 - 2 * flyT);
  const gearK = Math.max(0, 1 - flyT * 1.6);
  parts[1].scale.set(1, Math.max(0.001, gearK), 1);
  parts[1].visible = gearK > 0.01;
  parts[2].visible = flyT > 0.25;
  if (parts[2].visible) {
    const f = reduce ? 1 : 0.8 + Math.random() * 0.35;
    parts[2].scale.set(Math.min(1, (flyT - 0.25) * 2) * f, 1, 1);
  }
  burner.intensity = parts[2].visible ? 12 * flyT : 0;
  const sway = reduce ? 0 : e;
  jet.position.y = e * ALT + Math.sin(now / 700) * 0.05 * sway;
  jet.rotation.x = Math.sin(now / 1500) * 0.22 * sway;
  jet.rotation.z = 0.06 * e + Math.sin(now / 2300) * 0.04 * sway;
  if (flyT > 0) {
    dist += 30 * dt * e;
    grid.position.x = -(dist % 1);
  }
  if (camTo) {
    const to = camTo.clone();
    to.y += e * ALT;
    camera.position.lerp(to, 0.12);
    controls.target.lerp(new THREE.Vector3(0, TARGET.y + e * ALT, 0), 0.12);
    if (camera.position.distanceTo(to) < 0.03) camTo = null;
  }
  if (hoverEv && S.mode !== 'orbit') { showCursor(pick(hoverEv)); hoverEv = null; }
  controls.update();
  renderer.render(scene, camera);
});

setMode('orbit');
regenerate();
$('loading').remove();
