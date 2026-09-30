// Browser smoke test: plays a career through the real UI at iPhone size and
// fails on any console error. Screenshots land in tools/shots/ when --shots.
// Usage: node tools/smoke.js [--shots]
const path = require('node:path');
const fs = require('node:fs');
const http = require('node:http');

function loadPlaywright() {
  try {
    return require('playwright');
  } catch (e) {
    const { execSync } = require('node:child_process');
    return require(path.join(execSync('npm root -g').toString().trim(), 'playwright'));
  }
}

const root = path.join(__dirname, '..');
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.png': 'image/png', '.svg': 'image/svg+xml', '.webmanifest': 'application/manifest+json' };
const server = http.createServer((req, res) => {
  const p = path.join(root, decodeURIComponent(req.url.split('?')[0]).replace(/\/$/, '/index.html'));
  if (!p.startsWith(root) || !fs.existsSync(p)) {
    res.writeHead(404);
    return res.end();
  }
  res.writeHead(200, { 'content-type': TYPES[path.extname(p)] || 'application/octet-stream' });
  fs.createReadStream(p).pipe(res);
});

(async () => {
  await new Promise((r) => server.listen(0, r));
  const url = 'http://localhost:' + server.address().port + '/';
  const shots = process.argv.includes('--shots');
  const shotDir = path.join(__dirname, 'shots');
  if (shots) fs.mkdirSync(shotDir, { recursive: true });
  const { chromium, devices } = loadPlaywright();
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ ...devices['iPhone 13'], serviceWorkers: 'block' });
  // Fonts come from Google; the test must not depend on the network.
  await ctx.route(/fonts\.(googleapis|gstatic)\.com/, (r) => r.abort());
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push('pageerror: ' + e.message));
  page.on('console', (m) => {
    if (m.type() === 'error' && !/fonts\.g|ERR_FAILED|net::/.test(m.text())) errors.push('console: ' + m.text());
  });
  const shot = async (name) => shots && page.screenshot({ path: path.join(shotDir, name + '.png'), fullPage: true });
  // Headless Chromium sometimes never reports heavy SVG pages as "stable".
  // If the target really is the topmost element at its center, click it anyway;
  // anything genuinely covered or missing still fails the test.
  const click = async (sel) => {
    try {
      await page.click(sel, { timeout: 8000 });
    } catch (e) {
      const onTop = await page.evaluate((s2) => {
        const el = document.querySelector(s2);
        if (!el) return false;
        el.scrollIntoView({ block: 'center' });
        const b = el.getBoundingClientRect();
        const hit = document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2);
        return !!hit && (hit === el || el.contains(hit));
      }, sel);
      if (!onTop) {
        await page.screenshot({ path: path.join(__dirname, 'shots', 'failure.png') }).catch(() => {});
        console.error('click failed on ' + sel + ': element missing or covered');
        throw e;
      }
      await page.click(sel, { force: true });
    }
    await page.waitForTimeout(60);
  };

  await page.goto(url);
  await shot('01-title');
  await click('[data-action="new"]');
  await page.fill('#in-hero', 'Test <b>Hero</b>');
  await click('[data-action="power"]:nth-of-type(2)');
  await click('[data-action="job"]:nth-of-type(2)');
  await shot('02-setup');
  await click('[data-action="start"]');
  await shot('03-turn');

  let turns = 0;
  let pressed = false;
  let sawResult = false;
  let perks = 0;
  const games = {};
  while (turns < 60) {
    // Playable issues: make moves until the game is done, then see the result.
    if (await page.$('[data-action="gamedone"]')) {
      await click('[data-action="gamedone"]');
      continue;
    }
    if (await page.$('[data-action="gm"]:not([disabled])') || await page.$('[data-action="gamego"]')) {
      const kind = await page.evaluate(() => document.querySelector('.banner').textContent);
      if (!games[kind]) await shot('04g-' + kind.replace(/[^A-Z]/g, '').toLowerCase());
      games[kind] = (games[kind] || 0) + 1;
      const go = await page.$('[data-action="gamego"]:not([disabled])');
      if (go) await click('[data-action="gamego"]:not([disabled])');
      else await click('[data-action="gm"]:not([disabled]):not(.on)');
      continue;
    }
    if (await page.$('[data-action="final"]')) break;
    if (await page.$('[data-action="pickperk"]')) {
      if (!perks) await shot('05b-perk');
      await click('[data-action="pickperk"]');
      perks++;
      continue;
    }
    if (await page.$('[data-action="perks"]')) {
      await click('[data-action="perks"]');
      continue;
    }
    if (await page.$('[data-action="press"]')) {
      await click('[data-action="press"]');
      if (!pressed) await shot('05-press');
      for (let i = 0; i < 3; i++) await click('[data-action="answer"]');
      await click('[data-action="pressdone"]');
      if (await page.$('[data-action="pickperk"]')) continue;
      pressed = true;
      turns++;
      continue;
    }
    if (await page.$('[data-action="next"]')) {
      if (!sawResult) {
        await shot('04-result');
        sawResult = true;
      }
      await click('[data-action="next"]');
      turns++;
      continue;
    }
    const choices = await page.$$('[data-action="choose"]');
    // Prefer playable choices so the smoke test covers the mini-games.
    const play = await page.$('.choice.play');
    await (play || choices[turns % choices.length]).click();
    await page.waitForTimeout(40);
  }
  // Hero name must be escaped, never rendered as HTML.
  if (await page.$('#app b:text("Hero")')) errors.push('hero name rendered as HTML');

  await click('[data-action="card"]');
  await click('[data-action="flip"]');
  await page.waitForTimeout(700);
  await shot('06-card-back');
  await click('[data-action="play"]');
  await click('[data-action="longbox"]');
  await shot('07-longbox');
  await click('[data-action="play"]');
  await click('[data-action="map"]');
  await shot('07c-map');
  await click('[data-action="play"]');
  await click('[data-action="hq"]');
  await shot('07b-hq');
  const buy = await page.$('[data-action="buyhq"]:not([disabled])');
  if (buy) await click('[data-action="buyhq"]:not([disabled])');
  await click('[data-action="play"]');

  // Retcon if possible, then retire through the menu.
  if (await page.$('[data-action="choose"]')) {
    await click('[data-action="choose"]');
    const rc = await page.$('[data-action="retcon"]:not([disabled])');
    if (rc) await click('[data-action="retcon"]');
  }
  if (!(await page.$('[data-action="final"]'))) {
    await click('[data-action="menu"]');
    await click('[data-action="retirearm"]');
    await click('[data-action="retire"]');
  } else await click('[data-action="final"]');
  await page.waitForTimeout(300);
  await shot('08-final');
  await click('[data-action="share"]');
  await page.waitForTimeout(1500);
  const img = await page.$('.sheet img');
  if (!img) errors.push('share image sheet did not appear');
  await shot('09-share');
  await click('[data-action="closesheet"]');
  await click('[data-action="title"]');
  await click('[data-action="hall"]');
  await shot('10-hall');
  await click('[data-action="hallview"]');
  await click('[data-action="hall"]');
  await click('[data-action="title"]');
  await click('[data-action="daily"]');
  await click('[data-action="start"]');
  await click('[data-action="menu"]');
  await click('[data-action="savequit"]');
  if (!(await page.$('[data-action="continue"]'))) errors.push('no continue button after save & quit');
  await page.reload();
  await click('[data-action="continue"]');
  if (!(await page.$('.scene'))) errors.push('continue did not restore the turn');

  await browser.close();
  server.close();
  console.log('played ' + turns + ' turns' + (pressed ? ', a press conference' : '') + (perks ? ', ' + perks + ' perk picks' : '') + ', games: ' + JSON.stringify(games));
  if (!Object.keys(games).length) errors.push('no playable issue came up');
  if (errors.length) {
    console.error(errors.join('\n'));
    process.exit(1);
  }
  console.log('smoke test passed');
})().catch((e) => {
  console.error(e);
  server.close();
  process.exit(1);
});
