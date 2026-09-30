import * as THREE from 'three';

// ---------------------------------------------------------------- textures
function canvasTexture(size, draw) {
  const c = document.createElement('canvas');
  c.width = c.height = size;
  draw(c.getContext('2d'), size);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

const glowTexture = () => canvasTexture(128, (g, s) => {
  const r = g.createRadialGradient(s / 2, s / 2, 0, s / 2, s / 2, s / 2);
  r.addColorStop(0, 'rgba(255,245,215,1)');
  r.addColorStop(0.25, 'rgba(255,220,150,0.55)');
  r.addColorStop(1, 'rgba(255,200,120,0)');
  g.fillStyle = r;
  g.fillRect(0, 0, s, s);
});

const starTexture = () => canvasTexture(64, (g, s) => {
  const c = s / 2;
  const r = g.createRadialGradient(c, c, 0, c, c, c);
  r.addColorStop(0, 'rgba(255,255,255,1)');
  r.addColorStop(0.2, 'rgba(255,255,255,0.6)');
  r.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = r;
  g.fillRect(0, 0, s, s);
  // four-point twinkle
  g.globalCompositeOperation = 'lighter';
  g.fillStyle = 'rgba(255,255,255,0.9)';
  g.beginPath();
  g.moveTo(c, 0); g.lineTo(c + 3, c); g.lineTo(c, s); g.lineTo(c - 3, c); g.closePath();
  g.moveTo(0, c); g.lineTo(c, c - 3); g.lineTo(s, c); g.lineTo(c, c + 3); g.closePath();
  g.fill();
});

// ---------------------------------------------------------------- effects
export class Effects {
  constructor(scene) {
    this.scene = scene;
    this.glowTex = glowTexture();
    this.starTex = starTexture();
    this.bursts = [];
  }

  /** Additive glow sprite; caller positions/animates it. */
  glow(color = 0xffe2a0) {
    const mat = new THREE.SpriteMaterial({
      map: this.glowTex, color, transparent: true, opacity: 0,
      blending: THREE.AdditiveBlending, depthWrite: false,
    });
    const s = new THREE.Sprite(mat);
    s.renderOrder = 20;
    this.scene.add(s);
    return s;
  }

  disposeSprite(s) {
    this.scene.remove(s);
    s.material.dispose();
  }

  /** A burst of twinkling sparkles around `pos`. */
  burst(pos, count = 56) {
    const positions = new Float32Array(count * 3);
    const colors = new Float32Array(count * 3);
    const vel = [];
    const palette = [new THREE.Color(0xfff2c4), new THREE.Color(0xffd166), new THREE.Color(0xffffff), new THREE.Color(0xffb3c7)];
    for (let i = 0; i < count; i++) {
      positions.set([pos.x, pos.y, pos.z], i * 3);
      const c = palette[i % palette.length];
      colors.set([c.r, c.g, c.b], i * 3);
      const dir = new THREE.Vector3().randomDirection();
      dir.y = Math.abs(dir.y) * 0.9 + 0.3;
      vel.push(dir.multiplyScalar(0.35 + Math.random() * 0.75));
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
    const mat = new THREE.PointsMaterial({
      size: 0.05, map: this.starTex, vertexColors: true, transparent: true, opacity: 1,
      blending: THREE.AdditiveBlending, depthWrite: false, depthTest: false, sizeAttenuation: true,
    });
    const pts = new THREE.Points(geo, mat);
    pts.renderOrder = 30;
    pts.frustumCulled = false;
    this.scene.add(pts);
    this.bursts.push({ pts, vel, t: 0, life: 1.4 });
  }

  update(dt) {
    for (let i = this.bursts.length - 1; i >= 0; i--) {
      const b = this.bursts[i];
      b.t += dt;
      const p = b.pts.geometry.attributes.position;
      for (let k = 0; k < b.vel.length; k++) {
        const v = b.vel[k];
        v.multiplyScalar(1 - 2.2 * dt);     // drag
        v.y -= 0.25 * dt;                    // gentle gravity
        p.array[k * 3] += v.x * dt;
        p.array[k * 3 + 1] += v.y * dt;
        p.array[k * 3 + 2] += v.z * dt;
      }
      p.needsUpdate = true;
      const f = b.t / b.life;
      b.pts.material.opacity = f < 0.15 ? 1 : Math.max(0, 1 - (f - 0.15) / 0.85);
      b.pts.material.size = 0.05 * (0.7 + 0.5 * Math.abs(Math.sin(b.t * 18)));   // twinkle
      if (b.t >= b.life) {
        this.scene.remove(b.pts);
        b.pts.geometry.dispose();
        b.pts.material.dispose();
        this.bursts.splice(i, 1);
      }
    }
  }
}

// ---------------------------------------------------------------- sound
// Tiny WebAudio synth; must be unlocked from a user gesture (iOS).
export class Sound {
  constructor() { this.ctx = null; }

  unlock() {
    try {
      if (!this.ctx) {
        const AC = window.AudioContext || window.webkitAudioContext;
        if (!AC) return;
        this.ctx = new AC();
      }
      if (this.ctx.state === 'suspended') this.ctx.resume();
      // play a silent buffer: the classic iOS unlock
      const b = this.ctx.createBuffer(1, 1, 22050);
      const src = this.ctx.createBufferSource();
      src.buffer = b;
      src.connect(this.ctx.destination);
      src.start(0);
    } catch { /* audio is optional */ }
  }

  tone(freq, start, dur, gain = 0.12, type = 'sine') {
    const c = this.ctx;
    const o = c.createOscillator();
    const g = c.createGain();
    o.type = type;
    o.frequency.value = freq;
    g.gain.setValueAtTime(0, start);
    g.gain.linearRampToValueAtTime(gain, start + 0.012);
    g.gain.exponentialRampToValueAtTime(0.0001, start + dur);
    o.connect(g).connect(c.destination);
    o.start(start);
    o.stop(start + dur + 0.05);
  }

  play(notes, step, dur, gain, type) {
    if (!this.ctx || this.ctx.state !== 'running') return;
    const t = this.ctx.currentTime + 0.01;
    notes.forEach((f, i) => this.tone(f, t + i * step, dur, gain, type));
  }

  found() { this.play([1046.5, 1318.5, 1568, 2093], 0.07, 0.5, 0.1); }
  hint() { this.play([659.3, 880], 0.12, 0.6, 0.06, 'triangle'); }
  win() { this.play([523.3, 659.3, 784, 1046.5, 1318.5, 1568, 2093], 0.09, 0.9, 0.09); }
}
