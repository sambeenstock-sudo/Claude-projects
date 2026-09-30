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
    ui.setup = E.rollSetup(seed, daily ? {} : ui.meta.unlocks);
    ui.pick = {
      name: ui.setup.name,
      heroName: ui.setup.powers[0].heroName,
      powerId: ui.setup.powers[0].id,
      originId: ui.setup.origins[0].id,
      jobId: ui.setup.jobs[0].id,
      ambitionId: ui.setup.ambitions[0],
      mods: ui.pick && !daily ? ui.pick.mods || [] : [],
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
    const era = E.eraFor(p.mods && p.mods.includes('grim') ? { eraLock: 'grim' } : null, year);
    const lg = world.legacy || {};
    const cityT = HC.world.CITY_TYPES.find((c) => c.id === (world.cityType || s.cityType));
    const secret = HC.world.SECRETS.find((x) => x.id === E.secretFor(s, p.originId));
    const modes = HC.world.MODES.filter((m) => (ui.meta.unlocks.modes || []).includes(m.id));
    const legacyBits = [];
    if (lg.statue) legacyBits.push('A statue of <b>' + esc(lg.statue.heroName) + '</b> stands in Liberty Park.');
    if (lg.mentor) legacyBits.push('<b>' + esc(lg.mentor.heroName) + '</b> is retired, and might take a student.');
    if (lg.fallen) legacyBits.push('The name <b>' + esc(lg.fallen.heroName) + '</b> left someone very angry.');
    if (lg.mayor) legacyBits.push('The mayor is <b>' + esc(lg.mayor.heroName) + '</b>, who used to wear a cape.');
    if (lg.returning && lg.returning.length) legacyBits.push(lg.returning.map((r) => '<b>' + esc(r.name) + '</b>').join(', ') + (lg.returning.length > 1 ? ' are' : ' is') + ' still out there.');
    const statTxt = (o) => 'PWR ' + o.power + ' · WIT ' + o.wits + ' · CHA ' + o.charm + (o.cash > 20 ? ' · $' + o.cash + 'k' : '');
    return (
      '<section class="screen">' +
      '<div class="back-row"><h2 class="banner">' + (ui.daily ? 'DAILY ISSUE' : 'ORIGIN STORY') + '</h2><button class="chip-btn" data-action="title">Back</button></div>' +
      '<div class="caption">' + esc(city) + ', ' + year + ' · ' + esc(era.label) + '</div>' +
      '<div class="panel world-box ht-paper"><div><span class="label">The city</span><strong>' + esc(cityT.label) + '</strong><small>' + esc(cityT.blurb) + '</small></div>' +
      '<div><span class="label">Your secret</span><strong>' + esc(secret.label) + '</strong><small>' + esc(secret.blurb) + '</small></div></div>' +
      '<div class="setup-top">' +
      '<div>' + HC.art.hero(s.costume, { initial: p.heroName, label: 'Your costume' }) + '</div>' +
      '<div style="display:grid;gap:8px;min-width:0">' +
      '<label class="field"><span class="label">Hero name</span><input id="in-hero" maxlength="24" autocomplete="off" value="' + esc(p.heroName) + '"></label>' +
      '<label class="field"><span class="label">Secret identity</span><input id="in-name" maxlength="32" autocomplete="off" value="' + esc(p.name) + '"></label>' +
      '<button class="chip-btn" data-action="costume" style="justify-self:start">New costume</button>' +
      '<div class="species"><span class="label">Species</span><div class="chips">' +
      E.SPECIES.map((id) => '<button class="chip-btn" data-action="species" data-id="' + id + '" aria-pressed="' + ((s.costume.species || 'human') === id) + '">' + esc(HC.art.SPECIES[id].label) + '</button>').join('') +
      '</div></div>' +
      '</div></div>' +
      '<span class="label">Power</span><div class="options">' +
      s.powers.map((pw) => '<button class="option" data-action="power" data-id="' + pw.id + '" aria-pressed="' + (pw.id === p.powerId) + '"><strong><span class="power-swatch" style="background:' + pw.color + '"></span>' + esc(pw.label) + (pw.locked ? ' <span class="tag sig">UNLOCKED</span>' : '') + '</strong><small>Suggested name: ' + esc(pw.heroName) + '</small><span class="stats">Drawback: ' + esc((HC.powers.byId[pw.id] || {}).drawback || 'none') + '</span></button>').join('') +
      '</div>' +
      '<span class="label">Origin</span><div class="options">' +
      s.origins.map((o) => '<button class="option" data-action="origin" data-id="' + o.id + '" aria-pressed="' + (o.id === p.originId) + '"><strong>' + esc(o.label) + (o.locked ? ' <span class="tag sig">UNLOCKED</span>' : '') + '</strong><small>' + esc(o.blurb) + '</small><span class="stats">' + statTxt(o) + '</span></button>').join('') +
      '</div>' +
      '<span class="label">Day job</span><div class="options two">' +
      s.jobs.map((j) => '<button class="option" data-action="job" data-id="' + j.id + '" aria-pressed="' + (j.id === p.jobId) + '"><strong>' + esc(j.label) + '</strong><small>' + esc(j.blurb) + '</small></button>').join('') +
      '</div>' +
      '<span class="label">Your ambition (+150 score if you pull it off)</span><div class="options">' +
      s.ambitions.map((id) => HC.world.AMBITIONS.find((a) => a.id === id)).map((a) => '<button class="option" data-action="ambition" data-id="' + a.id + '" aria-pressed="' + (a.id === p.ambitionId) + '"><strong>' + esc(a.label) + '</strong><small>' + esc(a.desc) + '</small></button>').join('') +
      '</div>' +
      (!ui.daily && modes.length ? '<span class="label">Challenge modes (+20% score each)</span><div class="options two">' + modes.map((m) => '<button class="option" data-action="mode" data-id="' + m.id + '" aria-pressed="' + p.mods.includes(m.id) + '"><strong>' + esc(m.label) + '</strong><small>' + esc(m.desc) + '</small></button>').join('') + '</div>' : '') +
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
    const era = E.eraFor(run);
    return (
      '<header class="hud"><span class="pill">Issue #' + (run.issue + 1) + ' · ' + run.year + '</span>' +
      '<span class="pill era">' + esc(era.label) + '</span>' +
      '<span class="pill cash' + (run.cash < 0 ? ' neg' : '') + '">' + (run.cash < 0 ? '−' : '') + '$' + Math.abs(run.cash) + 'k</span>' +
      '<span class="pill age">Age ' + run.age + '</span></header>' +
      '<div class="meters">' +
      meter('City', run.appr.city, 'var(--cyan)') +
      meter('Press', run.appr.media, 'var(--magenta)') +
      meter('Gov', run.appr.gov, 'var(--good)') +
      meter('Body', Math.max(0, run.body), 'var(--red)', { cap: E.maxBody(run), hot: run.body < 30 }) +
      meter('Stress', run.burnout, 'var(--villain)', { hot: run.burnout >= 70 }) +
      meter(run.flags.unmasked ? 'Unmasked' : 'ID risk', run.exposure, 'var(--ink)', { hot: run.exposure >= 80 && !run.flags.unmasked }) +
      '</div>' + castStrip(run)
    );
  }

  // Who is in your life right now: the nemesis, the team and the people you
  // can call on. Bond shows as a heart count.
  const ROLE_TAG = { sidekick: 'Student', ally: 'Ally', mentor: 'Mentor', partner: 'Partner', contact: 'Contact', child: 'Kid', family: 'Family' };
  function castStrip(run) {
    const out = [];
    const amb = E.ambitionOf(run);
    if (amb) out.push('<span class="cast goal"><i>Goal</i>' + esc(amb.label) + (amb.test(run) ? ' ✔' : '') + '</span>');
    if (run.contract) out.push('<span class="cast deal"><i>Challenge</i>' + esc(E.contractLabel(run, run.contract.id, run.contract.base)) + ' · ' + Math.max(0, run.contract.due - run.issue) + ' left</span>');
    const nem = E.nemesisOf(run);
    if (nem && (nem.status === 'active' || nem.status === 'jailed')) out.push('<span class="cast nem"><i>Nemesis</i>' + esc(E.rivalFull(nem)) + (nem.status === 'jailed' ? ' (jailed)' : '') + '</span>');
    if (E.teamOn(run)) out.push('<span class="cast team"><i>Team</i>' + esc(run.team.name.replace(/^the /, 'The ')) + ' · ' + E.mates(run).length + '</span>');
    const hearts = (b) => (b >= 75 ? '♥♥♥' : b >= 50 ? '♥♥' : b >= 25 ? '♥' : '♡');
    for (const r of run.rels) {
      if (r.status !== 'ok' || !ROLE_TAG[r.role] || r.role === 'family' || r.role === 'child') continue;
      out.push('<span class="cast ' + r.role + ((r.out || 0) > run.issue ? ' out' : '') + '"><i>' + ROLE_TAG[r.role] + '</i>' + esc(E.relLabel(r)) + ' <b>' + hearts(r.bond) + '</b></span>');
    }
    return out.length ? '<div class="cast-strip">' + out.join('') + '</div>' : '';
  }

  function sceneHtml(run, cur, anim) {
    const who = cur.villain ? HC.art.villain(cur.villain, { label: cur.villain.name, noBg: true }) : cur.art === 'hero' ? HC.art.hero(run.hero.costume, { initial: run.hero.heroName, label: run.hero.heroName, noBg: true, wear: E.wearOf(run) }) : '';
    const issue = run.issues[run.issue];
    const kind = kindLabel(run, cur);
    return (
      '<article class="panel scene ht-' + cur.scene + (anim ? ' turn-in' : '') + '">' +
      HC.art.scene(cur.art, run, cur) +
      '<div class="caption">' + esc(cur.caption) + '</div>' +
      '<div class="title-tab">' + (kind ? '<span class="kind">' + esc(kind) + '</span>' : '') + esc(cur.title) + '</div>' +
      (who ? '<div class="who">' + who + '</div>' : '') +
      (cur.say ? '<div class="balloon' + (who ? ' left' : '') + '">' + esc(cur.say) + '</div>' : '') +
      (cur.sfx ? '<div class="sfx">' + esc(cur.sfx) + '</div>' : '') +
      (issue && issue.stamp && anim ? '<div class="stamp pop-in">' + esc(issue.stamp) + '</div>' : '') +
      '</article>'
    );
  }

  function kindLabel(run, cur) {
    if (cur.crossover) return (cur.crossover.saga ? 'Saga: ' : '') + cur.crossover.name + ' \u00B7 ' + cur.crossover.beat + ' of ' + cur.crossover.of;
    if (cur.kindText) return cur.kindText;
    switch (cur.kind) {
      case 'origin': return 'Origin story';
      case 'power': return (HC.data.POWERS.find((p) => p.id === run.hero.power) || {}).label;
      case 'callback': return 'It came back';
      case 'city': return (HC.world.CITY_TYPES.find((c) => c.id === run.cityType) || {}).label;
      case 'secret': return 'Your secret';
      case 'job': return (HC.world.JOBS.find((j) => j.id === run.job.id) || {}).label;
      case 'ending': return 'Crossroads';
      default: return cur.id && cur.id.indexOf('wild_') === 0 ? 'Wildcard' : '';
    }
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
    document.body.dataset.era = E.eraFor(run).id;
    if (cur && cur.genre) document.body.dataset.genre = cur.genre;
    else delete document.body.dataset.genre;
    const anim = ui.turnAnim && !motionOff();
    ui.turnAnim = false;
    let body = '';
    if (res) {
      const pct = res.roll ? '<span class="roll">' + res.roll.pct + '%</span>' : '';
      const outcome = res.outcome === 'ok' ? '<span class="outcome ok">' + pct + 'SUCCESS!</span>' : res.outcome === 'fail' ? '<span class="outcome fail">' + pct + 'IT GOES WRONG!</span>' : '';
      const h = res.headline;
      body =
        (h ? '<div class="headline pop-in"><span class="paper">' + esc(h.paper) + '</span><strong>' + esc(h.text) + '</strong>' + (h.sub ? '<small>' + esc(h.sub) + '</small>' : '') + '</div>' : '') +
        '<div class="panel narration pop-in">' +
        '<div class="picked">▸ ' + esc(res.choice) + '</div>' + outcome +
        (res.game ? '<div class="game-sum">' + esc(res.game.summary) + '</div>' : '') +
        '<p>' + esc(res.text) + '</p>' +
        (res.echo ? '<p class="echo">' + esc(res.echo) + '</p>' : '') +
        (res.teaser ? '<div class="teaser"><b>NEXT ISSUE:</b> ' + esc(res.teaser) + '</div>' : '') +
        (res.omen ? '<div class="rumor"><b>RUMOR:</b> ' + esc(res.omen) + '</div>' : '') +
        (res.notes.length ? '<div class="notes">' + res.notes.map((n) => '<span>' + esc(n) + '</span>').join('') + '</div>' : '') +
        '</div>' +
        '<div class="deltas">' + deltaChips(res.deltas) + (res.traits || []).map((t) => '<span class="tag sig">' + esc(t.toUpperCase()) + '</span>').join('') +
        (res.districtShift && run.districts ? '<span class="tag ' + (res.districtShift.d > 0 ? 'good' : 'bad') + '">' + esc(run.districts[res.districtShift.id].name.toUpperCase()) + (res.districtShift.changed ? ': ' + esc(res.districtShift.word.toUpperCase()) : res.districtShift.d > 0 ? ' SAFER' : ' WORSE') + '</span>' : '') + '</div>' +
        (run.over
          ? '<button class="btn block purple" data-action="final">THE FINAL ISSUE ▸</button>'
          : run.pendingPress
            ? '<button class="btn block cyan" data-action="press">PRESS CONFERENCE ▸</button>'
            : run.pendingPerk
              ? '<button class="btn block yellow" data-action="perks">LEVEL UP: CHOOSE A PERK ▸</button>'
              : '<button class="btn block" data-action="next">NEXT ISSUE ▸</button>');
    } else if (cur) {
      body =
        '<div class="panel narration">' + (cur.silent ? '<p class="silent-dots">·&nbsp;&nbsp;·&nbsp;&nbsp;·</p>' : '<p>' + esc(cur.text) + '</p>') + '</div>' +
        '<div class="choices">' +
        cur.choices.map((c) =>
          '<button class="choice' + (c.shaky ? ' shaky' : '') + (c.move ? ' sig' : '') + (c.assist ? ' team' : '') + (c.gear ? ' gear' : '') + (c.game ? ' play' : '') + '" data-action="choose" data-i="' + c.i + '"' + (c.move ? ' style="--pc:' + powerColor(run) + '"' : '') + '><span>' + esc(c.label) + '</span>' +
          (c.tags.length ? '<span class="tags">' + c.tags.map((t) => '<span class="tag ' + (t.move ? 'sig' : t.team ? 'team' : t.play ? 'play' : t.gear ? 'gearT' : t.risk ? 'risk' : t.good ? 'good' : 'bad') + '">' + esc(t.text) + '</span>').join('') + '</span>' : '') +
          '</button>').join('') +
        '</div>';
    }
    const canRetcon = E.canRetcon(run, ui.meta);
    return (
      '<section class="screen">' + hud(run) + (cur ? sceneHtml(run, cur, anim) : '') + body +
      '<nav class="toolbar">' +
      '<button class="tool" data-action="card">CARD<small>Stats</small></button>' +
      '<button class="tool" data-action="map">MAP<small>City</small></button>' +
      '<button class="tool" data-action="longbox">BOX<small>' + Object.keys(run.issues).length + ' covers</small></button>' +
      '<button class="tool" data-action="hq">HQ<small>$' + Math.max(0, run.cash) + 'k</small></button>' +
      '<button class="tool retcon" data-action="retcon"' + (canRetcon ? '' : ' disabled') + '>RETCON<small>' + (run.daily ? 'Off today' : run.retconUsed ? 'Used' : ui.meta.retcons + ' left') + '</small></button>' +
      '<button class="tool" data-action="menu">MENU<small>Retire · Save</small></button>' +
      '</nav></section>'
    );
  }

  function powerColor(run) {
    return (HC.data.POWERS.find((p) => p.id === run.hero.power) || {}).color || '#1a9fd8';
  }

  function choose(i, moves) {
    const run = ui.run;
    if (!run.current || run.result) return;
    const c = run.current.choices.find((x) => x.i === i);
    if (c && c.game && moves === undefined) return startGame(c);
    ui.lastCur = run.current;
    const res = E.choose(run, i, moves || undefined);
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

  async function nextIssue() {
    const run = ui.run;
    E.next(run);
    ui.turnAnim = true;
    const st = ui.meta.settings;
    if (st.apiKey && st.wildcards && !run.daily && E.wildcardDue(run)) {
      openSheet('<h3>A wildcard issue</h3><p>Claude is writing an issue nobody else will ever read, based on your hero\u2019s life so far\u2026</p><div class="loader"><i></i></div>');
      try {
        const data = await HC.ai.wildcard(st.apiKey, HC.ai.wildcardFacts(run));
        if (ui.run !== run) return;
        E.addWildcard(run, data);
      } catch (e) {
        run.flags.wildcardDone = true;
      }
      closeSheet();
    }
    E.startTurn(run);
    saveRun();
    render();
    window.scrollTo(0, 0);
  }

  // ---------------------------------------------------------------- perks
  function perkScreen() {
    const run = ui.run;
    const opts = (run.pendingPerk ? run.pendingPerk.options : []).map((id) => E.perkDef(id)).filter(Boolean);
    return (
      '<section class="screen">' + hud(run) +
      '<h2 class="banner">LEVEL UP!</h2>' +
      '<p class="muted">' + esc(run.hero.heroName) + ' has learned something. Pick one. The others are gone for this career.</p>' +
      '<div class="perks">' +
      opts.map((p) => '<button class="perk panel' + (p.power ? ' own' : '') + '" data-action="pickperk" data-id="' + p.id + '"' + (p.power ? ' style="--pc:' + powerColor(run) + '"' : '') + '>' +
        '<span class="label">' + (p.power ? 'Signature perk' : p.when ? 'Reputation perk' : 'Perk') + '</span><strong>' + esc(p.name) + '</strong><small>' + esc(p.desc) + '</small></button>').join('') +
      '</div></section>'
    );
  }

  // ---------------------------------------------------------------- HQ
  function hqScreen() {
    const run = ui.run;
    return (
      '<section class="screen">' +
      '<div class="back-row"><h2 class="banner">THE HIDEOUT</h2><button class="chip-btn" data-action="play">Back</button></div>' +
      '<div class="caption">Cash on hand: ' + (run.cash < 0 ? '\u2212' : '') + '$' + Math.abs(run.cash) + 'k</div>' +
      '<div class="hq-list">' +
      E.HQ.map((h) => {
        const lvl = run.hq[h.id] || 0;
        const cost = h.cost[lvl];
        return '<div class="panel hq-item"><div class="hq-head"><strong>' + esc(h.label) + '</strong><span class="pips">' + [0, 1].map((i) => '<i class="' + (i < lvl ? 'on' : '') + '"></i>').join('') + '</span></div>' +
          '<small>' + esc(h.desc) + '</small>' +
          (lvl >= 2 ? '<span class="tag good">MAXED</span>' : '<button class="btn small' + (run.cash >= cost ? '' : ' white') + '" data-action="buyhq" data-id="' + h.id + '"' + (run.cash >= cost ? '' : ' disabled') + '>' + (lvl ? 'UPGRADE' : 'BUILD') + ' \u00B7 $' + cost + 'k</button>') +
          '</div>';
      }).join('') +
      '</div>' + armoryHtml(run) + '</section>'
    );
  }
  function armoryHtml(run) {
    const own = (run.gear || []).map((g) => {
      const d = E.gearDef(g.id);
      return '<div class="panel hq-item"><div class="hq-head"><strong>' + esc(d.name) + '</strong>' + (g.broken ? '<span class="tag bad">' + (g.uses === 0 ? 'USED UP' : 'BROKEN') + '</span>' : '<span class="tag good">READY</span>') + '</div><small>' + esc(d.desc) + '</small>' +
        (g.broken && g.uses !== 0 ? '<button class="btn small' + (run.cash >= 6 ? '' : ' white') + '" data-action="fixgear" data-id="' + g.id + '"' + (run.cash >= 6 ? '' : ' disabled') + '>REPAIR · $6k</button>' : '') + '</div>';
    });
    const stock = E.armoryStock(run).map((id) => {
      const d = E.gearDef(id);
      return '<div class="panel hq-item"><div class="hq-head"><strong>' + esc(d.name) + '</strong></div><small>' + esc(d.desc) + '</small><button class="btn small' + (run.cash >= d.cost ? '' : ' white') + '" data-action="buygear" data-id="' + id + '"' + (run.cash >= d.cost ? '' : ' disabled') + '>BUY · $' + d.cost + 'k</button></div>';
    });
    return '<h2 class="banner" style="margin-top:6px">ARMORY</h2><span class="label">Your gear</span><div class="hq-list">' + (own.join('') || '<p class="muted">Nothing yet.</p>') + '</div>' +
      '<span class="label">For sale this issue</span><div class="hq-list">' + (stock.join('') || '<p class="muted">Sold out.</p>') + '</div>';
  }

  // ---------------------------------------------------------------- playable issues
  function startGame(c) {
    ui.game = { i: c.i, label: c.label, spec: c.game, moves: [], used: [], log: [], sel: [], started: performance.now() };
    ui.screen = 'game';
    const layer = document.querySelector('.bursts');
    if (layer) layer.innerHTML = '';
    render();
    window.scrollTo(0, 0);
    if (c.game.kind === 'chase') tickChase();
  }
  const CHASE_SECONDS = 5;
  function tickChase() {
    cancelAnimationFrame(ui.chaseRaf);
    const g = ui.game;
    if (!g || g.spec.kind !== 'chase') return;
    g.started = performance.now();
    const step = () => {
      if (ui.screen !== 'game' || ui.game !== g || gameDone(g)) return;
      const t = (performance.now() - g.started) / 1000;
      const bar = document.getElementById('chase-timer');
      if (bar) bar.style.transform = 'scaleX(' + Math.max(0, 1 - t / CHASE_SECONDS) + ')';
      if (t >= CHASE_SECONDS) return gameMove('-1');
      ui.chaseRaf = requestAnimationFrame(step);
    };
    ui.chaseRaf = requestAnimationFrame(step);
  }
  function gameDone(g) {
    const sp = g.spec;
    if (sp.kind === 'fight') return g.moves.length >= sp.rounds.length;
    if (sp.kind === 'triage') return g.moves.length >= sp.picks;
    if (sp.kind === 'clues') return g.moves.some((m) => typeof m === 'string');
    if (sp.kind === 'chase') return g.moves.length >= sp.steps.length;
    return true;
  }
  function gameMove(v) {
    const g = ui.game;
    if (!g || gameDone(g)) return;
    const sp = g.spec;
    if (sp.kind === 'fight') {
      const r = HC.games.step(sp, g.moves.length, v, g.used);
      g.log.push(r);
      g.moves.push(v);
      if (['sig', 'team', 'smoke'].includes(v)) g.used.push(v);
      buzz(r.quality === 'bad' ? [40, 30, 60] : 25);
    } else if (sp.kind === 'triage') {
      const n = Number(v);
      g.sel = g.sel.includes(n) ? g.sel.filter((x) => x !== n) : g.sel.length < sp.picks ? g.sel.concat(n) : g.sel;
    } else if (sp.kind === 'clues') {
      if (v.indexOf('accuse:') === 0) {
        g.log.push(HC.games.step(sp, 0, v));
        g.moves.push(v);
      } else {
        const n = Number(v);
        const picked = g.moves.filter((m) => typeof m === 'number');
        if (picked.includes(n) || picked.length >= sp.picks) return;
        g.moves.push(n);
      }
    } else if (sp.kind === 'chase') {
      const n = Number(v);
      const r = HC.games.step(sp, g.moves.length, n);
      g.log.push(r);
      g.moves.push(n);
      buzz(r.quality === 'bad' ? [40, 30, 60] : 20);
      render();
      if (!gameDone(g)) tickChase();
      return;
    }
    render();
  }
  function gameCommit() {
    const g = ui.game;
    if (!g || g.spec.kind !== 'triage' || g.sel.length < g.spec.picks) return;
    g.moves = g.sel.slice();
    g.log = g.moves.map((m) => HC.games.step(g.spec, 0, m));
    render();
  }
  function gameFinish(played) {
    const g = ui.game;
    if (!g) return;
    cancelAnimationFrame(ui.chaseRaf);
    ui.game = null;
    ui.screen = 'play';
    ui.turnAnim = false;
    choose(g.i, played ? g.moves : null);
  }
  const GAME_TITLE = { fight: 'FIGHT!', triage: 'WHO DO YOU SAVE?', clues: 'THE INVESTIGATION', chase: 'THE CHASE' };
  const GAME_HINT = {
    fight: 'Read the tell. Dodge big swings, hit grapplers first, block blasts. Villains who know you may fake it.',
    triage: 'You can only reach some of them. Pick who needs you most.',
    clues: 'Follow a few leads, then accuse one suspect. Choose your leads well.',
    chase: 'Choose fast. Hesitate and they’re gone.',
  };
  function gameScreen() {
    const run = ui.run;
    const g = ui.game;
    if (!g) return playScreen();
    const sp = g.spec;
    const cur = run.current;
    const done = gameDone(g);
    const q = (x) => '<span class="q ' + x.quality + '">' + (x.quality === 'great' ? '✔' : x.quality === 'ok' ? '~' : '✘') + '</span>';
    const b = (v, label, cls, dis) => '<button class="choice' + (cls ? ' ' + cls : '') + '" data-action="gm" data-v="' + esc(v) + '"' + (dis ? ' disabled' : '') + '><span>' + esc(label) + '</span></button>';
    let bodyHtml = '';
    if (sp.kind === 'fight') {
      const r = g.moves.length;
      const who = cur && cur.villain ? HC.art.villain(cur.villain, { noBg: true, label: cur.villain.name }) : '';
      bodyHtml += '<article class="panel scene ht-red game-scene">' + HC.art.scene('city', run, cur || { id: 'g' }) + (who ? '<div class="who">' + who + '</div>' : '') +
        '<div class="caption">Round ' + Math.min(r + 1, sp.rounds.length) + ' of ' + sp.rounds.length + '</div>' +
        (!done ? '<div class="balloon' + (who ? ' left' : '') + '">' + esc(sp.rounds[r].tell) + '</div>' : '') + '</article>';
      bodyHtml += g.log.map((x, k) => '<div class="glog">' + q(x) + '<b>R' + (k + 1) + '</b> ' + esc(x.text) + '</div>').join('');
      if (!done) {
        bodyHtml += '<div class="choices fight-moves">' + b('strike', 'STRIKE') + b('block', 'BLOCK') + b('dodge', 'DODGE') +
          (sp.sig && !g.used.includes('sig') ? b('sig', 'SIGNATURE: ' + sp.sig, 'sig') : '') +
          (sp.team && !g.used.includes('team') ? b('team', 'TEAM-UP: ' + sp.team, 'team') : '') +
          (sp.smoke && !g.used.includes('smoke') ? b('smoke', 'SMOKE PELLET', 'gear') : '') + '</div>';
      }
    } else if (sp.kind === 'triage') {
      const committed = g.moves.length > 0;
      bodyHtml += '<p class="muted">' + (committed ? 'You made your choices.' : 'Pick ' + sp.picks + '. ' + g.sel.length + ' chosen.') + '</p><div class="triage">' +
        sp.people.map((p, k) => {
          const picked = committed ? g.moves.includes(k) : g.sel.includes(k);
          const reveal = committed ? '<small class="urg u' + p.urg + '">' + (p.urg === 3 ? 'CRITICAL' : p.urg === 2 ? 'IN DANGER' : 'WAS FINE') + '</small>' : '';
          return '<button class="person' + (picked ? ' on' : '') + '" data-action="gm" data-v="' + k + '"' + (committed ? ' disabled' : '') + '><span>' + esc(p.text) + '</span>' + reveal + '</button>';
        }).join('') + '</div>' +
        (!committed ? '<button class="btn block" data-action="gamego"' + (g.sel.length < sp.picks ? ' disabled' : '') + '>GO! ▸</button>' : '');
    } else if (sp.kind === 'clues') {
      const picked = g.moves.filter((m) => typeof m === 'number');
      bodyHtml += '<p class="muted">' + (picked.length < sp.picks ? 'Follow ' + (sp.picks - picked.length) + ' more lead' + (sp.picks - picked.length === 1 ? '' : 's') + '.' : 'Now make your accusation.') + '</p><div class="clues">' +
        sp.clues.map((c, k) => '<button class="clue' + (picked.includes(k) ? ' on' : '') + '" data-action="gm" data-v="' + k + '"' + (picked.includes(k) || picked.length >= sp.picks || done ? ' disabled' : '') + '><strong>' + esc(c.label) + '</strong>' + (picked.includes(k) ? '<small>' + esc(c.text) + '</small>' : '') + '</button>').join('') + '</div>';
      if (picked.length >= sp.picks || done) {
        bodyHtml += '<span class="label">Accuse</span><div class="choices">' + sp.suspects.map((x, k) => b('accuse:' + k, x.name + ', ' + x.role, '', done)).join('') + '</div>';
      }
      bodyHtml += g.log.map((x) => '<div class="glog">' + q(x) + esc(x.text) + '</div>').join('');
    } else if (sp.kind === 'chase') {
      const st = sp.steps[g.moves.length];
      bodyHtml += g.log.map((x, k) => '<div class="glog">' + q(x) + esc(sp.steps[k].text) + ' ' + esc(x.text) + '</div>').join('');
      if (!done) {
        bodyHtml += '<div class="panel narration chase-step"><p>' + esc(st.text) + '</p></div><div class="timer"><i id="chase-timer"></i></div>' +
          '<div class="choices">' + st.options.map((o, k) => b(k, o.label)).join('') + '</div>';
      }
    }
    return (
      '<section class="screen">' + hud(run) +
      '<div class="back-row"><h2 class="banner">' + GAME_TITLE[sp.kind] + '</h2>' + (!done ? '<button class="chip-btn" data-action="gameskip">Roll dice</button>' : '') + '</div>' +
      '<div class="caption">▸ ' + esc(g.label) + '</div>' +
      (!g.moves.length ? '<p class="muted">' + esc(GAME_HINT[sp.kind]) + '</p>' : '') +
      bodyHtml +
      (done ? '<button class="btn block" data-action="gamedone">SEE HOW IT ENDS ▸</button>' : '') +
      '</section>'
    );
  }

  // ---------------------------------------------------------------- the city
  const SAFE_COLOR = (v) => (v >= 65 ? 'var(--cyan)' : v >= 45 ? 'var(--yellow)' : v >= 25 ? '#ff7a1a' : 'var(--red)');
  function mapScreen() {
    const run = ui.run;
    const ds = run.districts || [];
    const cells = [[8, 8], [104, 8], [200, 8], [8, 104], [104, 104], [200, 104]];
    let svg = '<svg class="citymap" viewBox="0 0 296 200" role="img" aria-label="Map of ' + esc(run.cityName) + '">';
    ds.forEach((d, k) => {
      const [x, y] = cells[k];
      svg += '<rect x="' + x + '" y="' + y + '" width="88" height="88" fill="' + SAFE_COLOR(d.safety) + '" stroke="#16120f" stroke-width="3"/>';
      for (let bl = 0; bl < 4; bl++) svg += '<rect x="' + (x + 10 + bl * 18) + '" y="' + (y + 62 - (bl % 2) * 8) + '" width="12" height="' + (24 + (bl % 2) * 8) + '" fill="#16120f" opacity=".25"/>';
      svg += '<text x="' + (x + 44) + '" y="' + (y + 22) + '" text-anchor="middle" font-family="Barlow Condensed, Arial Narrow, sans-serif" font-weight="800" font-size="12" fill="#16120f"' + (d.name.length > 9 ? ' textLength="78" lengthAdjust="spacingAndGlyphs"' : '') + '>' + esc(d.name.toUpperCase()) + '</text>';
      svg += '<text x="' + (x + 44) + '" y="' + (y + 40) + '" text-anchor="middle" font-family="Barlow Condensed, Arial Narrow, sans-serif" font-weight="700" font-size="11" fill="#16120f">' + esc(E.districtWord(d.safety).toUpperCase()) + '</text>';
    });
    svg += '<path d="M0 100 Q60 90 150 100 T296 98" fill="none" stroke="#1a9fd8" stroke-width="6" opacity=".8"/></svg>';
    const hearts = (v) => (v >= 75 ? '♥♥♥' : v >= 50 ? '♥♥' : v >= 25 ? '♥' : '♡');
    const locals = (run.locals || []).map((l) => {
      const def = HC.world.LOCALS.find((x) => x.id === l.id) || {};
      const years = l.age != null ? l.age + Math.floor(run.turn / 4) : null;
      const role = years != null && years >= 18 ? 'grew up on your block' : def.role || '';
      const age = years != null ? ', age ' + years : '';
      const fate = l.fate === 'hero' ? ' · grew up to be a hero' : l.fate === 'cop' ? ' · joined the police' : l.fate === 'villain' ? ' · turned to crime' : '';
      return '<div><span>' + esc(l.name) + ' · ' + esc(role) + esc(age + fate) + '</span><span class="status ok">' + hearts(l.mood) + '</span></div>';
    });
    return (
      '<section class="screen">' +
      '<div class="back-row"><h2 class="banner">' + esc(run.cityName.toUpperCase()) + '</h2><button class="chip-btn" data-action="play">Back</button></div>' +
      '<div class="panel map-panel">' + svg + '</div>' +
      '<p class="muted">Districts get safer when you save people and win fights there, and slide back when you’re busy elsewhere. A safe city raises your City rating. A lost district fights back.</p>' +
      '<div class="roster">' + ds.map((d) => '<div><span>' + esc(d.name) + '</span><span class="dbar"><i style="width:' + Math.round(d.safety) + '%;background:' + SAFE_COLOR(d.safety) + '"></i></span></div>').join('') + '</div>' +
      '<span class="label">People on your block</span><div class="roster">' + locals.join('') + '</div>' +
      '</section>'
    );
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
    const rels = run.rels.map((r) => '<div><span>' + esc(r.alias ? r.alias + ' (' + r.name + ')' : r.name) + ' · ' + esc(r.kin || r.role) + '</span><span class="status ' + r.status + '">' + (r.status === 'ok' ? 'bond ' + Math.round(r.bond) : r.status) + '</span></div>');
    const traits = E.traitLabels(run);
    const perks = run.perks.map((id) => E.perkDef(id)).filter(Boolean).map((p) => '<div><span>' + esc(p.name) + '</span><span class="status ok">' + (p.power ? 'signature' : 'perk') + '</span></div>');
    const job = HC.world.JOBS.find((j) => j.id === run.job.id) || {};
    const arcSteps = HC.events.deck.filter((e) => e.origin === run.hero.origin && e.step).reduce((m, e) => Math.max(m, e.step), 0);
    const life = [
      '<div><span>Origin story</span><span class="status ' + (run.arc.done ? 'reformed' : 'active') + '">' + (run.arc.done ? 'complete' : 'chapter ' + run.arc.step + ' of ' + arcSteps) + '</span></div>',
      '<div><span>Day job: ' + esc(job.label || 'none') + (run.job.status === 'ok' && job.ranks ? ' (' + esc(job.ranks[run.job.level] || '') + ')' : '') + '</span><span class="status ' + (run.job.status === 'ok' ? 'ok' : 'left') + '">' + (run.job.status === 'ok' ? 'employed' : run.job.status) + '</span></div>',
      '<div><span>Secret: ' + esc((HC.world.SECRETS.find((x) => x.id === run.secret) || {}).label || '') + '</span><span class="status jailed">hidden</span></div>',
      '<div><span>City: ' + esc((HC.world.CITY_TYPES.find((c) => c.id === run.cityType) || {}).label || '') + '</span><span class="status ok">home</span></div>',
    ];
    const team = run.team ? run.team.members.map((m) => '<div><span>' + esc(m.alias) + ' · ' + esc(m.power) + '</span><span class="status ' + (m.status === 'ok' ? 'ok' : m.status === 'traitor' ? 'active' : m.status) + '">' + (m.status === 'ok' ? 'bond ' + Math.round(m.bond) : m.status) + '</span></div>') : [];
    const rivals = run.rivals.map((r) => '<div><span>' + (r.id === run.nemesis ? '★ ' : '') + esc(E.rivalFull(r)) + ' · ' + r.encounters + (r.encounters === 1 ? ' fight' : ' fights') + '</span><span class="status ' + r.status + '">' + r.status + '</span></div>');
    const sponsors = run.sponsors.filter((s) => s.active).map((s) => '<div><span>' + esc(s.brand) + ' · $' + s.pay + 'k</span><span class="status ok">' + Math.max(1, Math.round(s.left / 4)) + ' yr left</span></div>');
    const inj = run.injuries.map((i) => '<div><span>' + esc(i.word + ' ' + i.part) + '</span><span class="status ' + (i.chronic ? 'dead' : 'active') + '">' + (i.chronic ? 'permanent' : 'healing') + '</span></div>');
    return (
      '<section class="screen">' +
      '<div class="back-row"><h2 class="banner">TRADING CARD</h2><button class="chip-btn" data-action="play">Back</button></div>' +
      '<div class="card-stage"><div class="tcard' + (ui.cardFlipped ? ' flipped' : '') + '" data-action="flip">' +
      '<div class="face front ht-' + (E.eraFor(run).id === 'grim' ? 'night' : E.eraFor(run).id === 'golden' ? 'yellow' : 'cyan') + '">' +
      '<h2>' + esc(run.hero.heroName.toUpperCase()) + '</h2>' +
      '<div class="pic">' + HC.art.hero(run.hero.costume, { initial: run.hero.heroName, wear: E.wearOf(run) }) + '</div>' +
      '<div class="nameplate"><span class="label">' + esc(power.label) + ' · ' + esc(origin.label) + '</span><span>' + esc(run.flags.unmasked ? run.hero.name : 'Secret identity') + ' · Age ' + run.age + '</span></div>' +
      '</div>' +
      '<div class="face back">' +
      '<h3>' + esc(run.hero.heroName) + '</h3>' +
      statline('Power', run.stats.power, 'var(--red)') + statline('Wits', run.stats.wits, 'var(--cyan)') + statline('Charm', run.stats.charm, 'var(--magenta)') +
      '<div class="stat-grid">' +
      [['Saves', fmt(c.saves)], ['Lost', c.casualties], ['Wins', c.fightsWon], ['Losses', c.fightsLost], ['Bones', c.bones], ['Scandals', c.scandals], ['Jailed', c.rivalsJailed], ['Reformed', c.rivalsReformed], ['Pressers', c.press], ['Near deaths', c.nearDeaths]]
        .map(([k, v]) => '<div><span>' + k + '</span><b>' + v + '</b></div>').join('') +
      '</div>' +
      '<span class="label">Reputation</span>' + (traits.length ? '<div class="tags">' + traits.map((t) => '<span class="tag sig">' + esc(t.label) + '</span>').join('') + '</div>' : '<p class="muted">Still finding out who you are.</p>') +
      (E.ambitionOf(run) ? '<span class="label">Ambition</span><div class="roster"><div><span>' + esc(E.ambitionOf(run).label) + ': ' + esc(E.ambitionOf(run).progress(run)) + '</span><span class="status ' + (E.ambitionOf(run).test(run) ? 'ok' : 'active') + '">' + (E.ambitionOf(run).test(run) ? 'on track' : 'not yet') + '</span></div></div>' : '') +
      '<span class="label">Gear</span>' + roster((run.gear || []).map((g) => '<div><span>' + esc(E.gearDef(g.id).name) + '</span><span class="status ' + (g.broken ? 'dead' : 'ok') + '">' + (g.broken ? (g.uses === 0 ? 'used up' : 'broken') : 'ready') + '</span></div>')) +
      '<span class="label">Perks</span>' + roster(perks) +
      '<span class="label">Life</span>' + roster(life) +
      '<span class="label">Rogues gallery</span>' + roster(rivals) +
      '<span class="label">People</span>' + roster(rels) +
      (run.team ? '<span class="label">' + esc(run.team.name.replace(/^the /, 'The ')) + (run.team.active ? ' · morale ' + Math.round(run.team.morale) : ' · disbanded') + '</span>' + roster(team) : '') +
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
    const wear = rec.wear || null;
    const portrait = HC.art.hero(rec.costume, { initial: rec.heroName, gray: !['plaque', 'campaign'].includes(doc.format), bg: '#8fe0f0', wear });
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
    if (doc.format === 'wanted') {
      return (
        '<div class="final-wrap">' + stamp + '<div class="wanted">' +
        '<div class="mast">' + (rec.fate === 'prison' ? 'CONVICTED' : 'WANTED') + '</div>' +
        '<div class="mugshot">' + portrait + '<span class="board">' + esc(rec.heroName.toUpperCase()) + ' \u00B7 ' + esc(String(rec.endYear)) + '</span></div>' +
        '<h2>' + esc(doc.headline) + '</h2><p class="sub">' + esc(doc.subhead) + '</p>' +
        '<div class="body">' + paras + q + '</div>' + ledger + ai + '</div></div>'
      );
    }
    if (doc.format === 'campaign') {
      return (
        '<div class="final-wrap">' + stamp + '<div class="campaign">' +
        '<div class="mast">ELECTION NIGHT</div><div class="stars">\u2605 \u2605 \u2605</div>' + portrait +
        '<h2>' + esc(doc.headline) + '</h2><p class="sub">' + esc(doc.subhead) + '</p>' +
        '<div class="body">' + paras + q + '</div>' + ledger + ai + '</div></div>'
      );
    }
    if (doc.format === 'mystery') {
      return (
        '<div class="final-wrap">' + stamp + '<div class="paper-doc mystery">' +
        '<div class="mast">' + esc(doc.paper) + '</div>' +
        '<div class="dateline"><span>Special Edition</span><span>' + esc(doc.dateline) + '</span><span>' + esc(doc.price) + '</span></div>' +
        '<h2>' + esc(doc.headline) + '</h2><div class="sub">' + esc(doc.subhead) + '</div>' +
        '<div class="photo-row"><div class="missing">' + portrait + '<span>MISSING</span></div><div style="display:grid;gap:8px">' + paras.split('</p>')[0] + '</p></div></div>' +
        paras.split('</p>').slice(1).join('</p>') + q + ledger + ai + '</div></div>'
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
    const { rec, earned, achievements } = HC.meta.recordRun(ui.meta, run, doc);
    HC.meta.clearRun();
    ui.final = { doc, rec, earned, achievements: achievements || [], successor: HC.meta.successorWorld(ui.meta, run) };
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
      rookieRow(f.rec) +
      (f.achievements.length ? '<div class="panel achv">' + f.achievements.map((a) => '<div><span class="tag sig">ACHIEVEMENT</span><strong>' + esc(a.name) + '</strong><small>' + esc(a.desc) + '</small>' + a.unlocked.map((u) => '<span class="tag good">UNLOCKED ' + esc(u.toUpperCase()) + '</span>').join('') + '</div>').join('') + '</div>' : '') +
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

  function rookieRow(rec) {
    if (!rec.wear) return '';
    return (
      '<div class="rookie-row"><figure>' + HC.art.hero(rec.costume, { initial: rec.heroName, wear: { age: rec.rookieAge || 20 }, cls: 'mini' }) + '<figcaption>Issue #1 \u00B7 age ' + (rec.rookieAge || '') + '</figcaption></figure>' +
      '<figure>' + HC.art.hero(rec.costume, { initial: rec.heroName, wear: rec.wear, cls: 'mini' }) + '<figcaption>Final issue \u00B7 age ' + rec.age + '</figcaption></figure></div>'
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
            '<button class="hall-item" data-action="hallview" data-i="' + i + '">' + HC.art.hero(h.costume, { initial: h.heroName, gray: h.fate === 'died', cls: 'mini', wear: h.wear }) +
            '<span class="meta"><span style="display:flex;justify-content:space-between;align-items:baseline;gap:6px"><strong>' + esc(h.heroName) + '</strong><span class="g">' + esc(h.grade) + '</span></span>' +
            '<small>' + h.startYear + '–' + h.endYear + ' · ' + (FATE_LABEL[h.fate] || 'Retired') + ' at ' + h.age + (h.daily ? ' · Daily' : '') + '</small></span></button>').join('') +
          '</div>'
        : '<div class="panel empty"><h3>Empty shelf</h3><p>Finish a career and your hero’s final issue will be filed here.</p></div>') +
      '<h3 class="section-title">Achievements</h3><div class="panel achv-list">' +
      HC.world.ACHIEVEMENTS.map((a) => {
        const got = ui.meta.achievements[a.id];
        const un = a.unlocks ? Object.values(a.unlocks).flat().map((id) => ((HC.data.ORIGINS.find((o) => o.id === id) || HC.data.POWERS.find((o) => o.id === id) || HC.world.MODES.find((o) => o.id === id)) || {}).label).join(', ') : '';
        return '<div class="' + (got ? 'got' : '') + '"><strong>' + (got ? '\u2605 ' : '\u2606 ') + esc(a.name) + '</strong><small>' + esc(a.desc) + (un ? ' Unlocks: ' + esc(un) + '.' : '') + '</small></div>';
      }).join('') + '</div>' +
      (days.length ? '<h3 class="section-title">Daily issues</h3><div class="panel" style="padding:10px 12px"><div class="daily-list">' + days.map(([d, sc]) => '<div><span>' + d + '</span><b>' + fmt(sc) + '</b></div>').join('') + '</div></div>' : '') +
      '</section>'
    );
  }
  const FATE_LABEL = { died: 'Died', retired: 'Retired', villain: 'Turned villain', prison: 'Imprisoned', vanished: 'Vanished', mayor: 'Elected mayor', depowered: 'Lost powers' };
  function hallViewScreen() {
    const rec = ui.hallRec;
    return (
      '<section class="screen">' +
      '<div class="back-row"><h2 class="banner">' + esc(rec.heroName.toUpperCase()) + '</h2><button class="chip-btn" data-action="hall">Back</button></div>' +
      docHtml(rec.doc, rec) + rookieRow(rec) +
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
      '<h3>Claude features</h3>' +
      '<p class="small-print">The game works fully offline. With an Anthropic API key, Claude can rewrite each Final Issue in the voice of the era\u2019s newspaper and write one-off wildcard issues about your hero. The key stays on this device and is sent only to api.anthropic.com.</p>' +
      '<label class="field"><span class="label">Anthropic API key</span><input id="in-key" type="password" autocomplete="off" placeholder="sk-ant-…" value="' + esc(st.apiKey) + '"></label>' +
      '<label class="toggle"><input type="checkbox" id="in-aiauto"' + (st.aiAuto ? ' checked' : '') + '> Rewrite every Final Issue automatically</label>' +
      '<label class="toggle"><input type="checkbox" id="in-wild"' + (st.wildcards ? ' checked' : '') + '> Wildcard issues: once per career, Claude writes an issue just for your hero</label>' +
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
    '<p><b>Each issue jumps a year or two</b> through your hero’s life, so a full career is about 30 to 40 choices. Read the panel, pick a choice. The tags hint at what a choice affects: <span class="tag good">+CITY</span> is good for you, <span class="tag bad">+STRESS</span> is bad, and <span class="tag risk">RISKY</span> means it depends on the dice and your stats.</p>' +
    '<p><b>Watch the meters.</b> City, Press and Gov are your three approval ratings, and they don’t always agree. Body is your health; the hatched part is capacity lost to age and permanent injuries. Stress at 100 means a breakdown. ID risk at 100 means the world learns who you are.</p>' +
    '<p><b>Your hero is yours.</b> Your origin has its own storyline that unfolds across your career. Your power gives you a <span class="tag sig">SIGNATURE</span> option in many crises, and a drawback. Your city, your secret and your day job each bring their own events.</p>' +
    '<p><b>Choices come back.</b> Who you spare, who you lie to and who you ignore can return years later. Your choices also build a reputation (merciful or ruthless, honest or scheming, showboat or shadow, team player or lone wolf) that opens and closes doors.</p>' +
    '<p><b>Villains learn.</b> Beat one the same way twice and they\u2019ll be <span class="tag risk">READY</span> for it. Villains who beat you get stronger.</p>' +
    '<p><b>Sagas.</b> Every six to nine issues a saga begins: two to five issues in a row with no time passing between them, inspired by the great comic book storylines. What you choose in one part changes the next.</p>' +
    '<p><b>Your cast matters.</b> Early on you pick who is in your corner. A student, mentor, ally, team or police contact can offer a <span class="tag team">TEAM-UP</span> in a crisis, and the closer you are (the hearts), the better it goes. Neglected students can turn on you. The rival who keeps coming back becomes your <b>nemesis</b>: they escape more, fight harder and go after the people you love.</p>' +
    '<p><b>Some choices are playable.</b> A choice tagged <span class="tag play">PLAY IT</span> becomes a quick fight, rescue, investigation or chase. How well you play sets your odds. You can always just roll the dice instead.</p>' +
    '<p><b>Two alarms.</b> Sometimes two emergencies hit at once and you can only answer one. The other plays out without you, and it makes the paper.</p>' +
    '<p><b>Goals.</b> Pick an ambition when you create your hero, and take on challenges mid-career for rewards. Gear from the workshop and the HQ armory adds <span class="tag gearT">GEAR</span> options, and can break. The MAP shows how safe each district is and the people on your block, who grow and change with you.</p>' +
    '<p><b>Level up.</b> A few times per career you pick one of three perks. Spend money on your hideout (HQ). About every twelve issues, a three-part crossover event hits the city.</p>' +
    '<p><b>Nothing heals completely.</b> Bad breaks can become permanent. Sponsors pay, but read the clause.</p>' +
    '<p><b>Retcons</b> undo your last choice, once per hero. Earn more with a good legacy grade.</p>' +
    '<p><b>Every career ends</b>: in death, retirement, prison, the mayor\u2019s office, a heel turn, or somewhere nobody can find you, with a Final Issue written from your life. Achievements unlock new origins, powers and challenge modes. Your next hero lives in the same world, years later, with the statues, mentors and villains you left behind. If your sidekick is loyal, they can take up the mantle.</p>' +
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
    if (scr !== 'play' && scr !== 'game') delete document.body.dataset.genre;
    if (!['play', 'press', 'card', 'longbox', 'perk', 'hq', 'map', 'game'].includes(scr)) document.body.dataset.era = ui.final ? E.eraOf(ui.final.rec.endYear).id : 'golden';
    const html =
      scr === 'title' ? titleScreen()
        : scr === 'setup' ? setupScreen()
          : scr === 'play' ? playScreen()
            : scr === 'press' ? pressScreen()
              : scr === 'card' ? cardScreen()
                : scr === 'perk' ? perkScreen()
                : scr === 'hq' ? hqScreen()
                : scr === 'map' ? mapScreen()
                : scr === 'game' ? gameScreen()
                : scr === 'longbox' ? longboxScreen()
                  : scr === 'final' ? finalScreen()
                    : scr === 'hall' ? hallScreen()
                      : scr === 'hallview' ? hallViewScreen()
                        : settingsScreen();
    app().innerHTML = html;
    document.body.classList.toggle('no-motion', motionOff());
  }

  function go(screen) {
    const layer = document.querySelector('.bursts');
    if (layer) layer.innerHTML = '';
    clearTimeout(ui.burstTimer);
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
      case 'continue': ui.turnAnim = true; return go('play');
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
      case 'job': ui.pick.jobId = el.dataset.id; return render();
      case 'ambition': ui.pick.ambitionId = el.dataset.id; return render();
      case 'gm': return gameMove(el.dataset.v);
      case 'gamego': return gameCommit();
      case 'gamedone': return gameFinish(true);
      case 'gameskip': return gameFinish(false);
      case 'map': return go('map');
      case 'buygear':
        if (E.buyGear(ui.run, el.dataset.id)) { saveRun(); buzz(30); render(); showBursts([{ text: 'NEW GEAR!', kind: 'money' }]); }
        return;
      case 'fixgear':
        if (E.repairGear(ui.run, el.dataset.id)) { saveRun(); render(); }
        return;
      case 'mode': {
        const id = el.dataset.id;
        ui.pick.mods = ui.pick.mods.includes(id) ? ui.pick.mods.filter((m) => m !== id) : ui.pick.mods.concat(id);
        return render();
      }
      case 'perks': {
        const layer = document.querySelector('.bursts');
        if (layer) layer.innerHTML = '';
        return go('perk');
      }
      case 'pickperk':
        E.pickPerk(ui.run, el.dataset.id);
        saveRun();
        showBursts([{ text: E.perkDef(el.dataset.id).name.toUpperCase() + '!', kind: 'good' }]);
        ui.screen = 'play';
        return nextIssue();
      case 'hq': return go('hq');
      case 'buyhq':
        if (E.buyHq(ui.run, el.dataset.id)) {
          saveRun();
          buzz(30);
          render();
          showBursts([{ text: 'UPGRADED!', kind: 'money' }]);
        }
        return;
      case 'costume': ui.setup.costume = E.rollCostume(HC.rngFromString(ui.setup.seed + Math.random()), ui.setup.costume.species || 'human'); return render();
      case 'species': {
        const keep = ui.setup.costume;
        const fresh = E.rollCostume(HC.rngFromString(ui.setup.seed + ':' + el.dataset.id), el.dataset.id);
        ui.setup.costume = Object.assign({}, keep, { species: el.dataset.id, skin: fresh.skin });
        return render();
      }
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
      case 'pressdone':
        ui.pressResult = null;
        ui.press = null;
        if (ui.run.pendingPerk) return go('perk');
        ui.screen = 'play';
        return nextIssue();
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
        ui.meta.settings.wildcards = document.getElementById('in-wild').checked;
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
    if (saved && saved.v === 3 && !saved.over) ui.run = saved;
    if (ui.run && ui.run.pendingPerk && ui.run.result) ui.screen = 'title';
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
