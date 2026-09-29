// UI: renders the run object into comic-page screens and routes taps.
// All engine text passes through esc() because hero names are user input.
(function (HC) {
  'use strict';

  const E = HC.engine;
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const fmt = (n) => Math.round(n).toLocaleString('en-US');
  const app = () => document.getElementById('app');

  const ui = {
    screen: 'title', meta: null, run: null, setup: null, pick: null, daily: false,
    press: null, pressResult: null, final: null, hallRec: null, sheet: null, turnAnim: false, eraseArmed: false,
  };

  function buzz(p) {
    try { if (navigator.vibrate) navigator.vibrate(p); } catch (e) { /* not supported on iOS */ }
  }
  function saveRun() { if (ui.run && !ui.run.over) HC.meta.saveRun(ui.run); }
  function motionOff() { return !ui.meta.settings.motion; }

  // ---------------------------------------------------------------- title
  function titleScreen() {
    const m = ui.meta;
    const saved = ui.run && !ui.run.over ? ui.run : null;
    const last = m.heroes.find((h) => !h.daily);
    const costume = saved ? saved.hero.costume : last ? last.costume : E.rollCostume(HC.rngFromString('title'));
    const initial = saved ? saved.hero.heroName : last ? last.heroName : 'C';
    const today = HC.meta.todayKey();
    const dailyBest = m.daily[today];
    let note = 'Every choice has a price. Every hero gets a final issue.';
    if (m.worldYear && last) note = 'The year is ' + (m.worldYear + 1) + '. ' + (last.cityName || 'The city') + ' remembers ' + last.heroName + '.';
    return (
      '<section class="screen">' +
      '<header class="panel title-cover ht-red">' +
      '<div class="issue-line"><b>No. ' + (m.runs + 1) + '</b> Direct Edition · ' + (m.worldYear ? m.worldYear + 1 : 'Since 1958') + '</div>' +
      '<h1 class="logo">CAPES &amp;<span>CONSEQUENCES</span></h1>' +
      '<div class="caption">' + esc(note) + '</div>' +
      '<div class="title-hero">' + HC.art.hero(costume, { initial }) + '</div>' +
      '</header>' +
      '<div class="menu">' +
      (saved ? '<button class="btn yellow" data-action="continue">CONTINUE<span class="sub">' + esc(saved.hero.heroName) + ' · Issue #' + (saved.issue + 1) + ' · Age ' + saved.age + '</span></button>' : '') +
      '<button class="btn" data-action="new">NEW HERO<span class="sub">' + (m.heroes.length ? 'The world remembers your last hero' : 'Origin to final issue') + '</span></button>' +
      '<button class="btn cyan" data-action="daily">DAILY ISSUE<span class="sub">' + today + (dailyBest ? ' · Best ' + fmt(dailyBest) : ' · Same seed for everyone') + '</span></button>' +
      '<button class="btn white" data-action="hall">HALL OF FAME<span class="sub">' + m.heroes.length + ' hero' + (m.heroes.length === 1 ? '' : 'es') + ' on the shelf</span></button>' +
      '</div>' +
      '<div class="foot-row">' +
      '<span class="retcon-badge">Retcons <b>' + m.retcons + '</b></span>' +
      '<span class="row" style="display:flex;gap:8px"><button class="chip-btn" data-action="howto">How to play</button><button class="chip-btn" data-action="settings">Settings</button></span>' +
      '</div>' +
      '</section>'
    );
  }

  // ---------------------------------------------------------------- setup
  function newSeed() {
    const words = ['NOVA', 'IRON', 'COMET', 'VOLT', 'TIDE', 'ECHO', 'BLAZE', 'ORBIT', 'RAVEN', 'ATLAS', 'FLUX', 'EMBER'];
    const r = HC.rngFromString(String(Date.now()) + Math.random());
    return r.pick(words) + '-' + r.int(100, 999);
  }

  function beginSetup(seed, daily) {
    ui.daily = !!daily;
    ui.setup = E.rollSetup(seed);
    ui.pick = {
      name: ui.setup.name,
      heroName: ui.setup.powers[0].heroName,
      powerId: ui.setup.powers[0].id,
      originId: ui.setup.origins[0].id,
      heroEdited: false,
    };
    ui.screen = 'setup';
  }

  function setupScreen() {
    const s = ui.setup;
    const p = ui.pick;
    const world = ui.daily ? { startYear: s.startYear, cityName: s.cityName } : HC.meta.worldFor(ui.meta, s);
    const year = world.startYear || s.startYear;
    const city = world.cityName || s.cityName;
    const era = HC.eraOf(year);
    const lg = world.legacy || {};
    const legacyBits = [];
    if (lg.statue) legacyBits.push('A statue of <b>' + esc(lg.statue.heroName) + '</b> stands in Liberty Park.');
    if (lg.mentor) legacyBits.push('<b>' + esc(lg.mentor.heroName) + '</b> is retired, and might take a student.');
    if (lg.fallen) legacyBits.push('The name <b>' + esc(lg.fallen.heroName) + '</b> left someone very angry.');
    if (lg.returning && lg.returning.length) legacyBits.push(lg.returning.map((r) => '<b>' + esc(r.name) + '</b>').join(', ') + (lg.returning.length > 1 ? ' are' : ' is') + ' still out there.');
    const statTxt = (o) => 'PWR ' + o.power + ' · WIT ' + o.wits + ' · CHA ' + o.charm + (o.cash > 20 ? ' · $' + o.cash + 'k' : '');
    return (
      '<section class="screen">' +
      '<div class="back-row"><h2 class="banner">' + (ui.daily ? 'DAILY ISSUE' : 'ORIGIN STORY') + '</h2><button class="chip-btn" data-action="title">Back</button></div>' +
      '<div class="caption">' + esc(city) + ', ' + year + ' · ' + esc(era.label) + '</div>' +
      '<div class="setup-top">' +
      '<div>' + HC.art.hero(s.costume, { initial: p.heroName, label: 'Your costume' }) + '</div>' +
      '<div style="display:grid;gap:8px;min-width:0">' +
      '<label class="field"><span class="label">Hero name</span><input id="in-hero" maxlength="24" autocomplete="off" value="' + esc(p.heroName) + '"></label>' +
      '<label class="field"><span class="label">Secret identity</span><input id="in-name" maxlength="32" autocomplete="off" value="' + esc(p.name) + '"></label>' +
      '<button class="chip-btn" data-action="costume" style="justify-self:start">New costume</button>' +
      '</div></div>' +
      '<span class="label">Power</span><div class="options">' +
      s.powers.map((pw) => '<button class="option" data-action="power" data-id="' + pw.id + '" aria-pressed="' + (pw.id === p.powerId) + '"><strong><span class="power-swatch" style="background:' + pw.color + '"></span>' + esc(pw.label) + '</strong><small>Suggested name: ' + esc(pw.heroName) + '</small></button>').join('') +
      '</div>' +
      '<span class="label">Origin</span><div class="options">' +
      s.origins.map((o) => '<button class="option" data-action="origin" data-id="' + o.id + '" aria-pressed="' + (o.id === p.originId) + '"><strong>' + esc(o.label) + '</strong><small>' + esc(o.blurb) + '</small><span class="stats">' + statTxt(o) + '</span></button>').join('') +
      '</div>' +
      (legacyBits.length ? '<div class="panel legacy-box ht-paper"><span class="label">What the world remembers</span><ul>' + legacyBits.map((b) => '<li>' + b + '</li>').join('') + '</ul></div>' : '') +
      (ui.daily
        ? '<p class="muted">Everyone gets the same city, powers and dice today. Retcons are off.</p>'
        : '<div class="seed-row"><label class="field"><span class="label">Seed (share it with a friend)</span><input id="in-seed" maxlength="24" autocomplete="off" autocapitalize="characters" value="' + esc(s.seed) + '"></label><button class="chip-btn" data-action="reseed">Apply</button><button class="chip-btn" data-action="randseed">Random</button></div>') +
      '<button class="btn block" data-action="start">SUIT UP!</button>' +
      '</section>'
    );
  }

  function startRun() {
    const s = ui.setup;
    const world = ui.daily ? { daily: true } : HC.meta.worldFor(ui.meta, s);
    ui.run = E.createRun(s, ui.pick, world);
    HC.meta.saveRun(ui.run);
    ui.screen = 'play';
    ui.turnAnim = true;
  }

  // ---------------------------------------------------------------- play
  function meter(label, val, color, opts) {
    opts = opts || {};
    const cap = opts.cap != null ? '<span class="cap" style="width:' + (100 - opts.cap) + '%"></span>' : '';
    return '<div class="meter' + (opts.hot ? ' hot' : '') + '"><span>' + label + '<b>' + Math.round(val) + '</b></span><div class="bar"><i style="width:' + Math.max(0, Math.min(100, val)) + '%;background:' + color + '"></i>' + cap + '</div></div>';
  }

  function hud(run) {
    const era = HC.eraOf(run.year);
    return (
      '<header class="hud"><span class="pill">Issue #' + (run.issue + 1) + ' · ' + run.year + '</span>' +
      '<span class="pill era">' + esc(era.label) + '</span>' +
      '<span class="pill cash' + (run.cash < 0 ? ' neg' : '') + '">' + (run.cash < 0 ? '−' : '') + '$' + Math.abs(run.cash) + 'k</span>' +
      '<span class="pill age">Age ' + run.age + '</span></header>' +
      '<div class="meters">' +
      meter('City', run.appr.city, 'var(--cyan)') +
      meter('Press', run.appr.media, 'var(--magenta)') +
      meter('Gov', run.appr.gov, 'var(--good)') +
      meter('Body', run.body, 'var(--red)', { cap: E.maxBody(run), hot: run.body < 30 }) +
      meter('Stress', run.burnout, 'var(--villain)', { hot: run.burnout >= 70 }) +
      meter(run.flags.unmasked ? 'Unmasked' : 'ID risk', run.exposure, 'var(--ink)', { hot: run.exposure >= 80 && !run.flags.unmasked }) +
      '</div>'
    );
  }

  function sceneHtml(run, cur, anim) {
    const who = cur.villain ? HC.art.villain(cur.villain, { label: cur.villain.name, noBg: true }) : cur.art === 'hero' ? HC.art.hero(run.hero.costume, { initial: run.hero.heroName, label: run.hero.heroName, noBg: true }) : '';
    const issue = run.issues[run.issue];
    return (
      '<article class="panel scene ht-' + cur.scene + (anim ? ' turn-in' : '') + '">' +
      HC.art.scene(cur.art, run, cur) +
      '<div class="caption">' + esc(cur.caption) + '</div>' +
      '<div class="title-tab">' + esc(cur.title) + '</div>' +
      (who ? '<div class="who">' + who + '</div>' : '') +
      (cur.say ? '<div class="balloon' + (who ? ' left' : '') + '">' + esc(cur.say) + '</div>' : '') +
      (cur.sfx ? '<div class="sfx">' + esc(cur.sfx) + '</div>' : '') +
      (issue && issue.stamp && anim ? '<div class="stamp pop-in">' + esc(issue.stamp) + '</div>' : '') +
      '</article>'
    );
  }

  const DELTA_LABEL = { city: 'CITY', media: 'PRESS', gov: 'GOV', body: 'BODY', burnout: 'STRESS', cash: '$K', exposure: 'ID', power: 'POWER', wits: 'WITS', charm: 'CHARM', bond: 'BOND', saves: 'SAVED', casualties: 'LOST' };
  const INVERTED = { burnout: 1, exposure: 1, casualties: 1 };
  function deltaChips(d) {
    return Object.entries(d)
      .filter(([k, v]) => v && DELTA_LABEL[k])
      .map(([k, v]) => {
        const good = INVERTED[k] ? v < 0 : v > 0;
        const cls = k === 'casualties' ? 'bad' : k === 'saves' ? 'good' : good ? 'good' : 'bad';
        const txt = k === 'saves' || k === 'casualties' ? fmt(v) + ' ' + DELTA_LABEL[k] : (v > 0 ? '+' : '−') + Math.abs(v) + ' ' + DELTA_LABEL[k];
        return '<span class="tag ' + cls + '">' + txt + '</span>';
      })
      .join('');
  }

  function playScreen() {
    const run = ui.run;
    if (!run.over && !run.current) E.startTurn(run);
    const res = run.result;
    const cur = run.current || (res && ui.lastCur) || null;
    if (run.current) ui.lastCur = run.current;
    document.body.dataset.era = HC.eraOf(run.year).id;
    const anim = ui.turnAnim && !motionOff();
    ui.turnAnim = false;
    let body = '';
    if (res) {
      const outcome = res.outcome === 'ok' ? '<span class="outcome ok">SUCCESS!</span>' : res.outcome === 'fail' ? '<span class="outcome fail">IT GOES WRONG!</span>' : '';
      body =
        '<div class="panel narration pop-in">' +
        '<div class="picked">▸ ' + esc(res.choice) + '</div>' + outcome +
        '<p>' + esc(res.text) + '</p>' +
        (res.notes.length ? '<div class="notes">' + res.notes.map((n) => '<span>' + esc(n) + '</span>').join('') + '</div>' : '') +
        '</div>' +
        '<div class="deltas">' + deltaChips(res.deltas) + '</div>' +
        (run.over
          ? '<button class="btn block purple" data-action="final">THE FINAL ISSUE ▸</button>'
          : run.pendingPress
            ? '<button class="btn block cyan" data-action="press">PRESS CONFERENCE ▸</button>'
            : '<button class="btn block" data-action="next">NEXT ISSUE ▸</button>');
    } else if (cur) {
      body =
        '<div class="panel narration"><p>' + esc(cur.text) + '</p></div>' +
        '<div class="choices">' +
        cur.choices.map((c) =>
          '<button class="choice' + (c.shaky ? ' shaky' : '') + '" data-action="choose" data-i="' + c.i + '"><span>' + esc(c.label) + '</span>' +
          (c.tags.length ? '<span class="tags">' + c.tags.map((t) => '<span class="tag ' + (t.risk ? 'risk' : t.good ? 'good' : 'bad') + '">' + esc(t.text) + '</span>').join('') + '</span>' : '') +
          '</button>').join('') +
        '</div>';
    }
    const canRetcon = E.canRetcon(run, ui.meta);
    return (
      '<section class="screen">' + hud(run) + (cur ? sceneHtml(run, cur, anim) : '') + body +
      '<nav class="toolbar">' +
      '<button class="tool" data-action="card">CARD<small>Stats</small></button>' +
      '<button class="tool" data-action="longbox">LONG BOX<small>' + Object.keys(run.issues).length + ' key issues</small></button>' +
      '<button class="tool retcon" data-action="retcon"' + (canRetcon ? '' : ' disabled') + '>RETCON<small>' + (run.daily ? 'Off today' : run.retconUsed ? 'Used' : ui.meta.retcons + ' left') + '</small></button>' +
      '<button class="tool" data-action="menu">MENU<small>Retire · Save</small></button>' +
      '</nav></section>'
    );
  }

  function choose(i) {
    const run = ui.run;
    if (!run.current || run.result) return;
    ui.lastCur = run.current;
    const res = E.choose(run, i);
    saveRun();
    render();
    window.scrollTo(0, 0);
    celebrate(res);
  }

  function celebrate(res) {
    if (!res) return;
    const hurt = res.bursts.some((b) => b.kind === 'injury' || b.kind === 'bad');
    if (hurt) {
      buzz([60, 40, 90]);
      if (!motionOff()) {
        const s = app().querySelector('.screen');
        if (s) { s.classList.remove('shake'); void s.offsetWidth; s.classList.add('shake'); }
      }
    } else if (res.bursts.length) buzz(30);
    showBursts(res.bursts);
  }

  function showBursts(list) {
    if (!list || !list.length || motionOff()) return;
    let layer = document.querySelector('.bursts');
    if (!layer) {
      layer = document.createElement('div');
      layer.className = 'bursts';
      document.body.appendChild(layer);
    }
    list.slice(0, 3).forEach((b, i) => {
      setTimeout(() => {
        layer.innerHTML = '<div class="burst-wrap"><div class="burst ' + esc(b.kind || '') + '">' + esc(b.text) + '</div></div>';
      }, i * 900);
    });
    clearTimeout(ui.burstTimer);
    ui.burstTimer = setTimeout(() => (layer.innerHTML = ''), Math.min(3, list.length) * 900 + 800);
  }

  function nextIssue() {
    E.next(ui.run);
    ui.turnAnim = true;
    E.startTurn(ui.run);
    saveRun();
    render();
    window.scrollTo(0, 0);
  }

  function doRetcon() {
    const run = ui.run;
    if (!E.canRetcon(run, ui.meta)) return;
    ui.run = E.retcon(run);
    ui.meta.retcons--;
    HC.meta.saveMeta(ui.meta);
    saveRun();
    ui.turnAnim = true;
    render();
    showBursts([{ text: 'RETCONNED!', kind: 'rival' }]);
    buzz(40);
  }

  // ---------------------------------------------------------------- press
  const PRESS_SECONDS = 7;
  function startPress() {
    const run = ui.run;
    const layer = document.querySelector('.bursts');
    if (layer) layer.innerHTML = '';
    clearTimeout(ui.burstTimer);
    ui.press = { qs: HC.press.generate(run, run.pendingPress.topic), i: 0, answers: [], started: performance.now() };
    ui.pressResult = null;
    ui.screen = 'press';
    render();
    tickPress();
  }
  function tickPress() {
    cancelAnimationFrame(ui.pressRaf);
    const step = () => {
      if (ui.screen !== 'press' || !ui.press || ui.pressResult) return;
      const t = (performance.now() - ui.press.started) / 1000;
      const bar = document.getElementById('press-timer');
      if (bar) bar.style.transform = 'scaleX(' + Math.max(0, 1 - t / PRESS_SECONDS) + ')';
      if (t >= PRESS_SECONDS) return answerPress(-1);
      ui.pressRaf = requestAnimationFrame(step);
    };
    ui.pressRaf = requestAnimationFrame(step);
  }
  function answerPress(idx) {
    const p = ui.press;
    const q = p.qs[p.i];
    p.answers.push(idx >= 0 ? q.answers[idx] : null);
    if (idx < 0) buzz(80);
    p.i++;
    if (p.i >= p.qs.length) {
      ui.pressResult = HC.press.resolve(ui.run, p.answers);
      ui.run.pendingPress = null;
      saveRun();
      render();
      showBursts([{ text: ui.pressResult.verdict, kind: ui.pressResult.verdict === 'DISASTER!' ? 'bad' : 'good' }]);
      return;
    }
    p.started = performance.now();
    render();
    tickPress();
  }
  function pressScreen() {
    const run = ui.run;
    if (ui.pressResult) {
      const r = ui.pressResult;
      return (
        '<section class="screen">' + hud(run) +
        '<h2 class="banner">PRESS CONFERENCE</h2>' +
        '<div class="panel narration"><span class="outcome ' + (r.verdict === 'DISASTER!' ? 'fail' : 'ok') + '">' + r.verdict + '</span><p>The cameras click off. Tomorrow’s papers will decide how it went.</p></div>' +
        '<div class="deltas">' + deltaChips(r.deltas) + '</div>' +
        '<button class="btn block" data-action="pressdone">BACK TO WORK ▸</button></section>'
      );
    }
    const p = ui.press;
    const q = p.qs[p.i];
    return (
      '<section class="screen">' + hud(run) +
      '<div class="back-row"><h2 class="banner">PRESS CONFERENCE</h2><span class="qcount">Question ' + (p.i + 1) + ' of ' + p.qs.length + '</span></div>' +
      '<article class="panel scene press-scene ht-magenta">' + HC.art.scene('press', run, { id: 'press' + p.i }) +
      '<div class="balloon">' + esc(q.q) + '</div>' +
      '<div class="who">' + HC.art.hero(run.hero.costume, { initial: run.hero.heroName, noBg: true }) + '</div></article>' +
      '<div class="timer"><i id="press-timer"></i></div>' +
      '<div class="choices">' + q.answers.map((a, i) => '<button class="choice" data-action="answer" data-i="' + i + '">' + esc(a.text) + '</button>').join('') + '</div>' +
      '<p class="muted">Answer before the timer runs out. Silence reads badly on camera.</p>' +
      '</section>'
    );
  }

  // ---------------------------------------------------------------- card
  function cardScreen() {
    const run = ui.run;
    const c = run.counters;
    const power = HC.data.POWERS.find((p) => p.id === run.hero.power);
    const origin = HC.data.ORIGINS.find((o) => o.id === run.hero.origin);
    const statline = (k, v, col) => '<div class="statline"><span>' + k + '</span><div class="bar"><i style="width:' + v + '%;background:' + col + '"></i></div><b>' + v + '</b></div>';
    const roster = (items) => (items.length ? '<div class="roster">' + items.join('') + '</div>' : '<p class="muted">None yet.</p>');
    const rels = run.rels.map((r) => '<div><span>' + esc(r.alias ? r.alias + ' (' + r.name + ')' : r.name) + ' · ' + esc(r.kin || r.role) + '</span><span class="status ' + r.status + '">' + (r.status === 'ok' ? 'bond ' + r.bond : r.status) + '</span></div>');
    const rivals = run.rivals.map((r) => '<div><span>' + esc(r.name) + ' · ' + r.encounters + (r.encounters === 1 ? ' fight' : ' fights') + '</span><span class="status ' + r.status + '">' + r.status + '</span></div>');
    const sponsors = run.sponsors.filter((s) => s.active).map((s) => '<div><span>' + esc(s.brand) + ' · $' + s.pay + 'k</span><span class="status ok">' + Math.max(1, Math.round(s.left / 4)) + ' yr left</span></div>');
    const inj = run.injuries.map((i) => '<div><span>' + esc(i.word + ' ' + i.part) + '</span><span class="status ' + (i.chronic ? 'dead' : 'active') + '">' + (i.chronic ? 'permanent' : 'healing') + '</span></div>');
    return (
      '<section class="screen">' +
      '<div class="back-row"><h2 class="banner">TRADING CARD</h2><button class="chip-btn" data-action="play">Back</button></div>' +
      '<div class="card-stage"><div class="tcard' + (ui.cardFlipped ? ' flipped' : '') + '" data-action="flip">' +
      '<div class="face front ht-' + (HC.eraOf(run.year).id === 'grim' ? 'night' : HC.eraOf(run.year).id === 'golden' ? 'yellow' : 'cyan') + '">' +
      '<h2>' + esc(run.hero.heroName.toUpperCase()) + '</h2>' +
      '<div class="pic">' + HC.art.hero(run.hero.costume, { initial: run.hero.heroName }) + '</div>' +
      '<div class="nameplate"><span class="label">' + esc(power.label) + ' · ' + esc(origin.label) + '</span><span>' + esc(run.flags.unmasked ? run.hero.name : 'Secret identity') + ' · Age ' + run.age + '</span></div>' +
      '</div>' +
      '<div class="face back">' +
      '<h3>' + esc(run.hero.heroName) + '</h3>' +
      statline('Power', run.stats.power, 'var(--red)') + statline('Wits', run.stats.wits, 'var(--cyan)') + statline('Charm', run.stats.charm, 'var(--magenta)') +
      '<div class="stat-grid">' +
      [['Saves', fmt(c.saves)], ['Lost', c.casualties], ['Wins', c.fightsWon], ['Losses', c.fightsLost], ['Bones', c.bones], ['Scandals', c.scandals], ['Jailed', c.rivalsJailed], ['Reformed', c.rivalsReformed], ['Pressers', c.press], ['Near deaths', c.nearDeaths]]
        .map(([k, v]) => '<div><span>' + k + '</span><b>' + v + '</b></div>').join('') +
      '</div>' +
      '<span class="label">Rogues gallery</span>' + roster(rivals) +
      '<span class="label">People</span>' + roster(rels) +
      '<span class="label">Sponsors</span>' + roster(sponsors) +
      '<span class="label">Injuries</span>' + roster(inj) +
      '</div></div></div>' +
      '<p class="hint">Tap the card to flip it</p>' +
      '</section>'
    );
  }

  // ---------------------------------------------------------------- long box
  const STAMP_BG = ['#e4222b', '#1a9fd8', '#ffd21f', '#d6307c', '#2fae4d', '#6d2ea3'];
  function coverHtml(run, turn, issue, now) {
    const rng = HC.rngFromString('cover' + turn + (issue.stamp || ''));
    const bg = rng.pick(STAMP_BG);
    return (
      '<button class="cover' + (now ? ' now' : '') + '" data-action="issue" data-t="' + turn + '">' +
      HC.art.hero(run.hero.costume, { initial: run.hero.heroName, bg, cls: 'mini' }) +
      '<span class="n">#' + (Number(turn) + 1) + '</span>' +
      (issue.stamp ? '<span class="stamp">' + esc(issue.stamp) + '</span>' : '') +
      '<span class="t">' + esc(issue.title || 'Issue ' + (Number(turn) + 1)) + '</span></button>'
    );
  }
  function longboxScreen() {
    const run = ui.run;
    const turns = Object.keys(run.issues).map(Number).sort((a, b) => a - b);
    const log = run.log.slice().reverse();
    return (
      '<section class="screen">' +
      '<div class="back-row"><h2 class="banner">THE LONG BOX</h2><button class="chip-btn" data-action="play">Back</button></div>' +
      '<p class="muted">Your key issues so far. Tap a cover to reread it.</p>' +
      '<div class="covers">' + turns.map((t) => coverHtml(run, t, run.issues[t], t === run.issue)).join('') + '</div>' +
      '<h3 class="section-title">Life log</h3>' +
      '<div class="panel" style="padding:8px 12px"><div class="log-list">' +
      log.map((e) => '<div><b>' + e.y + '</b><span>' + esc(e.text) + '</span></div>').join('') +
      '</div></div></section>'
    );
  }

  // ---------------------------------------------------------------- final issue
  function docHtml(doc, rec) {
    const died = rec.fate === 'died';
    const portrait = HC.art.hero(rec.costume, { initial: rec.heroName, gray: doc.format !== 'plaque', bg: '#8fe0f0' });
    const paras = doc.paragraphs.map((p, i) => '<p' + (i === 0 ? ' class="lede"' : '') + '>' + esc(p) + '</p>').join('');
    const q = doc.quote ? '<blockquote>“' + esc(doc.quote.text) + '”<cite>— ' + esc(doc.quote.by) + '</cite></blockquote>' : '';
    const ledger = '<div class="ledger">' + doc.ledger.map((l) => '<div><b>' + esc(l.v) + '</b><span>' + esc(l.k) + '</span></div>').join('') + '</div>';
    const ai = doc.ai ? '<div class="ai-note">Rewritten by Claude</div>' : '';
    const stamp = '<div class="grade-stamp" aria-label="Legacy grade">' + esc(doc.grade) + '</div>';
    if (doc.format === 'plaque') {
      return (
        '<div class="final-wrap">' + stamp + '<div class="plaque"><div class="frame">' +
        '<span class="hof">' + esc(doc.subhead) + '</span>' + portrait +
        '<h2>' + esc(doc.headline) + '</h2>' + paras + q + ledger + ai + '</div></div></div>'
      );
    }
    if (doc.format === 'tabloid') {
      return (
        '<div class="final-wrap">' + stamp + '<div class="tabloid"><div class="mast">THE INQUIRER</div>' +
        '<h2>' + esc(doc.headline) + '</h2><div class="photo-row">' + portrait + '<p class="muted">' + esc(doc.subhead) + '</p></div>' +
        '<div class="body">' + paras + q + '</div>' + ledger + ai + '</div></div>'
      );
    }
    return (
      '<div class="final-wrap">' + stamp + '<div class="paper-doc">' +
      '<div class="mast">' + esc(doc.paper) + '</div>' +
      '<div class="dateline"><span>' + (died ? 'Late Edition' : 'Morning Edition') + '</span><span>' + esc(doc.dateline) + '</span><span>' + esc(doc.price) + '</span></div>' +
      '<h2>' + esc(doc.headline) + '</h2><div class="sub">' + esc(doc.subhead) + '</div>' +
      '<div class="photo-row">' + portrait + '<div style="display:grid;gap:8px">' + paras.split('</p>')[0] + '</p></div></div>' +
      paras.split('</p>').slice(1).join('</p>') + q + ledger + ai + '</div></div>'
    );
  }

  function finalize() {
    const run = ui.run;
    const doc = HC.obituary.generate(run);
    const { rec, earned } = HC.meta.recordRun(ui.meta, run, doc);
    HC.meta.clearRun();
    ui.final = { doc, rec, earned, successor: HC.meta.successorWorld(ui.meta, run) };
    ui.screen = 'final';
    render();
    window.scrollTo(0, 0);
    showBursts([{ text: 'THE END?', kind: 'era' }]);
    if (ui.meta.settings.apiKey && ui.meta.settings.aiAuto) rewriteWithClaude();
  }

  function finalScreen() {
    const f = ui.final;
    const s = f.successor;
    return (
      '<section class="screen">' +
      '<h2 class="banner">THE FINAL ISSUE</h2>' +
      docHtml(f.doc, f.rec) +
      (f.earned ? '<p class="earned"><span class="retcon-badge">+' + f.earned + ' Retcon' + (f.earned > 1 ? 's' : '') + ' earned <b>' + ui.meta.retcons + '</b></span></p>' : '') +
      '<div class="final-actions">' +
      '<button class="btn yellow block" data-action="share">SHARE THE FINAL ISSUE</button>' +
      (ui.meta.settings.apiKey ? '<button class="btn cyan block" data-action="ai" id="ai-btn">' + (f.doc.ai ? 'REWRITE AGAIN WITH CLAUDE' : 'REWRITE WITH CLAUDE') + '</button>' : '') +
      (s ? '<button class="btn purple block" data-action="successor">CONTINUE AS ' + esc((s.pick.heroName || '').toUpperCase()) + '<span class="sub" style="display:block;font-family:var(--data);font-size:13px;-webkit-text-stroke:0">The sidekick inherits the mantle and the enemies</span></button>' : '') +
      '<button class="btn block" data-action="new">NEW HERO</button>' +
      '<button class="chip-btn" data-action="title">Back to the title page</button>' +
      '</div></section>'
    );
  }

  async function rewriteWithClaude() {
    const f = ui.final;
    const btn = document.getElementById('ai-btn');
    if (btn) { btn.disabled = true; btn.textContent = 'CLAUDE IS TYPING…'; }
    try {
      const facts = HC.obituary.facts(ui.run, f.doc);
      const out = await HC.ai.rewrite(ui.meta.settings.apiKey, facts, f.doc);
      Object.assign(f.doc, out, { ai: true });
      f.rec.doc = f.doc;
      HC.meta.saveMeta(ui.meta);
      render();
    } catch (err) {
      openSheet('<h3>Claude couldn’t write it</h3><p>' + esc(err.message || String(err)) + '</p><p class="muted">The offline version is still saved. Check your API key in Settings, then try again.</p><button class="btn small" data-action="closesheet">OK</button>');
      if (btn) { btn.disabled = false; btn.textContent = 'REWRITE WITH CLAUDE'; }
    }
  }

  async function shareFinal(doc, rec) {
    try {
      const blob = await HC.share.render(doc, rec);
      const file = new File([blob], rec.heroName.replace(/\W+/g, '-') + '-final-issue.png', { type: 'image/png' });
      if (navigator.canShare && navigator.canShare({ files: [file] })) {
        try {
          await navigator.share({ files: [file], title: rec.heroName + ': The Final Issue' });
          return;
        } catch (e) {
          if (e && e.name === 'AbortError') return;
        }
      }
      const url = URL.createObjectURL(blob);
      openSheet('<h3>The Final Issue</h3><img src="' + url + '" alt="' + esc(rec.heroName) + ' final issue"><p class="muted">Press and hold the image to save it or share it.</p><button class="btn small" data-action="closesheet">Done</button>');
    } catch (err) {
      openSheet('<h3>Couldn’t make the image</h3><p>' + esc(err.message || String(err)) + '</p><button class="btn small" data-action="closesheet">OK</button>');
    }
  }

  function startSuccessor() {
    const s = ui.final.successor;
    const setup = E.rollSetup(ui.run.seed + '/' + s.pick.heroName);
    ui.run = E.createRun(setup, s.pick, s.world);
    HC.meta.saveRun(ui.run);
    ui.final = null;
    ui.screen = 'play';
    ui.turnAnim = true;
    render();
    window.scrollTo(0, 0);
  }

  // ---------------------------------------------------------------- hall
  function hallScreen() {
    const heroes = ui.meta.heroes;
    const days = Object.entries(ui.meta.daily).sort((a, b) => (a[0] < b[0] ? 1 : -1)).slice(0, 10);
    return (
      '<section class="screen">' +
      '<div class="back-row"><h2 class="banner">HALL OF FAME</h2><button class="chip-btn" data-action="title">Back</button></div>' +
      (heroes.length
        ? '<div class="hall-list">' +
          heroes.map((h, i) =>
            '<button class="hall-item" data-action="hallview" data-i="' + i + '">' + HC.art.hero(h.costume, { initial: h.heroName, gray: h.fate === 'died', cls: 'mini' }) +
            '<span class="meta"><span style="display:flex;justify-content:space-between;align-items:baseline;gap:6px"><strong>' + esc(h.heroName) + '</strong><span class="g">' + esc(h.grade) + '</span></span>' +
            '<small>' + h.startYear + '–' + h.endYear + ' · ' + (h.fate === 'died' ? 'Died' : 'Retired') + ' at ' + h.age + (h.daily ? ' · Daily' : '') + '</small></span></button>').join('') +
          '</div>'
        : '<div class="panel empty"><h3>Empty shelf</h3><p>Finish a career and your hero’s final issue will be filed here.</p></div>') +
      (days.length ? '<h3 class="section-title">Daily issues</h3><div class="panel" style="padding:10px 12px"><div class="daily-list">' + days.map(([d, sc]) => '<div><span>' + d + '</span><b>' + fmt(sc) + '</b></div>').join('') + '</div></div>' : '') +
      '</section>'
    );
  }
  function hallViewScreen() {
    const rec = ui.hallRec;
    return (
      '<section class="screen">' +
      '<div class="back-row"><h2 class="banner">' + esc(rec.heroName.toUpperCase()) + '</h2><button class="chip-btn" data-action="hall">Back</button></div>' +
      docHtml(rec.doc, rec) +
      '<p class="muted">Seed ' + esc(rec.seed) + ' · ' + rec.issues + ' issues · score ' + fmt(rec.score) + (rec.successorOf ? ' · successor to ' + esc(rec.successorOf) : '') + '</p>' +
      '<button class="btn yellow block" data-action="sharehall">SHARE</button>' +
      '</section>'
    );
  }

  // ---------------------------------------------------------------- settings
  function settingsScreen() {
    const st = ui.meta.settings;
    return (
      '<section class="screen">' +
      '<div class="back-row"><h2 class="banner">SETTINGS</h2><button class="chip-btn" data-action="title">Back</button></div>' +
      '<div class="panel" style="padding:14px;display:grid;gap:10px">' +
      '<h3>Claude-written obituaries</h3>' +
      '<p class="small-print">Obituaries are always generated offline. You can also add an Anthropic API key to have Claude rewrite each Final Issue in the voice of the era’s newspaper. The key stays on this device and is sent only to api.anthropic.com.</p>' +
      '<label class="field"><span class="label">Anthropic API key</span><input id="in-key" type="password" autocomplete="off" placeholder="sk-ant-…" value="' + esc(st.apiKey) + '"></label>' +
      '<label class="toggle"><input type="checkbox" id="in-aiauto"' + (st.aiAuto ? ' checked' : '') + '> Rewrite every Final Issue automatically</label>' +
      '<button class="btn small" data-action="savekey" style="justify-self:start">SAVE KEY</button>' +
      '</div>' +
      '<div class="panel" style="padding:14px;display:grid;gap:10px">' +
      '<h3>Motion</h3>' +
      '<label class="toggle"><input type="checkbox" id="in-motion"' + (st.motion ? ' checked' : '') + '> Page turns, impact bursts and screen shake</label>' +
      '</div>' +
      '<div class="panel" style="padding:14px;display:grid;gap:10px">' +
      '<h3>Start over</h3><p class="small-print">Erases every hero, retcon, daily score and the current save.</p>' +
      (ui.eraseArmed
        ? '<div class="row" style="display:flex;gap:10px"><button class="btn small" data-action="erase">YES, ERASE EVERYTHING</button><button class="chip-btn" data-action="erasecancel">Cancel</button></div>'
        : '<button class="btn small white" data-action="erasearm" style="justify-self:start">ERASE ALL DATA</button>') +
      '</div></section>'
    );
  }

  const HOWTO =
    '<h3>How to play</h3>' +
    '<p><b>Each issue jumps a year or two</b> through your hero’s life, so a full career is about 30 choices. Read the panel, pick a choice. The tags hint at what a choice affects: <span class="tag good">+CITY</span> is good for you, <span class="tag bad">+STRESS</span> is bad, and <span class="tag risk">RISKY</span> means it depends on the dice and your stats.</p>' +
    '<p><b>Watch the meters.</b> City, Press and Gov are your three approval ratings, and they don’t always agree. Body is your health; the hatched part is capacity lost to age and permanent injuries. Stress at 100 means a breakdown. ID risk at 100 means the world learns who you are.</p>' +
    '<p><b>Nothing heals completely.</b> Bad breaks can become permanent. Rivals remember. Sponsors pay, but read the clause.</p>' +
    '<p><b>Retcons</b> undo your last choice, once per hero. Earn more with a good legacy grade.</p>' +
    '<p><b>Every career ends</b> in death or retirement, with a Final Issue written from your life. Your next hero lives in the same world, years later, with the statues, mentors and villains you left behind. If your sidekick is loyal, they can take up the mantle.</p>' +
    '<p><b>Put it on your iPhone:</b> open this page in Safari, tap Share, then <b>Add to Home Screen</b>. It works offline.</p>' +
    '<button class="btn small" data-action="closesheet">GOT IT</button>';

  function menuSheet() {
    return (
      '<h3>Menu</h3>' +
      (ui.retireArmed
        ? '<p>Hang up the cape for good? This ends the career and prints the Final Issue.</p><div class="row"><button class="btn small" data-action="retire">YES, RETIRE</button><button class="chip-btn" data-action="retirecancel">Not yet</button></div>'
        : '<button class="btn block purple" data-action="retirearm">RETIRE<span class="sub" style="display:block;font-family:var(--data);font-size:13px;-webkit-text-stroke:0">Hang up the cape. Ends this career.</span></button>') +
      '<button class="btn block white" data-action="savequit">SAVE &amp; EXIT TO TITLE</button>' +
      '<button class="chip-btn" data-action="howto">How to play</button>' +
      '<p class="muted">Seed: ' + esc(ui.run.seed) + (ui.run.daily ? ' (daily)' : '') + '</p>' +
      '<button class="chip-btn" data-action="closesheet">Close</button>'
    );
  }

  // ---------------------------------------------------------------- sheets
  function openSheet(html) {
    closeSheet();
    const back = document.createElement('div');
    back.className = 'sheet-back';
    back.innerHTML = '<div class="panel sheet pop-in" role="dialog" aria-modal="true">' + html + '</div>';
    back.addEventListener('click', (e) => {
      if (e.target === back) closeSheet();
      else onAction(e);
    });
    document.body.appendChild(back);
    ui.sheet = back;
  }
  function closeSheet() {
    if (ui.sheet) ui.sheet.remove();
    ui.sheet = null;
    ui.retireArmed = false;
  }

  // ---------------------------------------------------------------- routing
  function render() {
    const scr = ui.screen;
    if (scr !== 'play' && scr !== 'press' && scr !== 'card' && scr !== 'longbox') document.body.dataset.era = ui.final ? HC.eraOf(ui.final.rec.endYear).id : 'golden';
    const html =
      scr === 'title' ? titleScreen()
        : scr === 'setup' ? setupScreen()
          : scr === 'play' ? playScreen()
            : scr === 'press' ? pressScreen()
              : scr === 'card' ? cardScreen()
                : scr === 'longbox' ? longboxScreen()
                  : scr === 'final' ? finalScreen()
                    : scr === 'hall' ? hallScreen()
                      : scr === 'hallview' ? hallViewScreen()
                        : settingsScreen();
    app().innerHTML = html;
    document.body.classList.toggle('no-motion', motionOff());
  }

  function go(screen) {
    ui.screen = screen;
    render();
    window.scrollTo(0, 0);
  }

  function onAction(e) {
    const el = e.target.closest('[data-action]');
    if (!el || el.disabled) return;
    const a = el.dataset.action;
    switch (a) {
      case 'title': closeSheet(); document.body.dataset.era = 'golden'; ui.final = null; return go('title');
      case 'continue': ui.turnAnim = true; return go(ui.run.pendingPress && ui.run.result ? 'play' : 'play');
      case 'new': ui.final = null; beginSetup(newSeed(), false); return go('setup');
      case 'daily': {
        const seed = 'DAILY-' + HC.meta.todayKey();
        beginSetup(seed, true);
        return go('setup');
      }
      case 'hall': return go('hall');
      case 'settings': ui.eraseArmed = false; return go('settings');
      case 'howto': return openSheet(HOWTO);
      case 'closesheet': return closeSheet();
      case 'power': {
        const pw = ui.setup.powers.find((p) => p.id === el.dataset.id);
        ui.pick.powerId = pw.id;
        if (!ui.pick.heroEdited) ui.pick.heroName = pw.heroName;
        return render();
      }
      case 'origin': ui.pick.originId = el.dataset.id; return render();
      case 'costume': ui.setup.costume = E.rollCostume(HC.rngFromString(ui.setup.seed + Math.random())); return render();
      case 'reseed': {
        const v = (document.getElementById('in-seed').value || '').trim().toUpperCase();
        if (v) { beginSetup(v, false); render(); }
        return;
      }
      case 'randseed': beginSetup(newSeed(), false); return render();
      case 'start': startRun(); render(); window.scrollTo(0, 0); return;
      case 'choose': return choose(Number(el.dataset.i));
      case 'next': return nextIssue();
      case 'retcon': return doRetcon();
      case 'press': return startPress();
      case 'answer': return answerPress(Number(el.dataset.i));
      case 'pressdone': ui.pressResult = null; ui.press = null; ui.screen = 'play'; return nextIssue();
      case 'card': ui.cardFlipped = false; return go('card');
      case 'flip': ui.cardFlipped = !ui.cardFlipped; el.classList.toggle('flipped', ui.cardFlipped); return;
      case 'longbox': return go('longbox');
      case 'play': return go('play');
      case 'issue': {
        const t = Number(el.dataset.t);
        const iss = ui.run.issues[t] || {};
        const entries = ui.run.log.filter((l) => l.t === t);
        return openSheet('<h3>#' + (t + 1) + ' · ' + esc(iss.title || '') + '</h3>' + (iss.stamp ? '<div class="caption">' + esc(iss.stamp) + '</div>' : '') + (entries.length ? entries.map((l) => '<p>' + esc(l.text) + '</p>').join('') : '<p class="muted">A quieter issue.</p>') + '<button class="btn small" data-action="closesheet">Close</button>');
      }
      case 'menu': return openSheet(menuSheet());
      case 'retirearm': ui.retireArmed = true; ui.sheet.querySelector('.sheet').innerHTML = menuSheet(); return;
      case 'retirecancel': ui.retireArmed = false; ui.sheet.querySelector('.sheet').innerHTML = menuSheet(); return;
      case 'retire':
        closeSheet();
        E.retire(ui.run, ui.run.age >= 60 ? 'retired at ' + ui.run.age : 'retired');
        return finalize();
      case 'savequit': closeSheet(); saveRun(); return go('title');
      case 'final': return finalize();
      case 'share': return shareFinal(ui.final.doc, ui.final.rec);
      case 'sharehall': return shareFinal(ui.hallRec.doc, ui.hallRec);
      case 'ai': return rewriteWithClaude();
      case 'successor': return startSuccessor();
      case 'hallview': ui.hallRec = ui.meta.heroes[Number(el.dataset.i)]; return go('hallview');
      case 'savekey': {
        ui.meta.settings.apiKey = (document.getElementById('in-key').value || '').trim();
        ui.meta.settings.aiAuto = document.getElementById('in-aiauto').checked;
        HC.meta.saveMeta(ui.meta);
        el.textContent = 'SAVED!';
        return;
      }
      case 'erasearm': ui.eraseArmed = true; return render();
      case 'erasecancel': ui.eraseArmed = false; return render();
      case 'erase':
        HC.meta.clearRun();
        ui.meta = HC.meta.freshMeta();
        HC.meta.saveMeta(ui.meta);
        ui.run = null;
        ui.eraseArmed = false;
        return go('title');
      default:
    }
  }

  function onInput(e) {
    const t = e.target;
    if (t.id === 'in-hero') { ui.pick.heroName = t.value.trim() || ui.pick.heroName; ui.pick.heroEdited = true; }
    if (t.id === 'in-name') ui.pick.name = t.value.trim() || ui.pick.name;
    if (t.id === 'in-motion') {
      ui.meta.settings.motion = t.checked;
      HC.meta.saveMeta(ui.meta);
      document.body.classList.toggle('no-motion', !t.checked);
    }
  }

  function boot() {
    ui.meta = HC.meta.loadMeta();
    const saved = HC.meta.loadRun();
    if (saved && saved.v === 2 && !saved.over) ui.run = saved;
    const root = app();
    root.addEventListener('click', onAction);
    root.addEventListener('input', onInput);
    root.addEventListener('change', onInput);
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') closeSheet();
    });
    render();
  }

  HC.ui = { boot, ui };
})((globalThis.HC = globalThis.HC || {}));
