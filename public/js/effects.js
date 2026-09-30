import * as THREE from 'three';
import { getGlowTexture } from './scene.js';

const MAX_PARTICLES = 600;
const TRAIL_POINTS = 48;
const TRAIL_LIFE = 0.55; // seconds a trail segment stays visible
const TRAIL_WIDTH = 0.14;

/**
 * Particle bursts. One shared Points object; additive blending means fading
 * a particle's color to black also fades it out, so no custom shader needed.
 */
function createParticles(scene) {
  const positions = new Float32Array(MAX_PARTICLES * 3);
  const colors = new Float32Array(MAX_PARTICLES * 3);
  const velocities = new Float32Array(MAX_PARTICLES * 3);
  const base = new Float32Array(MAX_PARTICLES * 3);
  const life = new Float32Array(MAX_PARTICLES);
  const maxLife = new Float32Array(MAX_PARTICLES).fill(1);
  let cursor = 0;
  let alive = 0;

  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(positions, 3).setUsage(THREE.DynamicDrawUsage));
  geo.setAttribute('color', new THREE.BufferAttribute(colors, 3).setUsage(THREE.DynamicDrawUsage));
  const points = new THREE.Points(geo, new THREE.PointsMaterial({
    size: 0.22,
    map: getGlowTexture(),
    vertexColors: true,
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  }));
  points.frustumCulled = false;
  scene.add(points);

  const dir = new THREE.Vector3();

  function burst(origin, color, count = 36, spread = 1) {
    for (let n = 0; n < count; n++) {
      const i = cursor;
      cursor = (cursor + 1) % MAX_PARTICLES;
      if (life[i] <= 0) alive++;
      dir.randomDirection();
      const speed = (1.6 + Math.random() * 2.4) * spread;
      positions.set([origin.x + dir.x * 0.2, origin.y + dir.y * 0.2, origin.z + dir.z * 0.2], i * 3);
      velocities.set([dir.x * speed, dir.y * speed, dir.z * speed], i * 3);
      // Mostly the object's color, with a few white sparks.
      const white = Math.random() < 0.2 ? 1 : 0;
      base.set([
        (white ? 1 : color.r) * 1.2,
        (white ? 1 : color.g) * 1.2,
        (white ? 1 : color.b) * 1.2,
      ], i * 3);
      maxLife[i] = life[i] = 0.6 + Math.random() * 0.7;
    }
  }

  function update(dt) {
    if (alive === 0) return;
    const drag = Math.exp(-dt * 2.8);
    alive = 0;
    for (let i = 0; i < MAX_PARTICLES; i++) {
      if (life[i] <= 0) continue;
      life[i] -= dt;
      const j = i * 3;
      if (life[i] <= 0) {
        colors[j] = colors[j + 1] = colors[j + 2] = 0;
        continue;
      }
      alive++;
      velocities[j] *= drag;
      velocities[j + 1] = velocities[j + 1] * drag - dt * 0.6; // gentle fall
      velocities[j + 2] *= drag;
      positions[j] += velocities[j] * dt;
      positions[j + 1] += velocities[j + 1] * dt;
      positions[j + 2] += velocities[j + 2] * dt;
      const f = life[i] / maxLife[i];
      const fade = f * f;
      colors[j] = base[j] * fade;
      colors[j + 1] = base[j + 1] * fade;
      colors[j + 2] = base[j + 2] * fade;
    }
    geo.attributes.position.needsUpdate = true;
    geo.attributes.color.needsUpdate = true;
  }

  return { burst, update };
}

