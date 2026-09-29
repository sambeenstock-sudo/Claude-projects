// Renders the home-screen icons with headless Chromium.
// Usage: node tools/make-icons.js   (needs Playwright; a global install works)
const path = require('node:path');
const fs = require('node:fs');

function loadPlaywright() {
  try {
    return require('playwright');
  } catch (e) {
    const { execSync } = require('node:child_process');
    const root = execSync('npm root -g').toString().trim();
    return require(path.join(root, 'playwright'));
  }
}

const ICON = (size) => `
<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 512 512">
  <defs>
    <pattern id="d" width="26" height="26" patternUnits="userSpaceOnUse"><circle cx="13" cy="13" r="7" fill="#ffd21f" opacity=".45"/></pattern>
  </defs>
  <rect width="512" height="512" fill="#e4222b"/>
  <rect width="512" height="512" fill="url(#d)"/>
  <g transform="translate(256 262)">
    <polygon points="0,-220 46,-96 170,-160 118,-40 226,0 118,40 170,160 46,96 0,220 -46,96 -170,160 -118,40 -226,0 -118,-40 -170,-160 -46,-96"
      fill="#ffd21f" stroke="#16120f" stroke-width="16" stroke-linejoin="round"/>
    <path d="M-150 -30 Q0 -95 150 -30 L136 44 Q70 20 0 58 Q-70 20 -136 44 Z" fill="#16120f"/>
    <path d="M-104 -20 L-36 -10 L-42 18 L-98 10 Z M104 -20 L36 -10 L42 18 L98 10 Z" fill="#fffdf7"/>
  </g>
  <rect x="8" y="8" width="496" height="496" fill="none" stroke="#16120f" stroke-width="16"/>
</svg>`;

(async () => {
  const { chromium } = loadPlaywright();
  const browser = await chromium.launch();
  const page = await browser.newPage();
  const out = path.join(__dirname, '..', 'icons');
  fs.mkdirSync(out, { recursive: true });
  for (const [name, size] of [['icon-192.png', 192], ['icon-512.png', 512], ['apple-touch-icon.png', 180]]) {
    await page.setViewportSize({ width: size, height: size });
    await page.setContent('<html><body style="margin:0">' + ICON(size) + '</body></html>');
    await page.screenshot({ path: path.join(out, name), clip: { x: 0, y: 0, width: size, height: size } });
    console.log('wrote icons/' + name);
  }
  fs.writeFileSync(path.join(out, 'icon.svg'), ICON(512).trim() + '\n');
  await browser.close();
})();
