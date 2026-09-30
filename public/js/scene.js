import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';

export const MAX_PIXEL_RATIO = 1.5;

const BG_COLOR = 0x04050b;
const CAMERA_Z = 10;

// Where each object sits, in normalized viewport units (-1..1), plus a depth
// offset. Sorted bottom to top so pitch rises with height, like the glide synth.
const LAYOUT = [
  [0.0, -0.8, 0.2],
  [-0.62, -0.4, -0.3],
  [0.62, -0.34, 0.1],
  [0.0, 0.02, -0.5],
  [-0.62, 0.4, 0.2],
  [0.62, 0.46, -0.2],
  [0.0, 0.84, 0.0],
];

let glowTexture;

/** Soft radial gradient used for halos, particles and trail points. */
export function getGlowTexture() {
  if (glowTexture) return glowTexture;
  const size = 128;
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = size;
  const ctx = canvas.getContext('2d');
  const g = ctx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
  g.addColorStop(0, 'rgba(255,255,255,1)');
  g.addColorStop(0.25, 'rgba(255,255,255,0.55)');
  g.addColorStop(0.6, 'rgba(255,255,255,0.12)');
  g.addColorStop(1, 'rgba(255,255,255,0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, size, size);
  glowTexture = new THREE.CanvasTexture(canvas);
  glowTexture.colorSpace = THREE.SRGBColorSpace;
  return glowTexture;
}

function makeStarfield(count = 260) {
  const positions = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) {
    const r = 18 + Math.random() * 14;
    const theta = Math.random() * Math.PI * 2;
    const phi = Math.acos(2 * Math.random() - 1);
    positions[i * 3] = r * Math.sin(phi) * Math.cos(theta);
    positions[i * 3 + 1] = r * Math.sin(phi) * Math.sin(theta);
    positions[i * 3 + 2] = r * Math.cos(phi) - 6;
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  const mat = new THREE.PointsMaterial({
    size: 0.35,
    map: getGlowTexture(),
    color: 0x6f7cff,
    transparent: true,
    opacity: 0.35,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  return new THREE.Points(geo, mat);
}

async function loadModels(manifestUrl) {
  const res = await fetch(manifestUrl);
  if (!res.ok) throw new Error(`Could not load ${manifestUrl}`);
  const manifest = await res.json();

  const draco = new DRACOLoader();
  draco.setDecoderPath('vendor/three/addons/libs/draco/');
  const loader = new GLTFLoader();
  loader.setDRACOLoader(draco);

  const gltfs = await Promise.all(manifest.map((m) => loader.loadAsync(m.file)));
  draco.dispose();
  return manifest.map((m, i) => ({ ...m, model: gltfs[i].scene }));
}

export async function createScene(canvas) {
  const renderer = new THREE.WebGLRenderer({
    canvas,
    antialias: false, // bloom softens edges anyway; MSAA is costly on phones
    powerPreference: 'high-performance',
    stencil: false,
  });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, MAX_PIXEL_RATIO));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.0;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(BG_COLOR);
  scene.fog = new THREE.FogExp2(BG_COLOR, 0.045);

  const camera = new THREE.PerspectiveCamera(45, 1, 0.1, 60);
  camera.position.set(0, 0, CAMERA_Z);

  // Everything that tilts with the phone lives in `world`.
  const world = new THREE.Group();
  scene.add(world);

  scene.add(new THREE.HemisphereLight(0xb8c4ff, 0x1a1030, 0.35));
  const key = new THREE.PointLight(0xffffff, 25, 30, 2);
  key.position.set(3, 4, 7);
  scene.add(key);

  const stars = makeStarfield();
  world.add(stars);

  const models = await loadModels('models/manifest.json');
  const objects = models.map((m, index) => {
    const root = new THREE.Group();
    root.name = m.name;
    world.add(root);

    const body = m.model;
    body.traverse((child) => {
      if (!child.isMesh) return;
      const mat = child.material.clone();
      // Normalize glow by perceived brightness so yellow doesn't outshine violet.
      const lum = mat.emissive.r * 0.2126 + mat.emissive.g * 0.7152 + mat.emissive.b * 0.0722;
      mat.userData.restEmissive = 0.42 / Math.max(lum, 0.2);
      mat.emissiveIntensity = mat.userData.restEmissive;
      child.material = mat;
      child.userData.objectIndex = index;
    });
    root.add(body);

    const color = new THREE.Color(m.color);
    const halo = new THREE.Sprite(new THREE.SpriteMaterial({
      map: getGlowTexture(),
      color,
      transparent: true,
      opacity: 0.2,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
    }));
    root.add(halo);

    return {
      index,
      name: m.name,
      color,
      root,
      body,
      halo,
      layout: LAYOUT[index % LAYOUT.length],
      baseScale: 1,
      phase: Math.random() * Math.PI * 2,
      spin: (0.15 + Math.random() * 0.2) * (Math.random() < 0.5 ? -1 : 1),
      hitTime: -Infinity,
    };
  });

  const composer = new EffectComposer(renderer);
  composer.addPass(new RenderPass(scene, camera));
  const bloom = new UnrealBloomPass(new THREE.Vector2(256, 256), 1.0, 0.4, 0.5);
  composer.addPass(bloom);
  composer.addPass(new OutputPass());

  const viewport = { halfW: 1, halfH: 1, width: 1, height: 1 };

  function layoutObjects() {
    const halfH = CAMERA_Z * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
    const halfW = halfH * camera.aspect;
    viewport.halfW = halfW;
    viewport.halfH = halfH;
    const scale = THREE.MathUtils.clamp(Math.min(halfW * 0.42, halfH * 0.28), 0.55, 1.5);
    for (const o of objects) {
      const [x, y, z] = o.layout;
      o.root.position.set(x * halfW * 0.72, y * halfH * 0.7, z);
      o.baseScale = scale;
    }
  }

  function resize() {
    const w = window.innerWidth;
    const h = window.innerHeight;
    viewport.width = w;
    viewport.height = h;
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h, false);
    composer.setPixelRatio(renderer.getPixelRatio());
    composer.setSize(w, h);
    layoutObjects();
  }

  function setPixelRatio(pr) {
    renderer.setPixelRatio(pr);
    resize();
  }

  /** Mark an object as struck: drives the pulse/squish/glow animation. */
  function strike(o) {
    o.hitTime = performance.now() / 1000;
  }

  function update(dt, t) {
    for (const o of objects) {
      // Idle float.
      const bob = Math.sin(t * 0.9 + o.phase) * 0.12;
      o.root.position.y += (bob - (o.root.userData.bob || 0));
      o.root.userData.bob = bob;
      o.body.rotation.y += o.spin * dt;
      o.body.rotation.x = Math.sin(t * 0.5 + o.phase) * 0.25;

      // Strike response: damped jelly wobble + pulse + glow.
      const a = t - o.hitTime;
      const k = a < 2 ? Math.exp(-a * 5) : 0;
      const wobble = k > 0 ? Math.sin(a * 24) * k : 0;
      const pulse = 1 + 0.22 * k;
      const s = o.baseScale * pulse;
      o.body.scale.set(s * (1 + 0.18 * wobble), s * (1 - 0.28 * wobble), s * (1 + 0.18 * wobble));

      o.body.traverse((child) => {
        if (child.isMesh) child.material.emissiveIntensity = child.material.userData.restEmissive + 2.2 * k;
      });
      o.halo.material.opacity = 0.2 + 0.5 * k;
      const hs = o.baseScale * (2.3 + 1.4 * k);
      o.halo.scale.set(hs, hs, 1);
    }
    stars.rotation.y += dt * 0.01;
  }

  function render() {
    composer.render();
  }

  resize();

  return {
    THREE,
    renderer,
    scene,
    camera,
    world,
    objects,
    viewport,
    resize,
    setPixelRatio,
    strike,
    update,
    render,
  };
}
