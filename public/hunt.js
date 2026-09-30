import * as THREE from 'three';
import { Effects, Sound } from './fx.js';

const FOUND_ANIM = 1.3;      // seconds of sparkle + float before an object vanishes
const HINT_TIME = 2.0;       // seconds the hinted object pulses
const TAP_SLOP_PX = 46;      // screen-space forgiveness around each object
const BEST_KEY = 'cozy-finds-best';

const $ = (id) => document.getElementById(id);

function fmtTime(sec) {
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${m}:${String(s).padStart(2, '0')}`;
}

function loadBest() {
  try { return Number(localStorage.getItem(BEST_KEY)) || 0; } catch { return 0; }
}
function saveBest(v) {
  try { localStorage.setItem(BEST_KEY, String(v)); } catch { /* private mode etc. */ }
}

/**
 * Hidden-object game rules on top of the walking engine.
 * ctx: { scene, camera, canvas, world, input, hooks, resetPlayer }
 */
export function setupHunt(ctx) {
  const { scene, camera, canvas, world, input, hooks } = ctx;
  const fx = new Effects(scene);
  const sound = new Sound();
  const raycaster = new THREE.Raycaster();
  const meta = Object.fromEntries(world.manifest.hidden.map((h) => [h.name, h]));

  // ---------------------------------------------------------------- items
  const items = world.hiddenNodes.map((node) => {
    const mat = new THREE.MeshBasicMaterial({ map: world.hiddenTex });
    const meshes = [];
    node.traverse((o) => { if (o.isMesh) { o.material = mat; meshes.push(o); } });
    const box = new THREE.Box3().setFromObject(node);
    const center = box.getCenter(new THREE.Vector3());
    const radius = box.getSize(new THREE.Vector3()).length() / 2;
    // points used for line-of-sight checks: centre, top and the (shrunk) corners
    const samples = [center.clone(), new THREE.Vector3(center.x, box.max.y, center.z)];
    for (const x of [box.min.x, box.max.x]) {
      for (const y of [box.min.y, box.max.y]) {
        for (const z of [box.min.z, box.max.z]) {
          samples.push(new THREE.Vector3(x, y, z).lerp(center, 0.3));
        }
      }
    }
    const m = meta[node.name] || { label: node.name.replace('hidden_', ''), icon: '❓' };
    return {
      name: node.name, label: m.label, icon: m.icon,
      node, meshes, mat, center, radius, samples,
      home: { pos: node.position.clone(), rot: node.rotation.clone(), scale: node.scale.clone() },
      found: false, anim: -1, hint: 0, glow: null, chip: null,
    };
  });

  // ---------------------------------------------------------------- HUD
  const foundEl = $('found');
  const timerEl = $('timer');
  const itemsEl = $('items');
  const hintBtn = $('hint');
  const toastEl = $('toast');
  itemsEl.innerHTML = '';
  for (const it of items) {
    const chip = document.createElement('div');
    chip.className = 'item';
    chip.textContent = it.icon;
    chip.title = it.label;
    itemsEl.appendChild(chip);
    it.chip = chip;
  }

  const state = { running: false, elapsed: 0, hints: 0, count: 0, won: false };
  let toastTimer = 0;

  function toast(text) {
    toastEl.textContent = text;
    toastEl.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove('show'), 1400);
  }

  function renderHud() {
    foundEl.textContent = `Found ${state.count}/${items.length}`;
    timerEl.textContent = fmtTime(state.elapsed);
  }

  function bump(el, cls) {
    el.classList.remove(cls);
    void el.offsetWidth;          // restart the CSS animation
    el.classList.add(cls);
  }

  // ---------------------------------------------------------------- picking
  function visible(it) {
    const origin = camera.position;
    for (const s of it.samples) {
      const dir = s.clone().sub(origin);
      const dist = dir.length();
      raycaster.set(origin, dir.divideScalar(dist));
      raycaster.near = 0;
      raycaster.far = Math.max(0, dist - 0.004);   // tight: objects can be only mm below a surface
      if (raycaster.intersectObjects(world.roomMeshes, false).length === 0) return true;
    }
    return false;
  }

  function screenPos(p) {
    const v = p.clone().project(camera);
    if (v.z > 1 || v.z < -1) return null;
    const r = canvas.getBoundingClientRect();
    return { x: r.left + (v.x + 1) / 2 * r.width, y: r.top + (1 - v.y) / 2 * r.height };
  }

  function candidateAt(clientX, clientY) {
    const r = canvas.getBoundingClientRect();
    const ndc = new THREE.Vector2(((clientX - r.left) / r.width) * 2 - 1, -((clientY - r.top) / r.height) * 2 + 1);
    raycaster.setFromCamera(ndc, camera);
    const ray = raycaster.ray.clone();
    let best = null;
    for (const it of items) {
      if (it.found) continue;
      const dist = it.center.distanceTo(camera.position);
      if (dist > 7) continue;
      const sp = screenPos(it.center);
      if (!sp) continue;
      const screenD = Math.hypot(sp.x - clientX, sp.y - clientY);
      // generous: either the tap ray passes near the object in 3D, or the tap is near it on screen
      const hitR = Math.max(it.radius * 1.8, 0.08);
      const near3d = ray.distanceToPoint(it.center) < hitR;
      if (!near3d && screenD > TAP_SLOP_PX) continue;
      if (best && screenD >= best.screenD) continue;
      if (!visible(it)) continue;
      best = { it, screenD };
    }
    return best?.it || null;
  }

  function onTap(x, y) {
    if (!state.running) return;
    const it = candidateAt(x, y);
    if (it) collect(it);
  }
  input.onTap = onTap;

  function collect(it) {
    it.found = true;
    it.anim = 0;
    it.hint = 0;
    state.count++;
    for (const m of it.meshes) { m.renderOrder = 10; }
    it.mat.depthTest = false;           // float up in front of whatever it was tucked behind
    it.mat.transparent = true;
    if (!it.glow) it.glow = fx.glow();
    fx.burst(it.center);
    sound.found();
    navigator.vibrate?.(25);
    it.chip.classList.add('found');
    bump(it.chip, 'pop');
    bump(foundEl, 'bump');
    toast(`${it.icon} ${it.label}!`);
    renderHud();
    if (state.count === items.length) {
      state.running = false;
      state.won = true;
      setTimeout(showWin, FOUND_ANIM * 1000 + 250);
    }
  }

  // ---------------------------------------------------------------- hint
  /** The pulse is only visible on screen, so nudge the player towards it. */
  function hintDirection(it) {
    const local = it.center.clone().sub(camera.position).applyQuaternion(camera.quaternion.clone().invert());
    const v = it.center.clone().project(camera);
    const onScreen = local.z < 0 && Math.abs(v.x) < 0.9 && Math.abs(v.y) < 0.9;
    if (onScreen) return 'Look closely…';
    const ang = Math.atan2(local.x, -local.z);          // 0 = straight ahead, + = right
    if (Math.abs(ang) > 2.2) return 'Look behind you';
    if (Math.abs(ang) > 0.45) return ang > 0 ? 'Look right' : 'Look left';
    return local.y < 0 ? 'Look down' : 'Look up';
  }

  function hint() {
    if (!state.running) return;
    let best = null;
    let bestD = Infinity;
    for (const it of items) {
      if (it.found) continue;
      const d = it.center.distanceTo(camera.position);
      if (d < bestD) { bestD = d; best = it; }
    }
    if (!best) return;
    best.hint = HINT_TIME;
    if (!best.glow) best.glow = fx.glow();
    state.hints++;
    sound.hint();
    toast(`💡 ${hintDirection(best)}`);
    hintBtn.disabled = true;
    setTimeout(() => { hintBtn.disabled = false; }, HINT_TIME * 1000);
  }
  hintBtn.addEventListener('click', (e) => { e.preventDefault(); hint(); });

  // ---------------------------------------------------------------- per frame
  const tmp = new THREE.Vector3();
  function update(dt) {
    if (state.running) {
      state.elapsed += dt;   // dt is clamped, so backgrounded tabs don't count
      timerEl.textContent = fmtTime(state.elapsed);
    }
    fx.update(dt);
    for (const it of items) {
      if (it.anim >= 0) {
        it.anim += dt;
        const t = Math.min(1, it.anim / FOUND_ANIM);
        const rise = 1 - Math.pow(1 - t, 3);
        it.node.position.y = it.home.pos.y + rise * 0.45;
        it.node.rotation.y += dt * (4 + 8 * t);
        const s = t < 0.15 ? 1 + (t / 0.15) * 1.2 : t > 0.7 ? 2.2 * (1 - (t - 0.7) / 0.3) : 2.2;
        it.node.scale.copy(it.home.scale).multiplyScalar(Math.max(0.001, s));
        it.mat.color.setScalar(1 + 1.6 * Math.sin(Math.min(1, t * 1.4) * Math.PI));
        it.mat.opacity = t > 0.8 ? 1 - (t - 0.8) / 0.2 : 1;
        it.node.updateMatrixWorld(true);
        new THREE.Box3().setFromObject(it.node).getCenter(tmp);
        it.glow.position.copy(tmp);
        it.glow.scale.setScalar(0.25 + 0.35 * Math.sin(t * Math.PI));
        it.glow.material.opacity = Math.sin(t * Math.PI) * 0.9;
        it.glow.material.depthTest = false;
        if (t >= 1) {
          it.anim = -1;
          it.node.visible = false;
          fx.disposeSprite(it.glow);
          it.glow = null;
        }
      } else if (it.hint > 0) {
        it.hint = Math.max(0, it.hint - dt);
        const phase = (HINT_TIME - it.hint) * Math.PI * 2 * 1.25;
        const pulse = (0.5 - 0.5 * Math.cos(phase)) * Math.min(1, it.hint * 3);
        it.mat.color.setScalar(1 + 0.75 * pulse);
        it.glow.position.copy(it.center);
        it.glow.scale.setScalar(Math.max(0.12, it.radius * 5));
        it.glow.material.opacity = 0.35 * pulse;
        if (it.hint === 0) {
          it.mat.color.setScalar(1);
          fx.disposeSprite(it.glow);
          it.glow = null;
        }
      }
    }
  }
  hooks.update.push(update);

  // ---------------------------------------------------------------- flow
  function reset() {
    for (const it of items) {
      it.found = false;
      it.anim = -1;
      it.hint = 0;
      it.node.visible = true;
      it.node.position.copy(it.home.pos);
      it.node.rotation.copy(it.home.rot);
      it.node.scale.copy(it.home.scale);
      it.node.updateMatrixWorld(true);
      it.mat.color.setScalar(1);
      it.mat.opacity = 1;
      it.mat.transparent = false;
      it.mat.depthTest = true;
      for (const m of it.meshes) m.renderOrder = 0;
      if (it.glow) { fx.disposeSprite(it.glow); it.glow = null; }
      it.chip.classList.remove('found', 'pop');
    }
    Object.assign(state, { running: false, elapsed: 0, hints: 0, count: 0, won: false });
    hintBtn.disabled = false;
    ctx.resetPlayer();
    renderHud();
  }

  function start() {
    sound.unlock();
    reset();
    state.running = true;
    input.enabled = true;
    $('win').classList.add('hidden');
    $('start').classList.add('hidden');
    $('hud').classList.remove('hidden');
  }

  function showWin() {
    input.enabled = false;
    sound.win();
    const t = state.elapsed;
    const best = loadBest();
    const isBest = !best || t < best;
    if (isBest) saveBest(t);
    $('win-time').textContent = fmtTime(t);
    const hints = state.hints === 0 ? 'No hints used' : `${state.hints} hint${state.hints > 1 ? 's' : ''} used`;
    $('win-extra').textContent = isBest
      ? `${hints} · New best time! 🎉`
      : `${hints} · Best: ${fmtTime(best)}`;
    $('win').classList.remove('hidden');
  }

  $('again').addEventListener('click', start);
  renderHud();

  // debug / automated test hooks (only with ?debug in the URL)
  if (new URLSearchParams(location.search).has('debug')) {
    window.__hunt = { items, state, visible, screenPos, onTap, candidateAt, hint };
  }

  return { start, reset };
}
