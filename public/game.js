import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { setupHunt } from './hunt.js';

const DRACO_PATH = './vendor/draco/';

const PLAYER_RADIUS = 0.24;
const WALK_SPEED = 1.5;          // m/s at full stick
const LOOK_SPEED = 0.0055;       // rad per CSS pixel
const STICK_RADIUS = 56;         // CSS px of joystick travel
const MAX_PITCH = THREE.MathUtils.degToRad(80);

const $ = (id) => document.getElementById(id);

// ---------------------------------------------------------------- iOS / page lock
// Safari ignores user-scalable=no, so block pinch / double-tap zoom and scrolling by hand.
for (const type of ['gesturestart', 'gesturechange', 'gestureend']) {
  document.addEventListener(type, (e) => e.preventDefault(), { passive: false });
}
document.addEventListener('touchmove', (e) => e.preventDefault(), { passive: false });
document.addEventListener('dblclick', (e) => e.preventDefault(), { passive: false });
document.addEventListener('contextmenu', (e) => e.preventDefault());
let lastTouchEnd = 0;
document.addEventListener('touchend', (e) => {
  const now = performance.now();
  if (now - lastTouchEnd < 350 && e.target.tagName !== 'BUTTON') e.preventDefault();
  lastTouchEnd = now;
}, { passive: false });

// ---------------------------------------------------------------- renderer
const canvas = $('view');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.NoToneMapping;   // lighting is baked + tone-mapped already

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x1b1411);
const camera = new THREE.PerspectiveCamera(70, 1, 0.03, 30);
camera.rotation.order = 'YXZ';

function resize() {
  // innerWidth/innerHeight track the *visible* area on iOS (unlike 100vh)
  const w = window.innerWidth;
  const h = window.innerHeight;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  // keep at least ~74 deg of horizontal view in portrait
  const minHFov = THREE.MathUtils.degToRad(74);
  const vFovForH = 2 * Math.atan(Math.tan(minHFov / 2) / camera.aspect);
  camera.fov = THREE.MathUtils.clamp(THREE.MathUtils.radToDeg(vFovForH), 62, 90);
  camera.updateProjectionMatrix();
}
window.addEventListener('resize', resize);
window.addEventListener('orientationchange', () => setTimeout(resize, 250));
window.visualViewport?.addEventListener('resize', resize);
resize();

