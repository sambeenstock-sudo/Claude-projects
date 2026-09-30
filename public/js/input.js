import * as THREE from 'three';

const TRAIL_Z = 2; // trails float in front of the objects
const DRAG_THRESHOLD = 12; // px before a tap on an object turns into a drag
const STRUM_COOLDOWN = 0.18; // s between re-triggers of one object while dragging

/**
 * Touch / mouse handling: tap objects to play them, drag anywhere to draw a
 * glowing trail and play the glide synth (dragging across objects strums them).
 */
export function createInput({ canvas, stage, audio, effects }) {
  const pointers = new Map();
  let glideOwner = null;
  const tmp = new THREE.Vector3();
  const trailColor = new THREE.Color();

  const now = () => performance.now() / 1000;
  const y01 = (clientY) => 1 - clientY / stage.viewport.height;
  const x01 = (clientX) => clientX / stage.viewport.width;

  function hitObject(o, velocity) {
    const t = now();
    if (t - (o.lastPlayed || 0) < 0.05) return; // debounce double events
    o.lastPlayed = t;
    audio.playNote(o.index, velocity);
    stage.strike(o);
    effects.burst(o.root.getWorldPosition(tmp), o.color, 40);
  }

  function colorForHeight(clientY) {
    // Low = cyan, high = pink; matches the pitch direction.
    return trailColor.setHSL(0.52 - y01(clientY) * 0.42, 0.9, 0.62);
  }

  function beginDrag(p, e) {
    p.mode = 'drag';
    p.trail = effects.acquireTrail();
    p.trail.begin(stage.screenToWorld(e.clientX, e.clientY, TRAIL_Z, tmp), colorForHeight(e.clientY), now());
    if (glideOwner !== null) audio.glideEnd();
    glideOwner = e.pointerId;
    audio.glideStart(y01(e.clientY), x01(e.clientX));
  }

  function onDown(e) {
    if (!audio.ready) return;
    e.preventDefault();
    try { canvas.setPointerCapture(e.pointerId); } catch { /* pointer already gone */ }
    const p = { x0: e.clientX, y0: e.clientY, mode: 'tap', trail: null, lastObj: null };
    pointers.set(e.pointerId, p);

    const o = stage.pick(e.clientX, e.clientY);
    if (o) {
      hitObject(o, 0.9);
      p.lastObj = o;
    } else {
      beginDrag(p, e);
    }
  }

  function onMove(e) {
    const p = pointers.get(e.pointerId);
    if (!p) return;
    e.preventDefault();

    if (p.mode === 'tap') {
      if (Math.hypot(e.clientX - p.x0, e.clientY - p.y0) < DRAG_THRESHOLD) return;
      beginDrag(p, e);
    }

    p.trail.add(stage.screenToWorld(e.clientX, e.clientY, TRAIL_Z, tmp), colorForHeight(e.clientY), now());
    if (glideOwner === e.pointerId) audio.glideMove(y01(e.clientY), x01(e.clientX));

    // Strum: crossing into an object plays it.
    const o = stage.pick(e.clientX, e.clientY);
    if (o && o !== p.lastObj && now() - (o.lastPlayed || 0) > STRUM_COOLDOWN) hitObject(o, 0.65);
    p.lastObj = o;
  }

  function onUp(e) {
    const p = pointers.get(e.pointerId);
    if (!p) return;
    pointers.delete(e.pointerId);
    if (p.trail) p.trail.end();
    if (glideOwner === e.pointerId) {
      audio.glideEnd();
      glideOwner = null;
    }
  }

  canvas.addEventListener('pointerdown', onDown);
  canvas.addEventListener('pointermove', onMove);
  canvas.addEventListener('pointerup', onUp);
  canvas.addEventListener('pointercancel', onUp);
  canvas.addEventListener('lostpointercapture', onUp);

  // Belt and braces against scrolling, pinch-zoom, double-tap zoom and the
  // long-press menu (touch-action: none in CSS covers most browsers).
  const block = (e) => { if (e.cancelable) e.preventDefault(); };
  document.addEventListener('touchmove', block, { passive: false });
  document.addEventListener('gesturestart', block);
  document.addEventListener('dblclick', block);
  canvas.addEventListener('contextmenu', block);

  // Silence the glide if the app is backgrounded mid-drag.
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) {
      for (const id of [...pointers.keys()]) onUp({ pointerId: id });
    }
  });
}

/**
 * Must be called synchronously inside a user gesture (the Start tap):
 * iOS 13+ only shows the motion permission prompt from a gesture.
 * Resolves true when orientation events are allowed.
 */
export function requestTiltPermission() {
  const DOE = window.DeviceOrientationEvent;
  if (!DOE) return Promise.resolve(false);
  if (typeof DOE.requestPermission === 'function') {
    return DOE.requestPermission().then((r) => r === 'granted').catch(() => false);
  }
  return Promise.resolve(true);
}

/**
 * Tilt the phone to slowly rotate the scene. Without a gyro (desktop), the
 * mouse position gives a gentle parallax instead.
 */
export function createTilt(world) {
  const target = { x: 0, y: 0 };
  let baseline = null;
  let hasGyro = false;

  function onOrientation(e) {
    if (e.beta == null || e.gamma == null) return;
    hasGyro = true;
    // Map device axes onto screen axes for the current screen rotation.
    const angle = (screen.orientation?.angle ?? window.orientation ?? 0) * Math.PI / 180;
    const cos = Math.cos(angle);
    const sin = Math.sin(angle);
    const tiltX = e.gamma * cos + e.beta * sin; // left/right
    const tiltY = e.beta * cos - e.gamma * sin; // toward/away
    // Treat however the phone is held at start as neutral, and let that
    // neutral point drift slowly so the scene never gets stuck at an angle.
    if (!baseline) baseline = { x: tiltX, y: tiltY };
    baseline.x += (tiltX - baseline.x) * 0.002;
    baseline.y += (tiltY - baseline.y) * 0.002;
    const clamp = (v) => Math.max(-1, Math.min(1, v));
    target.y = clamp((tiltX - baseline.x) / 35) * 0.55;
    target.x = clamp((tiltY - baseline.y) / 35) * 0.4;
  }

  function enable() {
    window.addEventListener('deviceorientation', onOrientation);
  }

  window.addEventListener('pointermove', (e) => {
    if (hasGyro || e.pointerType !== 'mouse') return;
    target.y = (e.clientX / window.innerWidth - 0.5) * 0.5;
    target.x = (e.clientY / window.innerHeight - 0.5) * 0.35;
  });

  function update(dt, t) {
    // Heavy smoothing = slow, floaty rotation; plus a faint idle sway.
    const k = 1 - Math.exp(-dt * 1.8);
    const swayY = Math.sin(t * 0.13) * 0.06;
    const swayX = Math.sin(t * 0.17 + 1) * 0.04;
    world.rotation.y += (target.y + swayY - world.rotation.y) * k;
    world.rotation.x += (target.x + swayX - world.rotation.x) * k;
  }

  return { enable, update };
}
