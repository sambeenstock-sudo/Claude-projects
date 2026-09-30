import { createScene, MAX_PIXEL_RATIO } from './scene.js';

const canvas = document.getElementById('scene');
const stage = await createScene(canvas);

window.addEventListener('resize', stage.resize);
window.addEventListener('orientationchange', () => setTimeout(stage.resize, 200));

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
window.glowtones = { stage };