/** A glowing ribbon that follows one finger and fades from the tail. */
class Trail {
  constructor(scene) {
    this.points = []; // { p: Vector3, t: seconds, color: Color }
    this.active = false;

    const positions = new Float32Array(TRAIL_POINTS * 2 * 3);
    const colors = new Float32Array(TRAIL_POINTS * 2 * 3);
    const index = [];
    for (let i = 0; i < TRAIL_POINTS - 1; i++) {
      const a = i * 2;
      index.push(a, a + 1, a + 2, a + 1, a + 3, a + 2);
    }
    this.geo = new THREE.BufferGeometry();
    this.geo.setAttribute('position', new THREE.BufferAttribute(positions, 3).setUsage(THREE.DynamicDrawUsage));
    this.geo.setAttribute('color', new THREE.BufferAttribute(colors, 3).setUsage(THREE.DynamicDrawUsage));
    this.geo.setIndex(index);
    this.geo.setDrawRange(0, 0);

    this.mesh = new THREE.Mesh(this.geo, new THREE.MeshBasicMaterial({
      vertexColors: true,
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      side: THREE.DoubleSide,
    }));
    this.mesh.frustumCulled = false;

    this.head = new THREE.Sprite(new THREE.SpriteMaterial({
      map: getGlowTexture(),
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
    }));
    this.head.visible = false;

    scene.add(this.mesh, this.head);
  }

  begin(point, color, t) {
    this.points.length = 0;
    this.active = true;
    this.add(point, color, t);
  }

  add(point, color, t) {
    const last = this.points[this.points.length - 1];
    if (last && last.p.distanceToSquared(point) < 0.0025) {
      last.t = t; // finger resting: keep the head alive, don't pile up points
    } else {
      this.points.push({ p: point.clone(), t, color: color.clone() });
      if (this.points.length > TRAIL_POINTS) this.points.shift();
    }
    this.head.position.copy(point);
    this.head.material.color.copy(color).multiplyScalar(0.8);
  }

  end() {
    this.active = false;
  }

  /** Returns false once fully faded and idle, so the pool can reuse it. */
  update(t) {
    while (this.points.length && t - this.points[0].t > TRAIL_LIFE) this.points.shift();

    const n = this.points.length;
    const pos = this.geo.attributes.position.array;
    const col = this.geo.attributes.color.array;
    for (let i = 0; i < n; i++) {
      const cur = this.points[i].p;
      const prev = this.points[Math.max(0, i - 1)].p;
      const next = this.points[Math.min(n - 1, i + 1)].p;
      let tx = next.x - prev.x;
      let ty = next.y - prev.y;
      const len = Math.hypot(tx, ty) || 1;
      tx /= len;
      ty /= len;
      const age = 1 - (t - this.points[i].t) / TRAIL_LIFE;
      const along = n > 1 ? i / (n - 1) : 1; // 0 = tail, 1 = head
      const w = TRAIL_WIDTH * Math.max(age, 0) * (0.25 + 0.75 * along);
      const nx = -ty * w;
      const ny = tx * w;
      const j = i * 6;
      pos[j] = cur.x + nx; pos[j + 1] = cur.y + ny; pos[j + 2] = cur.z;
      pos[j + 3] = cur.x - nx; pos[j + 4] = cur.y - ny; pos[j + 5] = cur.z;
      const b = Math.max(age, 0) * along * 0.7;
      const c = this.points[i].color;
      col[j] = col[j + 3] = c.r * b;
      col[j + 1] = col[j + 4] = c.g * b;
      col[j + 2] = col[j + 5] = c.b * b;
    }
    this.geo.setDrawRange(0, Math.max(0, n - 1) * 6);
    this.geo.attributes.position.needsUpdate = true;
    this.geo.attributes.color.needsUpdate = true;

    this.head.visible = this.active;
    if (this.active) {
      const s = 0.6 + Math.sin(t * 12) * 0.05;
      this.head.scale.set(s, s, 1);
    }
    return this.active || n > 0;
  }
}

export function createEffects(scene) {
  const particles = createParticles(scene);
  const trails = [];

  /** Get an idle trail (or make one; at most a handful ever exist). */
  function acquireTrail() {
    const idle = trails.find((tr) => !tr.active && tr.points.length === 0);
    if (idle) return idle;
    const tr = new Trail(scene);
    trails.push(tr);
    return tr;
  }

  function update(dt, t) {
    particles.update(dt);
    for (const tr of trails) tr.update(t);
  }

  return { burst: particles.burst, acquireTrail, update };
}
