import { createScene, MAX_PIXEL_RATIO } from './scene.js';
import { createAudio } from './audio.js';

const THEME_COLORS = { marimba: '#ffc36b', pad: '#b39bff', bells: '#a0edff' };

const canvas = document.getElementById('scene');
const intro = document.getElementById('intro');
const startBtn = document.getElementById('start');
const themeBtn = document.getElementById('theme');
const themeLabel = document.getElementById('theme-label');

const audio = createAudio();
let stage;
try {
  stage = await createScene(canvas);
} catch (err) {
  startBtn.textContent = 'Could not load';
  throw err;
}
startBtn.disabled = false;
startBtn.textContent = 'Start';

window.addEventListener('resize', stage.resize);
window.addEventListener('orientationchange', () => setTimeout(stage.resize, 200));

// ---------------------------------------------------------------------------
// Start + theme UI
// ---------------------------------------------------------------------------

function showTheme(theme) {
  themeLabel.textContent = theme.label;
  themeBtn.style.setProperty('--theme-color', THEME_COLORS[theme.id]);
}

/** A little rising arpeggio so a theme change (or start) is audible. */
function flourish(indices = [0, 2, 4, 6]) {
  indices.forEach((i, n) => setTimeout(() => {
    audio.playNote(i, 0.6);
    stage.strike(stage.objects[i]);
  }, n * 110));
}

startBtn.addEventListener('click', async () => {
  startBtn.disabled = true;
  await audio.start();
  intro.classList.add('hidden');
  themeBtn.hidden = false;
  showTheme(audio.theme);
  flourish();
});

themeBtn.addEventListener('click', () => {
  showTheme(audio.cycleTheme());
  flourish([0, 3, 6]);
});

// ---------------------------------------------------------------------------
// Render loop
// ---------------------------------------------------------------------------

// Adaptive resolution: if frames are consistently slow, drop the pixel ratio.
let pixelRatio = Math.min(window.devicePixelRatio, MAX_PIXEL_RATIO);
let slowFrames = 0;
let sampledFrames = 0;

function adaptResolution(dt) {
  sampledFrames++;
  if (dt > 1 / 45) slowFrames++;
  if (sampledFrames < 120) return;
  if (slowFrames > 60 && pixelRatio > 0.75) {
    pixelRatio = Math.max(0.75, pixelRatio - 0.25);
    stage.setPixelRatio(pixelRatio);
  }
  sampledFrames = slowFrames = 0;
}

let last = performance.now();
function frame(now) {
  const dt = Math.min((now - last) / 1000, 0.1);
  last = now;
  const t = now / 1000;
  stage.update(dt, t);
  stage.render();
  adaptResolution(dt);
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);

// Handy for debugging from the console.
window.glowtones = { stage, audio };
