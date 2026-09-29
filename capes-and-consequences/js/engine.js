// Simulation core. No DOM in here: the UI calls startTurn / choose / retire
// and renders whatever the run object says. Everything random goes through
// the run's own seeded RNG, so a seed plus the same choices replays exactly.
(function (HC) {
  'use strict';

  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const APPR = ['city', 'media', 'gov'];
  const SEASONS = ['Winter', 'Spring', 'Summer', 'Fall'];
  // Each issue jumps ahead a year or two (in seasons), so a full career is
  // roughly 30 choices. Time still ticks season by season underneath.
  const JUMPS = [4, 5, 6, 6, 7, 8];
  // Cooldowns in events.js are written in seasons; convert to issues.
  const cooldownIssues = (cd) => Math.max(3, Math.round((cd != null ? cd : 10) / 2));

  // ---------- eras ----------
  const ERAS = [
    { id: 'golden', label: 'Golden Age', to: 1979, drift: { city: 60, media: 58, gov: 58 }, payMult: 1, exposureMult: 0.8, apprMult: 1.2,
      paper: 'The Daily Clarion' },
    { id: 'grim', label: 'Grim ’n’ Gritty', to: 1999, drift: { city: 45, media: 38, gov: 35 }, payMult: 1.6, exposureMult: 1, apprMult: 0.9,
      paper: 'The Evening Sentinel' },
    { id: 'cinematic', label: 'Cinematic Universe', to: Infinity, drift: { city: 52, media: 55, gov: 45 }, payMult: 2.6, exposureMult: 1.5, apprMult: 1,
      paper: 'Clarion Digital' },
  ];
  function eraOf(year) {
    return ERAS.find((e) => year <= e.to);
  }

  // ---------- costume ----------
  const SUITS = ['#e4222b', '#1a9fd8', '#2fae4d', '#6d2ea3', '#16120f', '#ff7a1a', '#d6307c', '#f3efe4', '#0e5a8a'];
  const TRIMS = ['#ffd21f', '#f3efe4', '#16120f', '#e4222b', '#1a9fd8', '#8fe0f0'];
  const SKINS = ['#f2c7a5', '#e0a878', '#c68652', '#8d5a36', '#5e3a22', '#f7d9c4'];
  const HAIRS = ['#16120f', '#5a3a1e', '#c9a14a', '#b8401f', '#e8e2d4', '#3a2a1a'];

  function rollCostume(rng) {
    return {
      suit: rng.pick(SUITS), trim: rng.pick(TRIMS), skin: rng.pick(SKINS), hair: rng.pick(HAIRS),
      hairStyle: rng.int(0, 5), emblem: rng.int(0, 5), mask: rng.pick([0, 0, 1, 1, 2, 3]),
      face: rng.int(0, 2), pattern: rng.int(0, 3), cape: rng.chance(0.5),
    };
  }

  // ---------- setup ----------
  function rollSetup(seed) {
    const d = HC.data;
    const rng = HC.rngFromString('setup:' + seed);
    const powers = rng.shuffle(d.POWERS).slice(0, 3).map((p) => ({ ...p, heroName: HC.names.heroName(rng, p) }));
    return {
      seed,
      name: HC.names.person(rng),
      origins: rng.shuffle(d.ORIGINS).slice(0, 3),
      powers,
      costume: rollCostume(rng),
      cityName: rng.pick(d.CITIES),
      startYear: 1958 + rng.int(0, 14),
      startAge: rng.int(18, 22),
    };
  }

  function createRun(setup, pick, world) {
    world = world || {};
    const d = HC.data;
    const origin = d.ORIGINS.find((o) => o.id === pick.originId) || setup.origins[0];
    const power = d.POWERS.find((p) => p.id === pick.powerId) || setup.powers[0];
    const startYear = world.startYear || setup.startYear;
    const run = {
      v: 2,
      id: 'run' + HC.hashString(setup.seed + ':' + Date.now()).toString(36),
      seed: setup.seed,
      daily: !!world.daily,
      rng: HC.hashString('run:' + setup.seed),
      hero: {
        name: pick.name || setup.name,
        heroName: pick.heroName || power.heroName || power.names[0],
        power: power.id,
        origin: origin.id,
        costume: world.costume || setup.costume,
        successorOf: world.successorOf || null,
      },
      cityName: world.cityName || setup.cityName,
      startYear, startAge: world.startAge || setup.startAge,
      turn: 0, issue: 0, lastJump: 0, year: startYear, age: world.startAge || setup.startAge, season: 0,
      stats: { power: origin.power, wits: origin.wits, charm: origin.charm },
      appr: { city: origin.city || 50, media: origin.media || 50, gov: origin.gov || 50 },
      body: 100, burnout: 10, cash: origin.cash, exposure: origin.exposure,
      injuries: [], rels: [], rivals: [], sponsors: [],
      flags: {}, cooldowns: {}, seen: {}, queue: [],
      counters: {
        saves: 0, casualties: 0, fightsWon: 0, fightsLost: 0, bones: 0, scandals: 0, nearDeaths: 0,
        press: 0, rivalsJailed: 0, rivalsReformed: 0, rivalsKilled: 0, sponsorsSigned: 0,
        sponsorsBroken: 0, kidnappings: 0, surgeries: 0, peakAppr: 50, earned: 0,
      },
      log: [], issues: {},
      current: null, result: null, pendingPress: null,
      snapshot: null, retconUsed: false, over: null,
      legacy: world.legacy || {},
    };
    const rng = HC.makeRng(run);
    // Everyone starts with somebody at home.
    const famRole = rng.pick(['mother', 'father', 'grandmother', 'older brother', 'younger sister']);
    addRel(run, rng, 'family', { name: rng.pick(HC.data.FIRST) + ' ' + run.hero.name.split(' ').slice(-1)[0], kin: famRole });
    // Inherited state for sidekick successors.
    if (world.inherit) {
      const inh = world.inherit;
      APPR.forEach((k) => (run.appr[k] = clamp(Math.round(50 + (inh.appr[k] - 50) * 0.5), 0, 100)));
      run.rivals = inh.rivals.map((r) => ({ ...r, grudge: clamp(r.grudge + 10, 0, 100) }));
      if (inh.mentor) addRel(run, rng, 'mentor', inh.mentor);
      run.flags.successor = true;
      run.stats.power = Math.max(run.stats.power, 55);
    }
    run.queue.push({ id: world.inherit ? 'successor_origin' : 'origin' });
    return run;
  }

  // ---------- relationships ----------
  let relSeq = 0;
  function addRel(run, rng, role, opts) {
    opts = opts || {};
    const rel = {
      id: 'r' + (run.rels.length + 1) + '_' + (relSeq++ % 1000),
      role,
      name: opts.name || HC.names.person(rng),
      alias: opts.alias || (role === 'sidekick' ? rng.pick(HC.data.SIDEKICK_NAMES) : null),
      kin: opts.kin || null,
      bond: opts.bond != null ? opts.bond : role === 'family' ? 65 : role === 'partner' ? 62 : 50,
      status: 'ok',
      since: run.turn,
      legacyId: opts.legacyId || null,
    };
    run.rels.push(rel);
    return rel;
  }
  const alive = (run) => run.rels.filter((r) => r.status === 'ok' || r.status === 'kidnapped');
  const relOf = (run, role) => run.rels.find((r) => r.role === role && r.status === 'ok');
  const relLabel = (rel) => (rel ? (rel.role === 'sidekick' && rel.alias ? rel.alias : rel.name.split(' ')[0]) : 'them');

  // ---------- rivals ----------
  function makeVillain(run, rng, opts) {
    opts = opts || {};
    const style = opts.style || rng.pick(HC.data.VILLAIN_STYLES);
    const taken = run.rivals.map((r) => r.name);
    return {
      id: 'v' + rng.int(10000, 99999),
      name: opts.name || HC.names.villainName(rng, taken),
      realName: opts.realName || HC.names.person(rng),
      style: style.id,
      power: opts.power || rng.int(style.power[0], style.power[1]),
      grudge: opts.grudge != null ? opts.grudge : rng.int(10, 30),
      status: 'active',
      age: opts.age || rng.int(24, 45),
      encounters: 0, heroWins: 0, heroLosses: 0,
      origin: opts.origin || null,
      legacyOf: opts.legacyOf || null,
      since: run.turn,
    };
  }
  const activeRivals = (run) => run.rivals.filter((r) => r.status === 'active');

  // ---------- injuries ----------
  const PARTS = ['knee', 'shoulder', 'ribs', 'back', 'wrist', 'jaw', 'ankle', 'hip', 'collarbone', 'hand'];
  const SEV = {
    minor: { lvl: 1, word: 'bruised', dmg: 10, heal: [1, 2], chronic: 0 },
    major: { lvl: 2, word: 'broken', dmg: 25, heal: [3, 4], chronic: 0.25 },
    severe: { lvl: 3, word: 'shattered', dmg: 40, heal: [5, 6], chronic: 0.55 },
  };
  function injure(run, rng, sev, res, part) {
    const s = SEV[sev] || SEV.minor;
    const p = part || rng.pick(PARTS);
    const inj = { part: p, sev: s.lvl, word: s.word, left: rng.int(s.heal[0], s.heal[1]), chronic: false, turn: run.turn };
    run.injuries.push(inj);
    run.body -= s.dmg;
    if (s.lvl >= 2) run.counters.bones++;
    res.deltas.body = (res.deltas.body || 0) - s.dmg;
    res.bursts.push({ text: s.lvl >= 3 ? 'CRUNCH!' : s.lvl === 2 ? 'CRACK!' : 'OOF!', kind: 'injury' });
    res.notes.push(cap(s.word) + ' ' + p + '.');
    logIt(run, cap(s.word) + ' ' + p + ' ' + (res.where ? 'at ' + res.where : 'in the line of duty') + '.', 'injury', s.lvl * 2);
    if (s.lvl === 3) markIssue(run, 'HOSPITALIZED!');
  }
  const chronicCount = (run) => run.injuries.filter((i) => i.chronic).length;
  function maxBody(run) {
    return clamp(Math.round(100 - chronicCount(run) * 12 - Math.max(0, run.age - 34) * 2.2), 12, 100);
  }

  // ---------- logging ----------
  function logIt(run, text, kind, weight) {
    run.log.push({ t: run.issue, y: run.year, a: run.age, text, kind: kind || 'event', w: weight || 1 });
  }
  function markIssue(run, stamp, title) {
    const cur = run.issues[run.issue] || {};
    run.issues[run.issue] = { stamp: stamp || cur.stamp, title: title || cur.title || (run.current && run.current.title) };
  }
  const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);

  // ---------- helpers for event conditions ----------
  function helpers(run) {
    return {
      age: run.age, year: run.year, era: eraOf(run.year).id, turn: run.turn,
      has: (role) => !!relOf(run, role),
      rel: (role) => relOf(run, role),
      rivals: activeRivals(run).length,
      jailed: run.rivals.filter((r) => r.status === 'jailed').length,
      sponsors: run.sponsors.filter((s) => s.active).length,
      clause: (c) => run.sponsors.some((s) => s.active && s.clause === c),
      chronic: chronicCount(run),
      hurt: run.injuries.some((i) => !i.chronic),
      flag: (f) => !!run.flags[f],
      appr: apprAvg(run),
      married: !!run.flags.married,
    };
  }
  function apprAvg(run) {
    return Math.round((run.appr.city + run.appr.media + run.appr.gov) / 3);
  }

  // ---------- binding event needs to concrete characters ----------
  function bindNeeds(run, rng, ev, carry) {
    const ctx = Object.assign({}, carry || {});
    ctx.place = ctx.place || rng.pick(HC.data.PLACES);
    ctx.civ = ctx.civ || HC.names.person(rng);
    for (const need of ev.needs || []) {
      if (ctx[need]) continue;
      switch (need) {
        case 'rival': {
          const act = activeRivals(run).filter(ev.rivalFilter || (() => true));
          if (!act.length) return null;
          ctx.rival = rng.weighted(act, (r) => 10 + r.grudge).id;
          break;
        }
        case 'jailedRival': {
          const j = run.rivals.filter((r) => r.status === 'jailed');
          if (!j.length) return null;
          ctx.rival = rng.pick(j).id;
          break;
        }
        case 'newVillain':
          ctx.villain = makeVillain(run, rng);
          break;
        case 'returning': {
          const pool = (run.legacy.returning || []).filter((r) => !run.rivals.some((x) => x.id === r.id));
          if (!pool.length) return null;
          ctx.villain = { ...rng.pick(pool), status: 'active', encounters: 0, heroWins: 0, heroLosses: 0, since: run.turn };
          break;
        }
        case 'loved': {
          const l = run.rels.filter((r) => r.status === 'ok' && r.role !== 'mentor');
          if (!l.length) return null;
          ctx.rel = rng.pick(l).id;
          break;
        }
        case 'kidnapped': {
          const k = run.rels.find((r) => r.status === 'kidnapped');
          if (!k) return null;
          ctx.rel = k.id;
          break;
        }
        case 'offer':
          ctx.offer = HC.names.sponsorOffer(rng, run);
          break;
        case 'sponsor': {
          const s = run.sponsors.filter((x) => x.active && (!ev.clause || x.clause === ev.clause));
          if (!s.length) return null;
          ctx.sponsor = rng.pick(s).id;
          break;
        }
        case 'expiring': {
          const s = run.sponsors.find((x) => x.active && x.left <= 6);
          if (!s) return null;
          ctx.sponsor = s.id;
          break;
        }
        default: {
          // relationship role: sidekick, partner, family, mentor, child
          const r = relOf(run, need);
          if (!r) return null;
          ctx.rel = ctx.rel || r.id;
          ctx['rel_' + need] = r.id;
        }
      }
    }
    return ctx;
  }

  // Cheap check, without touching the dice, that an event's needs can be met.
  function needsOk(run, ev) {
    for (const need of ev.needs || []) {
      switch (need) {
        case 'rival':
          if (!activeRivals(run).filter(ev.rivalFilter || (() => true)).length) return false;
          break;
        case 'jailedRival':
          if (!run.rivals.some((r) => r.status === 'jailed')) return false;
          break;
        case 'returning':
          if (!(run.legacy.returning || []).some((r) => !run.rivals.some((x) => x.id === r.id))) return false;
          break;
        case 'loved':
          if (!run.rels.some((r) => r.status === 'ok' && r.role !== 'mentor')) return false;
          break;
        case 'kidnapped':
          if (!run.rels.some((r) => r.status === 'kidnapped')) return false;
          break;
        case 'sponsor':
          if (!run.sponsors.some((x) => x.active && (!ev.clause || x.clause === ev.clause))) return false;
          break;
        case 'expiring':
          if (!run.sponsors.some((x) => x.active && x.left <= 6)) return false;
          break;
        case 'newVillain':
        case 'offer':
          break;
        default:
          if (!relOf(run, need)) return false;
      }
    }
    return true;
  }

  // Resolve {tokens} in event text.
  function fill(run, text, ctx) {
    if (!text) return '';
    const rival = ctx && ctx.rival && run.rivals.find((r) => r.id === ctx.rival);
    const villain = ctx && ctx.villain;
    const rel = ctx && ctx.rel && run.rels.find((r) => r.id === ctx.rel);
    const sponsor = ctx && ctx.sponsor && run.sponsors.find((s) => s.id === ctx.sponsor);
    const offer = ctx && ctx.offer;
    const power = HC.data.POWERS.find((p) => p.id === run.hero.power);
    const legacy = run.legacy || {};
    const clauseLabel = (id) => (HC.data.CLAUSES.find((c) => c.id === id) || {}).label || '';
    const map = {
      hero: run.hero.heroName,
      name: run.hero.name,
      first: run.hero.name.split(' ')[0],
      city: run.cityName,
      place: ctx && ctx.place,
      civ: ctx && ctx.civ,
      rival: rival ? rival.name : villain ? villain.name : 'the villain',
      rivalReal: rival ? rival.realName : villain ? villain.realName : '',
      villain: villain ? villain.name : rival ? rival.name : 'the villain',
      villainStyle: villain ? (HC.data.VILLAIN_STYLES.find((s) => s.id === villain.style) || {}).line : '',
      rel: relLabel(rel),
      relFull: rel ? rel.name : '',
      kin: rel ? rel.kin || rel.role : '',
      sidekick: relLabel(relOf(run, 'sidekick')),
      partner: relLabel(relOf(run, 'partner')),
      mentor: relLabel(relOf(run, 'mentor')),
      family: relLabel(relOf(run, 'family')),
      child: relLabel(relOf(run, 'child')),
      sponsor: sponsor ? sponsor.brand : offer ? offer.brand : 'your sponsor',
      pay: offer ? '$' + offer.pay * 4 + 'k' : sponsor ? '$' + sponsor.pay * 4 + 'k' : '',
      clause: offer ? clauseLabel(offer.clause) : sponsor ? clauseLabel(sponsor.clause) : '',
      years: offer ? Math.round(offer.seasons / 4) : '',
      power: power ? power.label.toLowerCase() : 'powers',
      sfx: power ? power.sfx : 'POW!',
      year: run.year, age: run.age, career: Math.floor(run.turn / 4),
      statue: legacy.statue ? legacy.statue.heroName : '',
      legend: legacy.mentor ? legacy.mentor.heroName : legacy.statue ? legacy.statue.heroName : '',
      fallen: legacy.fallen ? legacy.fallen.heroName : '',
      predecessor: run.hero.successorOf ? run.hero.successorOf.heroName : '',
    };
    return text.replace(/\{(\w+)\}/g, (m, k) => (map[k] != null && map[k] !== '' ? map[k] : m));
  }

  // ---------- choice odds ----------
  function chanceOf(run, check, ctx, shaky) {
    let diff = check.diff;
    if (diff === 'rival') {
      const r = ctx.rival ? run.rivals.find((x) => x.id === ctx.rival) : ctx.villain;
      diff = r ? r.power + (check.mod || 0) : 60;
    }
    const stat = run.stats[check.stat] || 50;
    let p = 0.55 + (stat - diff) / 80;
    if (check.stat === 'power') {
      p += (run.body - 60) / 250;
      p -= chronicCount(run) * 0.04;
      if (run.age > 40) p -= (run.age - 40) * 0.01;
    }
    if (check.stat === 'charm') p += (run.appr.media - 50) / 300;
    if (run.burnout >= 70) p -= 0.08;
    if (shaky) p -= 0.12;
    if (run.flags.team && check.stat === 'power') p += 0.06;
    return clamp(p, 0.05, 0.95);
  }

  // Short hints derived from a choice's effects. Direction only, never numbers.
  const TAGS = [
    ['approval', 'ALL'], ['city', 'CITY'], ['media', 'PRESS'], ['gov', 'GOV'], ['body', 'BODY'],
    ['burnout', 'STRESS', true], ['cash', '$'], ['exposure', 'ID', true], ['power', 'POWER'],
    ['wits', 'WITS'], ['charm', 'CHARM'], ['bond', 'BOND'], ['bondAll', 'BOND'], ['saves', 'SAVES'],
  ];
  function tagsFor(fx) {
    if (!fx) return [];
    const out = [];
    for (const [k, label, inverted] of TAGS) {
      const v = fx[k];
      if (typeof v !== 'number' || v === 0) continue;
      const good = inverted ? v < 0 : v > 0;
      out.push({ text: (v > 0 ? '+' : '−') + label, good, mag: Math.abs(v) * (k === 'saves' ? 0.2 : k === 'cash' ? 0.8 : 1) });
    }
    if (fx.injury) out.push({ text: 'HURT', good: false, mag: 30 });
    if (fx.sign) out.push({ text: 'CONTRACT', good: true, mag: 20 });
    if (fx.addRival) out.push({ text: 'ENEMY', good: false, mag: 18 });
    if (fx.addRel) out.push({ text: 'ALLY', good: true, mag: 18 });
    if (fx.retire) out.push({ text: 'RETIRE', good: false, mag: 99 });
    // Keep the three that matter most and avoid duplicate labels.
    const seen = {};
    return out
      .sort((a, b) => b.mag - a.mag)
      .filter((t) => (seen[t.text.slice(1)] ? false : (seen[t.text.slice(1)] = true)))
      .slice(0, 3)
      .map(({ text, good }) => ({ text, good }));
  }

  // ---------- turn flow ----------
  function pickEvent(run, rng) {
    const q = helpers(run);
    // Forced follow-ups first (chains, then crises the player can't dodge).
    if (run.queue.length) {
      const next = run.queue.shift();
      const ev = HC.events.byId[next.id];
      if (ev) {
        const ctx = bindNeeds(run, rng, ev, next.ctx);
        if (ctx) return { ev, ctx };
      }
    }
    for (const id of ['breakdown', 'unmasked', 'body_quits', 'last_call']) {
      const ev = HC.events.byId[id];
      if (ev && ev.when(run, q)) {
        const ctx = bindNeeds(run, rng, ev, null);
        if (ctx) return { ev, ctx };
      }
    }
    const era = q.era;
    const pool = HC.events.deck.filter((ev) => {
      if (ev.forced || ev.chain) return false;
      if (ev.once && run.seen[ev.id]) return false;
      if ((run.cooldowns[ev.id] || 0) > run.issue) return false;
      if (ev.eras && !ev.eras.includes(era)) return false;
      if (ev.minAge && run.age < ev.minAge) return false;
      if (ev.maxAge && run.age > ev.maxAge) return false;
      if (ev.when && !ev.when(run, q)) return false;
      return needsOk(run, ev);
    });
    for (let tries = 0; tries < 20 && pool.length; tries++) {
      const ev = rng.weighted(pool, (e) => {
        let w = typeof e.w === 'function' ? e.w(run, q) : e.w || 1;
        if (e.ew && e.ew[era] != null) w *= e.ew[era];
        return w / (1 + (run.seen[e.id] || 0) * 0.7);
      });
      if (!ev) break;
      const ctx = bindNeeds(run, rng, ev, null);
      if (ctx) return { ev, ctx };
      pool.splice(pool.indexOf(ev), 1);
    }
    return { ev: HC.events.byId.quiet_season, ctx: bindNeeds(run, rng, HC.events.byId.quiet_season, null) };
  }

  function startTurn(run) {
    if (run.over || run.current) return run.current;
    const rng = HC.makeRng(run);
    const { ev, ctx } = pickEvent(run, rng);
    run.seen[ev.id] = (run.seen[ev.id] || 0) + 1;
    run.cooldowns[ev.id] = run.issue + cooldownIssues(ev.cd);
    const q = helpers(run);
    let choices = ev.choices
      .map((c, i) => ({ c, i }))
      .filter(({ c }) => !c.when || c.when(run, q, ctx));
    // Burnout: one option gets shaky hands.
    const shakyIdx = run.burnout >= 70 && choices.length > 1 ? rng.pick(choices).i : -1;
    choices = choices.map(({ c, i }) => {
      const shaky = i === shakyIdx;
      const ch = c.check ? chanceOf(run, c.check, ctx, shaky) : null;
      const tags = tagsFor(c.fx);
      if (ch != null) tags.unshift({ text: ch >= 0.7 ? 'SAFE BET' : ch >= 0.45 ? 'RISKY' : 'LONG SHOT', good: ch >= 0.7, risk: true });
      if (shaky) tags.unshift({ text: 'SHAKY', good: false, risk: true });
      return { i, label: fill(run, c.label, ctx), tags: tags.slice(0, 4), shaky };
    });
    run.current = {
      id: ev.id,
      title: fill(run, typeof ev.title === 'function' ? ev.title(run, ctx) : ev.title, ctx),
      caption: fill(run, ev.caption || defaultCaption(run), ctx),
      text: fill(run, typeof ev.text === 'function' ? ev.text(run, ctx) : ev.text, ctx),
      say: ev.say ? fill(run, ev.say, ctx) : null,
      sfx: fill(run, ev.sfx || '', ctx),
      scene: ev.scene || 'cyan',
      art: ev.art || (ctx.rival || ctx.villain ? 'villain' : 'hero'),
      villain: ctx.villain ? { ...ctx.villain } : ctx.rival ? { ...run.rivals.find((r) => r.id === ctx.rival) } : null,
      ctx,
      choices,
    };
    if (ev.cover) markIssue(run, fill(run, ev.cover, ctx), run.current.title);
    return run.current;
  }

  function defaultCaption(run) {
    const yrs = Math.round(run.lastJump / 4);
    const lead = run.issue === 0 ? '' : yrs <= 1 ? 'A year later\u2026 ' : ['', '', 'Two', 'Three', 'Four'][yrs] ? ['', '', 'Two', 'Three', 'Four'][yrs] + ' years later\u2026 ' : 'Years later\u2026 ';
    return lead + run.cityName + ', ' + run.year + '.';
  }

  function snapshotOf(run) {
    const copy = Object.assign({}, run, { snapshot: null });
    return JSON.stringify(copy);
  }

  function choose(run, idx) {
    const cur = run.current;
    if (!cur || run.result) return run.result;
    const ev = HC.events.byId[cur.id];
    const pick = cur.choices.find((c) => c.i === idx) || cur.choices[0];
    const choice = ev.choices[pick.i];
    run.snapshot = snapshotOf(run);
    const rng = HC.makeRng(run);
    const ctx = cur.ctx;
    const res = { text: '', deltas: {}, bursts: [], notes: [], outcome: null, where: ctx.place, choice: pick.label };
    let fx = choice.fx;
    let text = choice.text;
    if (choice.check) {
      const p = chanceOf(run, choice.check, ctx, pick.shaky);
      const ok = rng.chance(p);
      res.outcome = ok ? 'ok' : 'fail';
      if (!ok) {
        fx = (choice.fail && choice.fail.fx) || {};
        text = (choice.fail && choice.fail.text) || 'It goes badly.';
      }
    } else if (pick.shaky) {
      fx = Object.assign({}, fx, { burnout: (fx && fx.burnout ? fx.burnout : 0) + 4 });
    }
    applyFx(run, rng, fx || {}, ctx, res);
    res.text = fill(run, typeof text === 'function' ? text(run, ctx, res) : text || '', ctx);
    if (fx && fx.log) logIt(run, fill(run, fx.log, ctx), fx.kind || 'event', fx.w || 2);
    // Big moments draw the cameras.
    if (!run.over && !run.pendingPress && run.issue - (run.lastPress != null ? run.lastPress : -99) >= 4) {
      const kinds = res.bursts.map((b) => b.kind);
      const big = kinds.some((k) => ['rival', 'bad', 'milestone', 'injury'].includes(k)) || !!(fx && fx.cover);
      if ((big && rng.chance(0.35)) || rng.chance(0.03)) {
        const topic = fx && fx.scandal ? 'scandal' : kinds.includes('injury') ? 'injury' : kinds.includes('rival') ? 'rival' : 'general';
        run.pendingPress = { topic, ctx: {} };
      }
    }
    if (run.pendingPress) run.lastPress = run.issue;
    if (!run.over) {
      // A chained follow-up (a rescue, say) happens right away; otherwise skip ahead.
      const jump = run.queue.length ? 1 : rng.pick(JUMPS);
      for (let i = 0; i < jump && !run.over; i++) endSeason(run, rng, res);
      run.lastJump = jump;
      run.issue++;
    }
    run.result = res;
    if (run.over) run.current = null;
    return res;
  }

  function next(run) {
    run.current = null;
    run.result = null;
  }

  // ---------- effects ----------
  function applyFx(run, rng, fx, ctx, res) {
    const era = eraOf(run.year);
    const d = res.deltas;
    const add = (key, v) => (d[key] = (d[key] || 0) + v);
    for (const k of APPR) {
      let v = (fx[k] || 0) + (fx.approval || 0);
      if (!v) continue;
      if (v > 0) v = Math.round(v * era.apprMult);
      run.appr[k] = clamp(run.appr[k] + v, 0, 100);
      add(k, v);
    }
    if (fx.body) {
      run.body = Math.min(maxBody(run), run.body + fx.body);
      add('body', fx.body);
    }
    if (fx.burnout) {
      run.burnout = clamp(run.burnout + fx.burnout, 0, 100);
      add('burnout', fx.burnout);
    }
    if (fx.cash) {
      run.cash += fx.cash;
      add('cash', fx.cash);
      if (fx.cash > 0) run.counters.earned += fx.cash;
    }
    if (fx.exposure && !run.flags.unmasked) {
      const v = fx.exposure > 0 ? Math.round(fx.exposure * era.exposureMult) : fx.exposure;
      run.exposure = clamp(run.exposure + v, 0, 100);
      add('exposure', v);
    }
    for (const s of ['power', 'wits', 'charm']) {
      if (fx[s]) {
        run.stats[s] = clamp(run.stats[s] + fx[s], 5, 100);
        add(s, fx[s]);
      }
    }
    if (fx.saves) {
      const before = run.counters.saves;
      run.counters.saves += fx.saves;
      add('saves', fx.saves);
      for (const m of [100, 500, 1000, 2500, 5000]) {
        if (before < m && run.counters.saves >= m) {
          res.bursts.push({ text: m + ' SAVED!', kind: 'milestone' });
          logIt(run, 'Passed ' + m.toLocaleString('en-US') + ' lives saved.', 'milestone', 4);
          markIssue(run, m + ' SAVED!');
        }
      }
    }
    if (fx.casualties) {
      run.counters.casualties += fx.casualties;
      add('casualties', fx.casualties);
    }
    if (fx.win) run.counters.fightsWon++;
    if (fx.loss) run.counters.fightsLost++;
    if (fx.scandal) {
      run.counters.scandals++;
      res.bursts.push({ text: 'SCANDAL!', kind: 'bad' });
      markIssue(run, 'SCANDAL!');
    }
    if (fx.heal) {
      const acute = run.injuries.filter((i) => !i.chronic);
      acute.forEach((i) => (i.left = Math.max(0, i.left - fx.heal)));
    }
    if (fx.cureChronic) {
      const c = run.injuries.find((i) => i.chronic);
      if (c) {
        run.injuries.splice(run.injuries.indexOf(c), 1);
        run.counters.surgeries++;
        res.notes.push('Your ' + c.part + ' is finally fixed.');
      }
    }
    if (fx.injury) {
      const sev = fx.injury === 'random' ? rng.pick(['minor', 'minor', 'major', 'severe']) : fx.injury;
      injure(run, rng, sev, res, fx.part);
    }
    // Relationships
    const rel = ctx.rel && run.rels.find((r) => r.id === ctx.rel);
    if (fx.bond && rel) {
      rel.bond = clamp(rel.bond + fx.bond, 0, 100);
      add('bond', fx.bond);
    }
    if (fx.bondAll) {
      alive(run).forEach((r) => (r.bond = clamp(r.bond + fx.bondAll, 0, 100)));
      add('bond', fx.bondAll);
    }
    if (fx.bondRole) {
      for (const [role, v] of Object.entries(fx.bondRole)) {
        const r = relOf(run, role);
        if (r) r.bond = clamp(r.bond + v, 0, 100);
      }
    }
    if (fx.addRel) {
      const spec = typeof fx.addRel === 'string' ? { role: fx.addRel } : fx.addRel;
      const opts = {};
      if (spec.role === 'mentor' && run.legacy.mentor && spec.legacy) {
        opts.name = run.legacy.mentor.name;
        opts.alias = run.legacy.mentor.heroName;
        opts.legacyId = run.legacy.mentor.id;
        opts.bond = 60;
      }
      if (spec.role === 'partner') opts.name = ctx.civ;
      const r = addRel(run, rng, spec.role, opts);
      res.bursts.push({ text: spec.role === 'child' ? 'IT’S A BABY!' : spec.role === 'sidekick' ? 'NEW SIDEKICK!' : spec.role === 'partner' ? 'SMOOCH!' : 'NEW ALLY!', kind: 'good' });
      ctx.rel = r.id;
      if (spec.role === 'sidekick') markIssue(run, 'NEW PARTNER!');
    }
    if (fx.relStatus && rel) {
      rel.status = fx.relStatus;
      if (fx.relStatus === 'dead') {
        res.bursts.push({ text: 'NOOO!', kind: 'bad' });
        logIt(run, rel.name + (rel.alias ? ' (' + rel.alias + ')' : '') + ', your ' + (rel.kin || rel.role) + ', died.', 'loss', 6);
        markIssue(run, 'DEATH IN THE FAMILY');
        run.burnout = clamp(run.burnout + 25, 0, 100);
      }
      if (fx.relStatus === 'kidnapped') {
        run.counters.kidnappings++;
        res.bursts.push({ text: 'KIDNAPPED!', kind: 'bad' });
        markIssue(run, 'KIDNAPPED!');
      }
      if (fx.relStatus === 'left') logIt(run, relLabel(rel) + ' walked out of your life.', 'loss', 3);
    }
    if (fx.marry) {
      run.flags.married = true;
      markIssue(run, 'WEDDING ISSUE!');
    }
    // Rivals
    if (fx.addRival && ctx.villain) {
      const v = Object.assign({}, ctx.villain);
      if (!run.rivals.some((r) => r.id === v.id)) run.rivals.push(v);
      ctx.rival = v.id;
      res.bursts.push({ text: 'NEW RIVAL!', kind: 'rival' });
      markIssue(run, 'FIRST APPEARANCE!');
      logIt(run, v.name + ' appeared in ' + run.cityName + '.', 'rival', 4);
    }
    const rival = ctx.rival && run.rivals.find((r) => r.id === ctx.rival);
    if (rival) {
      if (fx.encounter) rival.encounters++;
      if (fx.rivalGrudge) rival.grudge = clamp(rival.grudge + fx.rivalGrudge, 0, 100);
      if (fx.win) rival.heroWins++;
      if (fx.loss) rival.heroLosses++;
      if (fx.rival) {
        rival.status = fx.rival;
        const verb = { jailed: 'locked up', reformed: 'reformed', dead: 'killed', retired: 'retired', active: 'back on the streets' }[fx.rival];
        if (fx.rival === 'jailed') run.counters.rivalsJailed++;
        if (fx.rival === 'reformed') {
          run.counters.rivalsReformed++;
          res.bursts.push({ text: 'REDEEMED!', kind: 'good' });
        }
        if (fx.rival === 'dead') run.counters.rivalsKilled++;
        logIt(run, rival.name + ' ' + verb + '.', 'rival', fx.rival === 'active' ? 2 : 4);
      }
    }
    // Sponsors
    if (fx.sign && ctx.offer) {
      const o = ctx.offer;
      if (run.sponsors.some((s) => s.active && s.clause === 'exclusive')) {
        res.notes.push('Your exclusive deal forbids it. The contract is torn up.');
      } else {
        run.sponsors.push({ id: o.id, brand: o.brand, pay: o.pay, left: o.seasons, clause: o.clause, active: true, since: run.turn });
        run.counters.sponsorsSigned++;
        res.bursts.push({ text: 'KA-CHING!', kind: 'money' });
        logIt(run, 'Signed with ' + o.brand + ' for $' + o.pay * 4 + 'k a year.', 'sponsor', 2);
        if (!run.flags.firstSponsor) {
          run.flags.firstSponsor = true;
          markIssue(run, 'SPONSORED!');
        }
      }
    }
    const sponsor = ctx.sponsor && run.sponsors.find((s) => s.id === ctx.sponsor);
    if (fx.breach && sponsor && sponsor.active) {
      sponsor.active = false;
      sponsor.breached = true;
      run.counters.sponsorsBroken++;
      const penalty = sponsor.pay * 2;
      run.cash -= penalty;
      add('cash', -penalty);
      logIt(run, 'Broke the ' + sponsor.brand + ' contract and paid $' + penalty + 'k in penalties.', 'sponsor', 3);
    }
    if (fx.renew && sponsor) {
      sponsor.left += 8;
      sponsor.pay = Math.round(sponsor.pay * 1.2);
    }
    // Flags and chains
    if (fx.flag) [].concat(fx.flag).forEach((f) => (run.flags[f] = true));
    if (fx.unflag) [].concat(fx.unflag).forEach((f) => delete run.flags[f]);
    if (fx.queue) run.queue.push({ id: fx.queue, ctx: { ...ctx } });
    if (fx.press) run.pendingPress = { topic: fx.press === true ? 'general' : fx.press, ctx: { ...ctx } };
    if (fx.cover) markIssue(run, fill(run, fx.cover, ctx));
    if (fx.skip) {
      for (let i = 0; i < fx.skip && !run.over; i++) endSeason(run, rng, res, true);
      res.notes.push('Time passes.');
    }
    if (fx.unmask) {
      run.flags.unmasked = true;
      run.exposure = 100;
      logIt(run, 'The world learned that ' + run.hero.heroName + ' is ' + run.hero.name + '.', 'identity', 5);
    }
    if (fx.retire) retire(run, typeof fx.retire === 'string' ? fill(run, fx.retire, ctx) : 'retired');
    if (fx.die) die(run, fill(run, fx.die, ctx));
    // Body at zero: a coin flip with the reaper that gets worse every time.
    if (!run.over && run.body <= 0) {
      const pDeath = clamp(0.4 + (run.age - 30) * 0.01 + run.counters.nearDeaths * 0.15, 0.3, 0.9);
      if (rng.chance(pDeath)) {
        const who = rival ? ' fighting ' + rival.name : '';
        die(run, fill(run, fx.deathCause || 'died of injuries sustained' + who + ' at {place}', ctx));
        if (rival) rival.grudge = 100;
      } else {
        run.counters.nearDeaths++;
        run.body = 12;
        const worst = run.injuries[run.injuries.length - 1];
        if (worst) worst.chronic = true;
        res.bursts.push({ text: 'FLATLINE… BEEP!', kind: 'bad' });
        res.notes.push('You died for ninety seconds. The paramedics brought you back.');
        logIt(run, 'Clinically dead for ninety seconds at ' + (res.where || 'the scene') + '. Revived.', 'injury', 7);
        markIssue(run, 'NEAR DEATH!');
      }
    }
  }

  // ---------- the passage of time ----------
  function endSeason(run, rng, res, quiet) {
    const era = eraOf(run.year);
    // Injuries heal; bad ones may never fully heal.
    for (const inj of run.injuries.slice()) {
      if (inj.chronic) continue;
      inj.left--;
      if (inj.left <= 0) {
        const chronicP = inj.sev === 3 ? 0.55 : inj.sev === 2 ? 0.25 : 0;
        if (rng.chance(chronicP)) {
          inj.chronic = true;
          if (!quiet) res.notes.push('Your ' + inj.part + ' never healed right.');
          logIt(run, 'The ' + inj.part + ' injury became permanent.', 'injury', 3);
        } else run.injuries.splice(run.injuries.indexOf(inj), 1);
      }
    }
    const mb = maxBody(run);
    run.body = Math.min(mb, run.body + 12);
    // Burnout: hero work grinds, people you love grind it back down.
    const bonds = alive(run).filter((r) => r.status === 'ok').reduce((s, r) => s + r.bond, 0);
    run.burnout = clamp(run.burnout - 1.2 - Math.min(3, bonds / 60) + (run.cash < 0 ? 1.5 : 0), 0, 100);
    // Money in and out.
    let income = 0;
    for (const s of run.sponsors) {
      if (!s.active) continue;
      income += s.pay;
      s.left--;
      if (s.left <= 0) {
        s.active = false;
        logIt(run, 'The ' + s.brand + ' deal ran out.', 'sponsor', 1);
      }
    }
    if (run.flags.team) income += 3;
    if (run.flags.govSalary) income += 4;
    if (run.flags.dayJob) income += 3;
    const upkeep = 2 + chronicCount(run) + (run.flags.married ? 1 : 0) + (relOf(run, 'child') ? 2 : 0);
    run.cash += income - upkeep;
    run.counters.earned += income;
    // Approval drifts toward what the era thinks of heroes.
    for (const k of APPR) run.appr[k] = Math.round(run.appr[k] + (era.drift[k] - run.appr[k]) * 0.06);
    run.counters.peakAppr = Math.max(run.counters.peakAppr, apprAvg(run));
    if (!run.flags.unmasked) run.exposure = clamp(run.exposure - 1, 0, 100);
    // Relationships need tending.
    for (const r of run.rels) {
      if (r.status !== 'ok') continue;
      r.bond = clamp(r.bond - 1, 0, 100);
      if (r.role === 'partner' && r.bond < 12 && rng.chance(0.4)) {
        r.status = 'left';
        if (!quiet) res.notes.push(relLabel(r) + ' packed a bag and left.');
        logIt(run, relLabel(r) + ' left you.', 'loss', 4);
        run.burnout = clamp(run.burnout + 10, 0, 100);
      }
      if (r.role === 'sidekick' && r.bond < 15 && rng.chance(0.3)) {
        r.status = 'left';
        if (!quiet) res.notes.push(relLabel(r) + ' quit to go solo.');
        logIt(run, relLabel(r) + ' quit to go solo.', 'loss', 3);
      }
      if (r.role === 'mentor' && run.turn - r.since > 40 && rng.chance(0.03)) {
        r.status = 'dead';
        logIt(run, 'Your mentor ' + (r.alias || r.name) + ' died peacefully.', 'loss', 4);
        if (!quiet) res.notes.push('Your mentor ' + (r.alias || r.name) + ' has died.');
      }
    }
    // Rivals age, scheme and escape.
    for (const v of run.rivals) {
      if (run.season === 0) v.age++;
      if (v.status === 'active') v.grudge = clamp(v.grudge + 1, 0, 100);
      if (v.status === 'jailed' && rng.chance(era.id === 'grim' ? 0.07 : 0.045)) {
        v.status = 'active';
        v.grudge = clamp(v.grudge + 15, 0, 100);
        if (!quiet) res.notes.push(v.name + ' has escaped from prison!');
        logIt(run, v.name + ' escaped from prison.', 'rival', 2);
      }
      if (v.status === 'active' && v.age > 62 && rng.chance(0.05)) {
        v.status = 'retired';
        if (!quiet) res.notes.push(v.name + ' has retired to Florida.');
        logIt(run, v.name + ' retired from villainy.', 'rival', 2);
      }
    }
    // Aging.
    if (run.age >= 38 && rng.chance(0.35)) run.stats.power = clamp(run.stats.power - 1, 5, 100);
    run.turn++;
    run.season = run.turn % 4;
    const prevYear = run.year;
    run.year = run.startYear + Math.floor(run.turn / 4);
    run.age = run.startAge + Math.floor(run.turn / 4);
    if (run.year !== prevYear) {
      const years = Math.floor(run.turn / 4);
      if (years > 0 && years % 10 === 0) {
        logIt(run, years + ' years behind the mask.', 'milestone', 3);
        res.bursts.push({ text: years + ' YEARS!', kind: 'milestone' });
        markIssue(run, 'ANNIVERSARY!');
      }
      const newEra = eraOf(run.year);
      if (newEra.id !== eraOf(prevYear).id) {
        logIt(run, 'The ' + newEra.label + ' began.', 'era', 3);
        res.bursts.push({ text: newEra.label.toUpperCase() + '!', kind: 'era' });
        res.eraChange = newEra.id;
      }
    }
    // Natural death.
    if (run.age > 62) {
      const p = Math.pow((run.age - 62) / 40, 3) + chronicCount(run) * 0.002;
      if (rng.chance(p)) die(run, run.flags.retiredOnce ? 'died peacefully at home' : 'collapsed of heart failure on patrol');
    }
  }

  function die(run, cause) {
    if (run.over) return;
    run.over = { fate: 'died', cause, year: run.year, age: run.age, turn: run.turn, issue: run.issue };
    logIt(run, cap(cause) + '.', 'death', 10);
    markIssue(run, 'FINAL ISSUE');
  }

  function retire(run, how) {
    if (run.over) return;
    run.over = { fate: 'retired', cause: how || 'retired', year: run.year, age: run.age, turn: run.turn, issue: run.issue };
    logIt(run, 'Hung up the cape at ' + run.age + '.', 'retire', 8);
    markIssue(run, 'FINAL ISSUE');
    run.current = null;
  }

  // ---------- retcon ----------
  function canRetcon(run, meta) {
    return !run.daily && !run.retconUsed && !!run.snapshot && !!run.result && meta.retcons > 0;
  }
  function retcon(run) {
    const restored = JSON.parse(run.snapshot);
    restored.retconUsed = true;
    restored.snapshot = null;
    restored.result = null;
    return restored;
  }

  // ---------- scoring ----------
  function scoreRun(run) {
    const c = run.counters;
    const years = Math.floor(run.turn / 4);
    const avg = apprAvg(run);
    const bonds = run.rels.filter((r) => r.status === 'ok' && r.role !== 'mentor').reduce((s, r) => s + r.bond, 0);
    let score =
      Math.sqrt(c.saves) * 2.2 + years * 9 + avg * 2 + c.peakAppr * 1.5 + c.rivalsJailed * 25 +
      c.rivalsReformed * 55 + bonds * 0.6 - c.scandals * 30 - c.casualties * 0.5 - c.rivalsKilled * 20 - c.sponsorsBroken * 10;
    if (run.over && run.over.fate === 'retired') score += 40;
    score = Math.max(0, Math.round(score));
    const grade = score >= 1080 ? 'S' : score >= 880 ? 'A' : score >= 680 ? 'B' : score >= 480 ? 'C' : score >= 300 ? 'D' : 'F';
    return { score, grade };
  }

  function retconsEarned(grade) {
    return { S: 3, A: 2, B: 1, C: 1 }[grade] || 0;
  }

  HC.engine = {
    ERAS, eraOf, SEASONS, JUMPS, rollSetup, createRun, startTurn, choose, next, retire, canRetcon, retcon,
    scoreRun, retconsEarned, maxBody, chronicCount, apprAvg, activeRivals, relOf, relLabel, fill,
    makeVillain, addRel, helpers, logIt, markIssue, rollCostume,
    _applyFx: applyFx,
  };
  HC.eraOf = eraOf;
})((globalThis.HC = globalThis.HC || {}));