// ---------------------------------------------------------------- loading
async function fetchWithProgress(url, expected, onBytes) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${url}: HTTP ${res.status}`);
  const total = Number(res.headers.get('content-length')) || expected || 0;
  if (!res.body || !res.body.getReader) {
    const buf = await res.arrayBuffer();
    onBytes(buf.byteLength, total);
    return buf;
  }
  const reader = res.body.getReader();
  const chunks = [];
  let got = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    chunks.push(value);
    got += value.byteLength;
    onBytes(got, total);
  }
  const out = new Uint8Array(got);
  let o = 0;
  for (const c of chunks) { out.set(c, o); o += c.byteLength; }
  return out.buffer;
}

async function textureFromBuffer(buf) {
  const url = URL.createObjectURL(new Blob([buf], { type: 'image/jpeg' }));
  const img = new Image();
  img.src = url;
  await img.decode();
  URL.revokeObjectURL(url);
  const tex = new THREE.Texture(img);
  tex.flipY = false;                       // glTF UV convention
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  tex.needsUpdate = true;
  return tex;
}

function setProgress(frac) {
  const pct = Math.round(frac * 100);
  $('load-fill').style.width = `${pct}%`;
  $('load-text').textContent = `Loading… ${pct}%`;
}

async function loadAssets() {
  const manifest = await (await fetch('scene.json', { cache: 'no-cache' })).json();
  const v = `?v=${manifest.version}`;
  const names = ['room.glb', 'room.jpg', 'hidden.jpg'];
  const got = Object.fromEntries(names.map((n) => [n, 0]));
  const totals = Object.fromEntries(names.map((n) => [n, manifest.files[n] || 1]));
  const report = () => {
    const sumGot = names.reduce((a, n) => a + Math.min(got[n], totals[n]), 0);
    const sumTot = names.reduce((a, n) => a + totals[n], 0);
    setProgress(sumGot / sumTot * 0.97);
  };
  const bufs = await Promise.all(names.map((n) =>
    fetchWithProgress(n + v, manifest.files[n], (g, t) => { got[n] = g; if (t) totals[n] = t; report(); })));

  const draco = new DRACOLoader().setDecoderPath(DRACO_PATH).setDecoderConfig({ type: 'wasm' });
  const loader = new GLTFLoader().setDRACOLoader(draco);
  const [gltf, roomTex, hiddenTex] = await Promise.all([
    loader.parseAsync(bufs[0], ''),
    textureFromBuffer(bufs[1]),
    textureFromBuffer(bufs[2]),
  ]);
  setProgress(1);
  return { manifest, gltf, roomTex, hiddenTex };
}

// ---------------------------------------------------------------- world
const world = {
  colliders: [],     // {minX, maxX, minZ, maxZ}
  bounds: null,
  spawn: null,
  eye: 1.6,
  hidden: [],        // filled by the game layer
};

function buildWorld({ manifest, gltf, roomTex, hiddenTex }) {
  const roomMat = new THREE.MeshBasicMaterial({ map: roomTex });
  const hiddenNodes = [];
  gltf.scene.traverse((o) => {
    if (o.name && o.name.startsWith('hidden_')) hiddenNodes.push(o);
  });
  gltf.scene.traverse((o) => {
    if (!o.isMesh) return;
    let p = o;
    let isHidden = false;
    while (p) { if (p.name && p.name.startsWith('hidden_')) { isHidden = true; break; } p = p.parent; }
    if (!isHidden) {
      o.material = roomMat;
      o.userData.isRoom = true;
    }
  });
  scene.add(gltf.scene);
  gltf.scene.updateMatrixWorld(true);

  world.eye = manifest.eyeHeight;
  world.bounds = manifest.bounds;
  world.spawn = manifest.spawn;
  world.colliders = manifest.colliders.map((c) => ({
    name: c.name, minX: c.min[0], maxX: c.max[0], minZ: c.min[2], maxZ: c.max[2],
  }));
  world.roomMeshes = [];
  gltf.scene.traverse((o) => { if (o.isMesh && o.userData.isRoom) world.roomMeshes.push(o); });
  world.hiddenNodes = hiddenNodes;
  world.hiddenTex = hiddenTex;
  world.manifest = manifest;
}

// ---------------------------------------------------------------- player + collision
const START_PITCH = -0.28;
const player = { x: 0, z: 0, yaw: 0, pitch: START_PITCH };

function resetPlayer() {
  player.x = world.spawn.position[0];
  player.z = world.spawn.position[2];
  player.yaw = world.spawn.yaw;
  player.pitch = START_PITCH;
}

function collide() {
  const r = PLAYER_RADIUS;
  for (let iter = 0; iter < 3; iter++) {
    for (const c of world.colliders) {
      const cx = THREE.MathUtils.clamp(player.x, c.minX, c.maxX);
      const cz = THREE.MathUtils.clamp(player.z, c.minZ, c.maxZ);
      let dx = player.x - cx;
      let dz = player.z - cz;
      const d2 = dx * dx + dz * dz;
      if (d2 >= r * r) continue;
      if (d2 > 1e-10) {
        const d = Math.sqrt(d2);
        player.x += (dx / d) * (r - d);
        player.z += (dz / d) * (r - d);
      } else {
        // centre is inside the box: push out through the nearest side
        const pushes = [
          [c.minX - r - player.x, 0], [c.maxX + r - player.x, 0],
          [0, c.minZ - r - player.z], [0, c.maxZ + r - player.z],
        ];
        pushes.sort((a, b) => Math.hypot(...a) - Math.hypot(...b));
        player.x += pushes[0][0];
        player.z += pushes[0][1];
      }
    }
  }
  const b = world.bounds;
  player.x = THREE.MathUtils.clamp(player.x, b.min[0] + r, b.max[0] - r);
  player.z = THREE.MathUtils.clamp(player.z, b.min[2] + r, b.max[2] - r);
}

// ---------------------------------------------------------------- input
const input = {
  enabled: false,
  stick: null,          // { id, ox, oy, x, y }  x/y in [-1, 1]
  looks: new Map(),     // pointerId -> { x, y }
  taps: new Map(),      // pointerId -> { x, y, t, moved }
  keys: new Set(),
  onTap: null,
};
const stickEl = $('stick');
const knobEl = stickEl.querySelector('.knob');

function showStick(ox, oy) {
  stickEl.style.left = `${ox}px`;
  stickEl.style.top = `${oy}px`;
  knobEl.style.transform = 'translate(0px, 0px)';
  stickEl.classList.remove('hidden');
}

canvas.addEventListener('pointerdown', (e) => {
  if (!input.enabled) return;
  e.preventDefault();
  canvas.setPointerCapture?.(e.pointerId);
  input.taps.set(e.pointerId, { x: e.clientX, y: e.clientY, t: performance.now(), moved: 0 });
  const leftZone = e.clientX < window.innerWidth * 0.45 && e.pointerType !== 'mouse';
  if (leftZone && !input.stick) {
    input.stick = { id: e.pointerId, ox: e.clientX, oy: e.clientY, x: 0, y: 0 };
    showStick(e.clientX, e.clientY);
  } else {
    input.looks.set(e.pointerId, { x: e.clientX, y: e.clientY });
  }
});

canvas.addEventListener('pointermove', (e) => {
  if (!input.enabled) return;
  const tap = input.taps.get(e.pointerId);
  if (tap) tap.moved = Math.max(tap.moved, Math.hypot(e.clientX - tap.x, e.clientY - tap.y));
  if (input.stick && input.stick.id === e.pointerId) {
    let dx = e.clientX - input.stick.ox;
    let dy = e.clientY - input.stick.oy;
    const len = Math.hypot(dx, dy);
    if (len > STICK_RADIUS) { dx *= STICK_RADIUS / len; dy *= STICK_RADIUS / len; }
    input.stick.x = dx / STICK_RADIUS;
    input.stick.y = dy / STICK_RADIUS;
    knobEl.style.transform = `translate(${dx}px, ${dy}px)`;
    return;
  }
  const look = input.looks.get(e.pointerId);
  if (look) {
    player.yaw -= (e.clientX - look.x) * LOOK_SPEED;
    player.pitch -= (e.clientY - look.y) * LOOK_SPEED;
    player.pitch = THREE.MathUtils.clamp(player.pitch, -MAX_PITCH, MAX_PITCH);
    look.x = e.clientX;
    look.y = e.clientY;
  }
});

function endPointer(e) {
  const tap = input.taps.get(e.pointerId);
  input.taps.delete(e.pointerId);
  if (input.stick && input.stick.id === e.pointerId) {
    input.stick = null;
    stickEl.classList.add('hidden');
  }
  input.looks.delete(e.pointerId);
  if (e.type === 'pointerup' && tap && input.enabled &&
      tap.moved < 12 && performance.now() - tap.t < 400) {
    input.onTap?.(e.clientX, e.clientY);
  }
}
canvas.addEventListener('pointerup', endPointer);
canvas.addEventListener('pointercancel', endPointer);
canvas.addEventListener('lostpointercapture', endPointer);

window.addEventListener('keydown', (e) => { input.keys.add(e.code); });
window.addEventListener('keyup', (e) => { input.keys.delete(e.code); });
window.addEventListener('blur', () => {
  input.keys.clear();
  input.looks.clear();
  input.taps.clear();
  input.stick = null;
  stickEl.classList.add('hidden');
});

function moveVector() {
  let mx = 0;
  let my = 0;       // my < 0 = forward (screen up)
  if (input.stick) { mx = input.stick.x; my = input.stick.y; }
  const k = input.keys;
  if (k.has('KeyW') || k.has('ArrowUp')) my -= 1;
  if (k.has('KeyS') || k.has('ArrowDown')) my += 1;
  if (k.has('KeyA') || k.has('ArrowLeft')) mx -= 1;
  if (k.has('KeyD') || k.has('ArrowRight')) mx += 1;
  const len = Math.hypot(mx, my);
  if (len > 1) { mx /= len; my /= len; }
  // small dead zone so resting thumbs don't drift
  if (len < 0.12) return [0, 0];
  return [mx, my];
}

function updatePlayer(dt) {
  const [mx, my] = moveVector();
  if (mx || my) {
    const sin = Math.sin(player.yaw);
    const cos = Math.cos(player.yaw);
    // forward is -Z rotated by yaw
    const fwd = -my * WALK_SPEED * dt;
    const side = mx * WALK_SPEED * dt;
    player.x += -sin * fwd + cos * side;
    player.z += -cos * fwd - sin * side;
    collide();
  }
  camera.position.set(player.x, world.eye, player.z);
  camera.rotation.set(player.pitch, player.yaw, 0);
}

// ---------------------------------------------------------------- main loop
const hooks = { update: [] };
let last = performance.now();
function frame(now) {
  const dt = Math.min(0.05, (now - last) / 1000);
  last = now;
  if (input.enabled) updatePlayer(dt);
  for (const fn of hooks.update) fn(dt, now);
  renderer.render(scene, camera);
}

// ---------------------------------------------------------------- boot
async function boot() {
  try {
    const assets = await loadAssets();
    buildWorld(assets);
    resetPlayer();
    updatePlayer(0);
    renderer.setAnimationLoop(frame);
    if (new URLSearchParams(location.search).has('debug')) {
      window.__debug = { player, world, camera, input };
    }
    const play = $('play');
    play.disabled = false;
    play.textContent = 'Start';
    $('loader').classList.add('hidden');
    const hunt = setupHunt({ scene, camera, canvas, world, input, hooks, resetPlayer });
    play.addEventListener('click', () => hunt.start());
  } catch (err) {
    console.error(err);
    $('error-text').textContent = `Couldn't load the room: ${err.message}`;
    $('error').classList.remove('hidden');
  }
}

boot();
