// Simulation core. No DOM in here: the UI calls startTurn / choose / retire
// and renders whatever the run object says. Everything random goes through
// the run's own seeded RNG, so a seed plus the same choices replays exactly.
//
// Content lives in data files that register events and tables on HC:
//   events.js    general event deck        powers.js   power moves, drawbacks, power events
//   origins.js   origin storylines          world.js    cities, secrets, jobs, perks, modes, achievements
//   stories.js   callbacks, trait events, crossovers, endings, city/secret/job events
//   sagas.js     multi-issue sagas played back to back, no time passing between parts
//   cast.js      nemesis, team, mentor, student and ally events
(function (HC) {
  'use strict';

  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const APPR = ['city', 'media', 'gov'];
  const TRAITS = ['mercy', 'honesty', 'spotlight', 'team'];
  const SEASONS = ['Winter', 'Spring', 'Summer', 'Fall'];
  // Each issue jumps ahead a year or two (in seasons), so a full career is
  // roughly 30 choices. Time still ticks season by season underneath.
  const JUMPS = [5, 6, 6, 7, 7, 8];
  const PERK_ISSUES = [3, 10, 18];
  // Cooldowns in events.js are written in seasons; convert to issues.
  const cooldownIssues = (cd) => Math.max(3, Math.round((cd != null ? cd : 10) / 2));
  // General events every run keeps; the rest are sampled per run so two
  // careers in the same city tell different stories.
  const CORE = [
    'villain_debut', 'rival_strike', 'sponsor_offer', 'meet_someone', 'sidekick_applies', 'checkup', 'patrol',
    'training', 'proposal', 'baby', 'partner_ultimatum', 'rival_kidnap', 'kidnap_rescue', 'sponsor_renewal',
    'sponsor_appearance', 'sponsor_scandal', 'sponsor_logo', 'debt', 'loan_shark', 'nightmares', 'reporter',
    'rival_showdown', 'rival_parley', 'mentor_legacy', 'statue', 'rival_returns', 'fallen_villain', 'jail_visit', 'grief_villain',
    'chase_rooftops', 'chase_getaway', 'chase_rival', 'gear_workshop', 'crossroads',
  ];
  const SUBSET_KEEP = 0.55;
  // Sagas: 2-5 issues in a row with no time passing between them.
  const SAGA_FIRST = [4, 7];
  const SAGA_GAP = [6, 9];
  const TEAM_NAMES = ['the Vanguard Six', 'the Sentinels', 'the Nightwatch', 'the Liberty Legion', 'the Unbreakables', 'the Midnight Circle', 'the Paragon Guard'];
  const MATE_POWERS = ['a speedster', 'a telepath', 'an armored genius', 'a shapeshifter', 'a sorcerer', 'a flying brick', 'an archer', 'a living shadow', 'a weather witch', 'a talking gorilla', 'a Norse exile', 'a robot who wants to be human'];
  const MATE_NAMES = ['Quicksilver Kate', 'Mindfire', 'Ironclad', 'Changeling', 'Doctor Solace', 'Titan', 'Longbow', 'Umbra', 'Stormcrow', 'Professor Grodd-ish', 'Valka', 'Unit Seven', 'Halcyon', 'Mariner', 'Brightblade', 'Cipher'];
  const GRAD_NAMES = ['Nightwing', 'Starling', 'Red Comet', 'Kestrel', 'Afterburn', 'Wildfire', 'Paladin', 'Solstice', 'Vesper', 'Ricochet'];
  const TURNED_NAMES = ['the Hood', 'the Prodigal', 'Reckoner', 'the Wraith', 'Blackbird', 'Hollow', 'Ashfall', 'the Understudy'];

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
  function eraFor(run, year) {
    if (run && run.eraLock) return ERAS.find((e) => e.id === run.eraLock);
    return eraOf(year != null ? year : run.year);
  }

  // ---------- costume ----------
  const SUITS = ['#e4222b', '#1a9fd8', '#2fae4d', '#6d2ea3', '#16120f', '#ff7a1a', '#d6307c', '#f3efe4', '#0e5a8a'];
  const TRIMS = ['#ffd21f', '#f3efe4', '#16120f', '#e4222b', '#1a9fd8', '#8fe0f0'];
  const SKINS = ['#f2c7a5', '#e0a878', '#c68652', '#8d5a36', '#5e3a22', '#f7d9c4'];
  const HAIRS = ['#16120f', '#5a3a1e', '#c9a14a', '#b8401f', '#e8e2d4', '#3a2a1a'];

  // Most heroes are human; about one in eight is from somewhere else.
  const SPECIES = ['human', 'verdant', 'azure', 'umbral'];
  const ALIEN_SKINS = {
    verdant: ['#7fbf6a', '#5fa860', '#9ccf7a', '#6fb08a'],
    azure: ['#6fa8dc', '#5b8fd6', '#84c3e0', '#4f7fc4'],
    umbral: ['#9a6fc0', '#b36fb0', '#7d5fa8', '#c283b8'],
  };
  function rollCostume(rng, species) {
    const sp = species || (rng.chance(0.12) ? rng.pick(SPECIES.slice(1)) : 'human');
    return {
      suit: rng.pick(SUITS), trim: rng.pick(TRIMS), skin: sp === 'human' ? rng.pick(SKINS) : rng.pick(ALIEN_SKINS[sp]), hair: rng.pick(HAIRS),
      hairStyle: rng.int(0, 5), emblem: rng.int(0, 5), mask: rng.pick([0, 0, 1, 1, 2, 3, 3]),
      face: rng.int(0, 9), pattern: rng.int(0, 3), cape: rng.chance(0.5),
      beard: rng.pick([0, 0, 0, 1, 2, 3]), lashes: rng.chance(0.5), earring: rng.chance(0.25),
      species: sp, nose: rng.pick([0, 0, 1, 2]), eyeShape: rng.pick([0, 0, 1, 2]), freckles: rng.chance(0.2),
    };
  }

  // ---------- setup ----------
  function rollSetup(seed, unlocks) {
    unlocks = unlocks || {};
    const d = HC.data;
    const W = HC.world;
    const rng = HC.rngFromString('setup:' + seed);
    const powerPool = d.POWERS.filter((p) => !p.locked || (unlocks.powers || []).includes(p.id));
    const originPool = d.ORIGINS.filter((o) => !o.locked || (unlocks.origins || []).includes(o.id));
    const powers = rng.shuffle(powerPool).slice(0, 3).map((p) => ({ ...p, heroName: HC.names.heroName(rng, p) }));
    return {
      seed,
      name: HC.names.person(rng),
      origins: rng.shuffle(originPool).slice(0, 3),
      powers,
      jobs: rng.shuffle(W.JOBS.filter((j) => j.id !== 'none')).slice(0, 3).concat(W.JOBS.filter((j) => j.id === 'none')),
      costume: rollCostume(rng),
      cityName: rng.pick(d.CITIES),
      cityType: rng.pick(W.CITY_TYPES).id,
      secret: rng.pick(W.SECRETS).id,
      startYear: 1958 + rng.int(0, 14),
      startAge: rng.int(18, 22),
      ambitions: rng.shuffle(W.AMBITIONS).slice(0, 3).map((a) => a.id),
    };
  }

  // The hidden secret has to fit the origin: an orphaned heir has no frail
  // parent, and a baby from a dying world has no twin who grew up down the hall.
  function secretFor(setup, originId) {
    const ok = HC.world.SECRETS.filter((x) => !(x.not || []).includes(originId));
    if (ok.some((x) => x.id === setup.secret)) return setup.secret;
    return ok[HC.hashString(setup.seed + ':' + originId) % ok.length].id;
  }
  const FAMILY_BY_ORIGIN = {
    rich: ['grandparent', 'guardian', 'older sibling'],
    alien: ['adoptive parent', 'adoptive parent', 'foster sibling'],
    time: ['guardian'],
    reformed: ['older sibling', 'younger sibling', 'grandparent'],
  };

  function createRun(setup, pick, world) {
    world = world || {};
    const d = HC.data;
    const W = HC.world;
    const origin = d.ORIGINS.find((o) => o.id === pick.originId) || setup.origins[0];
    const power = d.POWERS.find((p) => p.id === pick.powerId) || setup.powers[0];
    const mods = (pick.mods || []).filter((m) => W.MODES.some((x) => x.id === m));
    let startYear = world.startYear || setup.startYear;
    if (mods.includes('grim')) startYear = Math.max(1980, Math.min(startYear, 1984));
    const run = {
      v: 3,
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
      cityType: world.cityType || setup.cityType,
      secret: secretFor(setup, origin.id),
      job: { id: pick.jobId || 'none', level: 0, status: 'ok' },
      mods,
      eraLock: mods.includes('grim') ? 'grim' : null,
      startYear, startAge: world.startAge || setup.startAge,
      turn: 0, issue: 0, lastJump: 0, year: startYear, age: world.startAge || setup.startAge, season: 0,
      stats: { power: origin.power, wits: origin.wits, charm: origin.charm },
      appr: { city: origin.city || 50, media: origin.media || 50, gov: origin.gov || 50 },
      body: 100, burnout: 10, cash: origin.cash, exposure: origin.exposure,
      traits: { mercy: 0, honesty: 0, spotlight: 0, team: 0 },
      arc: { origin: origin.id, step: 0, next: 2, ending: null },
      perks: [], perkDone: [], pendingPerk: null,
      hq: { med: 0, lab: 0, gym: 0, pr: 0, vault: 0 },
      seeds: [], custom: {}, skip: {},
      injuries: [], rels: [], rivals: [], sponsors: [], nemesis: null, team: null,
      flags: {}, cooldowns: {}, seen: {}, queue: [],
      counters: {
        saves: 0, casualties: 0, fightsWon: 0, fightsLost: 0, bones: 0, scandals: 0, nearDeaths: 0,
        press: 0, rivalsJailed: 0, rivalsReformed: 0, rivalsKilled: 0, sponsorsSigned: 0,
        sponsorsBroken: 0, kidnappings: 0, surgeries: 0, peakAppr: 50, earned: 0, moves: 0, crossovers: 0,
        callbacks: 0, sagas: 0, teamups: 0,
      },
      log: [], issues: {},
      current: null, result: null, pendingPress: null,
      snapshot: null, retconUsed: false, over: null,
      legacy: world.legacy || {},
    };
    const rng = HC.makeRng(run);
    const city = W.CITY_TYPES.find((c) => c.id === run.cityType);
    if (city && city.start) APPR.forEach((k) => (run.appr[k] = clamp(run.appr[k] + (city.start[k] || 0), 0, 100)));
    // This run's slice of the general deck.
    for (const ev of HC.events.deck) {
      if (isGeneral(ev) && !CORE.includes(ev.id) && !rng.chance(SUBSET_KEEP)) run.skip[ev.id] = true;
    }
    run.nextCrossover = rng.int(9, 12);
    run.wildcardAt = rng.int(9, 16);
    run.nextSaga = rng.int(SAGA_FIRST[0], SAGA_FIRST[1]);
    run.ambition = pick.ambitionId || null;
    setupWorld(run, rng);
    // How long this career wants to last, in years. Hidden, and bent by what happens.
    run.lifespan = rng.int(19, 50);
    run.motives = HC.lives ? HC.lives.motivesFor(run) : null;
    // Everyone starts with somebody at home.
    const famRole = rng.pick(FAMILY_BY_ORIGIN[origin.id] || ['parent', 'grandparent', 'older sibling', 'younger sibling', 'guardian']);
    addRel(run, rng, 'family', { name: rng.pick(HC.data.FIRST) + ' ' + run.hero.name.split(' ').slice(-1)[0], kin: famRole });
    if (run.secret === 'gambling') run.flags.gambling = true;
    // Challenge modes.
    if (mods.includes('nomask')) {
      run.flags.unmasked = true;
      run.exposure = 100;
      run.appr.media = clamp(run.appr.media + 10, 0, 100);
    }
    if (mods.includes('broke')) {
      run.cash = -40;
      run.flags.noSponsors = true;
    }
    // Inherited state for sidekick successors.
    if (world.inherit) {
      const inh = world.inherit;
      APPR.forEach((k) => (run.appr[k] = clamp(Math.round(50 + (inh.appr[k] - 50) * 0.5), 0, 100)));
      run.rivals = inh.rivals.map((r) => ({ ...r, grudge: clamp(r.grudge + 10, 0, 100) }));
      if (inh.mentor) addRel(run, rng, 'mentor', inh.mentor);
      run.flags.successor = true;
      run.stats.power = Math.max(run.stats.power, 55);
    }
    if (world.legacy && world.legacy.mayor) run.appr.gov = clamp(run.appr.gov + 8, 0, 100);
    run.queue.push({ id: world.inherit ? 'successor_origin' : 'origin' });
    return run;
  }

  function isGeneral(ev) {
    return !(ev.forced || ev.chain || ev.origin || ev.power || ev.city || ev.secret || ev.job || ev.seed || ev.crossover || ev.saga || ev.cast || ev.ending || ev.trait || ev.custom || ev.genre || ev.local || ev.motive);
  }
  // Districts, townspeople, gear and the schedule for challenges and genre issues.
  const STARTER_GEAR = { rich: 'drone', military: 'rebreather', lab: 'scanner', legacy: 'cape', time: 'tracker' };
  function setupWorld(run, rng) {
    const W = HC.world;
    run.districts = rng.shuffle(W.DISTRICTS).slice(0, 6).map((name, i) => ({ id: i, name, safety: rng.int(35, 60) }));
    const firsts = [run.hero.name.split(' ')[0]];
    run.locals = W.LOCALS.map((l) => {
      let name = HC.names.person(rng);
      for (let g = 0; g < 10 && firsts.includes(name.split(' ')[0]); g++) name = HC.names.person(rng);
      firsts.push(name.split(' ')[0]);
      return { id: l.id, name, mood: 50, age: l.kid ? rng.int(8, 11) : null, fate: null };
    });
    run.gear = [];
    addGear(run, STARTER_GEAR[run.hero.origin] || rng.pick(['grapple', 'scanner', 'smoke', 'medkit', 'tracker']));
    run.contract = null;
    run.contractsDone = 0;
    run.nextContract = rng.int(6, 9);
    run.nextGenre = rng.int(7, 12);
    run.lastAlarm = 0;
    run.lastGame = -9;
  }
  // Saves from before sagas and the cast systems existed.
  function upgrade(run) {
    if (!run.districts) setupWorld(run, HC.makeRng(run));
    if (run.lifespan == null) run.lifespan = Math.max(18, 62 - run.startAge);
    if (run.nextSaga == null) run.nextSaga = run.issue + 3;
    if (run.nemesis === undefined) run.nemesis = null;
    if (run.team === undefined) run.team = null;
    if (run.counters.sagas == null) run.counters.sagas = 0;
    if (run.counters.teamups == null) run.counters.teamups = 0;
    if (run.issue > 3) run.flags.castPicked = true;
  }

  // ---------- lookups ----------
  const evById = (run, id) => HC.events.byId[id] || (run.custom && run.custom[id]) || null;
  const powerOf = (run) => HC.powers.byId[run.hero.power] || {};
  const perkDef = (id) => HC.world.PERKS.find((p) => p.id === id);
  function perkSum(run, key) {
    let s = 0;
    for (const id of run.perks) {
      const p = perkDef(id);
      if (p && p.mods && typeof p.mods[key] === 'number') s += p.mods[key];
    }
    return s;
  }
  const hasPerk = (run, id) => run.perks.includes(id);
  const trait = (run, t) => run.traits[t] || 0;
  function traitLabels(run) {
    const out = [];
    const L = { mercy: ['Merciful', 'Ruthless'], honesty: ['Straight Arrow', 'Schemer'], spotlight: ['Showboat', 'Shadow'], team: ['Team Player', 'Lone Wolf'] };
    for (const t of TRAITS) {
      const v = trait(run, t);
      if (v >= 30) out.push({ t, label: L[t][0], v });
      if (v <= -30) out.push({ t, label: L[t][1], v });
    }
    return out;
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
      xp: 0,
      out: 0,
    };
    run.rels.push(rel);
    return rel;
  }
  const alive = (run) => run.rels.filter((r) => r.status === 'ok' || r.status === 'kidnapped');
  const relOf = (run, role) => run.rels.find((r) => r.role === role && r.status === 'ok');
  const relLabel = (rel) => (rel ? ((rel.role === 'sidekick' || rel.role === 'ally') && rel.alias ? rel.alias : rel.name.split(' ')[0]) : 'them');

  // ---------- the team ----------
  function makeTeam(run, rng, name) {
    const used = new Set();
    const members = [];
    for (let i = 0; i < 4; i++) {
      let alias = rng.pick(MATE_NAMES);
      for (let g = 0; g < 8 && used.has(alias); g++) alias = rng.pick(MATE_NAMES);
      used.add(alias);
      members.push({ id: 'm' + i + '_' + rng.int(100, 999), alias, name: HC.names.person(rng), power: rng.pick(MATE_POWERS), status: 'ok', bond: rng.int(40, 60) });
    }
    run.team = { name: name || rng.pick(TEAM_NAMES), members, morale: 60, since: run.turn, active: true };
    return run.team;
  }
  const teamOn = (run) => !!(run.flags.team && run.team && run.team.active);
  const mates = (run) => (teamOn(run) ? run.team.members.filter((m) => m.status === 'ok') : []);
  const nemesisOf = (run) => (run.nemesis ? run.rivals.find((r) => r.id === run.nemesis) || null : null);

  // ---------- gear ----------
  const gearDef = (id) => HC.world.GEAR.find((g) => g.id === id);
  const hasGear = (run, id) => (run.gear || []).some((g) => g.id === id && !g.broken && (g.uses == null || g.uses > 0));
  function addGear(run, id) {
    const d = gearDef(id);
    if (!d || (run.gear || []).some((g) => g.id === id)) return false;
    run.gear.push({ id, broken: false, uses: d.uses != null ? d.uses : null });
    return true;
  }
  // Three items for sale, changing every issue.
  function armoryStock(run) {
    const rng = HC.rngFromString('armory:' + run.seed + ':' + run.issue);
    return rng.shuffle(HC.world.GEAR.filter((g) => !g.gift && !(run.gear || []).some((x) => x.id === g.id))).slice(0, 3).map((g) => g.id);
  }
  function buyGear(run, id) {
    const d = gearDef(id);
    if (!d || !armoryStock(run).includes(id) || run.cash < d.cost) return false;
    run.cash -= d.cost;
    addGear(run, id);
    logIt(run, 'Bought a ' + d.name.toLowerCase() + '.', 'gear', 1);
    return true;
  }
  function repairGear(run, id) {
    const g = (run.gear || []).find((x) => x.id === id && x.broken);
    if (!g || run.cash < 6) return false;
    run.cash -= 6;
    g.broken = false;
    return true;
  }

  // ---------- districts and townspeople ----------
  function districtOf(run, place) {
    if (!run.districts || !place) return null;
    return HC.hashString(place + ':' + run.seed) % run.districts.length;
  }
  const districtWord = (s) => (s >= 65 ? 'Safe' : s >= 45 ? 'Uneasy' : s >= 25 ? 'Dangerous' : 'Lost');
  const localOf = (run, id) => (run.locals || []).find((l) => l.id === id);

  // ---------- rivals ----------
  function makeVillain(run, rng, opts) {
    opts = opts || {};
    const style = opts.style ? HC.data.VILLAIN_STYLES.find((s) => s.id === opts.style) : rng.pick(HC.data.VILLAIN_STYLES);
    const taken = run.rivals.map((r) => r.name);
    return {
      id: 'v' + rng.int(10000, 99999),
      name: opts.name || HC.names.villainName(rng, taken, style.id),
      realName: opts.realName || HC.names.person(rng),
      style: style.id,
      gimmick: opts.gimmick || rng.pick(HC.data.GIMMICKS[style.id]),
      power: opts.power || rng.int(style.power[0], style.power[1]),
      grudge: opts.grudge != null ? opts.grudge : rng.int(10, 30),
      status: 'active',
      age: opts.age || rng.int(24, 45),
      encounters: 0, heroWins: 0, heroLosses: 0,
      adapt: { power: 0, wits: 0, charm: 0 }, rank: 0, scars: 0, epithet: null,
      origin: opts.origin || null,
      legacyOf: opts.legacyOf || null,
      since: run.turn,
    };
  }
  const activeRivals = (run) => run.rivals.filter((r) => r.status === 'active');
  const rivalFull = (r) => (r ? r.name + (r.epithet ? ' ' + r.epithet : '') : 'the villain');

  // ---------- injuries ----------
  const PARTS = ['knee', 'shoulder', 'ribs', 'back', 'wrist', 'jaw', 'ankle', 'hip', 'collarbone', 'hand', 'cheekbone', 'brow'];
  const SEV = {
    minor: { lvl: 1, word: 'bruised', dmg: 10, heal: [1, 2], chronic: 0 },
    major: { lvl: 2, word: 'broken', dmg: 25, heal: [3, 4], chronic: 0.25 },
    severe: { lvl: 3, word: 'shattered', dmg: 40, heal: [5, 6], chronic: 0.55 },
  };
  function injure(run, rng, sev, res, part) {
    const s = SEV[sev] || SEV.minor;
    const p = part || rng.pick(PARTS);
    let dmg = s.dmg;
    if (hasPerk(run, 'thick_skin')) dmg = Math.round(dmg * 0.7);
    if (hasGear(run, 'cape')) dmg = Math.round(dmg * 0.8);
    const inj = { part: p, sev: s.lvl, word: s.word, left: rng.int(s.heal[0], s.heal[1]), chronic: false, turn: run.turn };
    run.injuries.push(inj);
    run.body -= dmg;
    if (s.lvl >= 2) run.counters.bones++;
    if (s.lvl >= 2 && ['jaw', 'cheekbone', 'brow'].includes(p)) run.flags.faceScars = (run.flags.faceScars || 0) + 1;
    res.deltas.body = (res.deltas.body || 0) - dmg;
    res.bursts.push({ text: s.lvl >= 3 ? 'CRUNCH!' : s.lvl === 2 ? 'CRACK!' : 'OOF!', kind: 'injury' });
    res.notes.push(cap(s.word) + ' ' + p + '.');
    logIt(run, cap(s.word) + ' ' + p + ' ' + (res.where ? 'at ' + res.where : 'in the line of duty') + '.', 'injury', s.lvl * 2);
    if (s.lvl === 3) markIssue(run, 'HOSPITALIZED!');
    const kit = (run.gear || []).find((g) => g.id === 'medkit' && !g.broken && g.uses > 0);
    if (kit && s.lvl >= 2) {
      kit.uses--;
      if (!kit.uses) kit.broken = true;
      run.body += 12;
      res.notes.push('You patch yourself up with the field med kit' + (kit.uses ? '.' : '. That was the last of it.'));
    }
  }
  const chronicCount = (run) => run.injuries.filter((i) => i.chronic).length;
  function maxBody(run) {
    const illness = run.flags.illness ? Math.min(30, run.flags.illness * 8) : 0;
    return clamp(Math.round(100 - chronicCount(run) * 12 - Math.max(0, run.age - 34) * 2.2 - illness), 12, 100);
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
      age: run.age, year: run.year, era: eraFor(run).id, turn: run.turn, issue: run.issue,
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
      trait: (t) => trait(run, t),
      perk: (id) => hasPerk(run, id),
      power: run.hero.power,
      origin: run.hero.origin,
      job: run.job.status === 'ok' ? run.job.id : 'none',
      hq: (k) => run.hq[k] || 0,
      nemesis: nemesisOf(run),
      team: teamOn(run),
      mates: mates(run).length,
      bond: (role) => { const r = relOf(run, role); return r ? r.bond : 0; },
      years: careerYears(run),
      spanLeft: careerSpan(run) - careerYears(run),
    };
  }
  // ---------- the length of a career ----------
  const careerYears = (run) => Math.floor(run.turn / 4);
  function careerSpan(run) {
    return run.lifespan - chronicCount(run) * 2 - run.counters.nearDeaths * 2 - (run.flags.illness ? 3 : 0) +
      (hasPerk(run, 'ageless') ? 6 : 0) + (run.hq ? run.hq.med * 2 : 0);
  }
  // Long careers move faster through the years; short ones linger.
  const jumpScale = (run) => clamp((run.lifespan || 35) / 34, 0.7, 1.35);
  function apprAvg(run) {
    return Math.round((run.appr.city + run.appr.media + run.appr.gov) / 3);
  }

  // ---------- binding event needs to concrete characters ----------
  function bindNeeds(run, rng, ev, carry) {
    const ctx = Object.assign({}, carry || {});
    ctx.place = ctx.place || rng.pick(HC.data.PLACES);
    ctx.civ = ctx.civ || HC.names.person(rng);
    if (ctx.district == null) ctx.district = districtOf(run, ctx.place);
    for (const need of ev.needs || []) {
      if (need === 'rival' && ctx.rival) {
        const r = run.rivals.find((x) => x.id === ctx.rival);
        if (r && r.status === 'active') continue;
        if (ev.chain || ev.seed) continue;
      }
      if (need !== 'rival' && ctx[need]) continue;
      switch (need) {
        case 'rival': {
          const act = activeRivals(run).filter(ev.rivalFilter || (() => true));
          if (!act.length) return null;
          ctx.rival = rng.weighted(act, (r) => (10 + r.grudge) * (r.id === run.nemesis ? 3 : 1)).id;
          break;
        }
        case 'nemesis': {
          const n = nemesisOf(run);
          if (!n || n.status !== 'active') return null;
          ctx.rival = n.id;
          break;
        }
        case 'nemesisJailed': {
          const n = nemesisOf(run);
          if (!n || n.status !== 'jailed') return null;
          ctx.rival = n.id;
          break;
        }
        case 'hotDistrict': {
          const d = (run.districts || []).filter((x) => x.safety < 28).sort((a, b) => a.safety - b.safety)[0];
          if (!d) return null;
          ctx.district = d.id;
          break;
        }
        case 'safeDistrict': {
          const d = (run.districts || []).filter((x) => x.safety >= 80)[0];
          if (!d) return null;
          ctx.district = d.id;
          break;
        }
        case 'teammate': {
          const m = mates(run);
          if (!m.length) return null;
          ctx.mate = ctx.mate && m.some((x) => x.id === ctx.mate) ? ctx.mate : rng.pick(m).id;
          break;
        }
        case 'lostLoved': {
          const l = run.rels.filter((r) => r.status === 'dead' && ['sidekick', 'partner', 'ally', 'mentor'].includes(r.role));
          if (!l.length) return null;
          ctx.rel = rng.pick(l).id;
          break;
        }
        case 'jailedRival': {
          const j = run.rivals.filter((r) => r.status === 'jailed');
          if (!j.length) return null;
          ctx.rival = rng.pick(j).id;
          break;
        }
        case 'newVillain':
          ctx.villain = makeVillain(run, rng, ev.villain ? ev.villain(run, ctx) : null);
          break;
        case 'returning': {
          const pool = (run.legacy.returning || []).filter((r) => !run.rivals.some((x) => x.id === r.id));
          if (!pool.length) return null;
          const base = rng.pick(pool);
          ctx.villain = Object.assign(makeVillain(run, rng, { style: base.style }), base, { status: 'active', encounters: 0, heroWins: 0, heroLosses: 0, since: run.turn });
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
        case 'nemesis':
          if (!nemesisOf(run) || nemesisOf(run).status !== 'active') return false;
          break;
        case 'nemesisJailed':
          if (!nemesisOf(run) || nemesisOf(run).status !== 'jailed') return false;
          break;
        case 'teammate':
          if (!mates(run).length) return false;
          break;
        case 'hotDistrict':
          if (!(run.districts || []).some((x) => x.safety < 28)) return false;
          break;
        case 'safeDistrict':
          if (!(run.districts || []).some((x) => x.safety >= 80)) return false;
          break;
        case 'lostLoved':
          if (!run.rels.some((r) => r.status === 'dead' && ['sidekick', 'partner', 'ally', 'mentor'].includes(r.role))) return false;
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
    const job = HC.world.JOBS.find((j) => j.id === run.job.id) || {};
    const traitsNow = traitLabels(run);
    const vv = villain || rival;
    const map = {
      hero: run.hero.heroName,
      name: run.hero.name,
      first: run.hero.name.split(' ')[0],
      city: run.cityName,
      place: ctx && ctx.place,
      civ: ctx && ctx.civ,
      rival: rival ? rivalFull(rival) : villain ? villain.name : 'the villain',
      rivalReal: vv ? vv.realName : '',
      villain: villain ? villain.name : rival ? rivalFull(rival) : 'the villain',
      villainStyle: vv ? (HC.data.VILLAIN_STYLES.find((s) => s.id === vv.style) || {}).line : '',
      gimmick: vv && vv.gimmick ? vv.gimmick : 'a bag of dirty tricks',
      rel: relLabel(rel),
      relFull: rel ? rel.name : '',
      kin: rel ? rel.kin || rel.role : '',
      sidekick: relLabel(relOf(run, 'sidekick')),
      ally: relLabel(relOf(run, 'ally')),
      contact: relLabel(relOf(run, 'contact')),
      nemesis: nemesisOf(run) ? rivalFull(nemesisOf(run)) : 'your nemesis',
      team: run.team ? run.team.name : 'the team',
      Team: run.team ? cap(run.team.name) : 'The team',
      teammate: mateLabel(run, ctx),
      mateTeam: run.team ? run.team.name : 'the team',
      mateJob: (mateOf(run, ctx) || {}).power || 'a hero',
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
      mayor: legacy.mayor ? legacy.mayor.heroName : '',
      predecessor: run.hero.successorOf ? run.hero.successorOf.heroName : '',
      job: job.label ? job.label.toLowerCase() : 'day job',
      workplace: job.place || 'work',
      reputation: traitsNow.length ? traitsNow[0].label.toLowerCase() : 'unproven',
      paper: eraFor(run).paper,
      district: ctx && ctx.district != null && run.districts ? run.districts[ctx.district].name : 'the neighborhood',
      bodega: (localOf(run, 'bodega') || {}).name ? localOf(run, 'bodega').name.split(' ')[0] : 'the bodega owner',
      cabbie: (localOf(run, 'cabbie') || {}).name ? localOf(run, 'cabbie').name.split(' ')[0] : 'the cab driver',
      kid: (localOf(run, 'kid') || {}).name ? localOf(run, 'kid').name.split(' ')[0] : 'the kid',
      contract: ctx && ctx.contract ? contractLabel(run, ctx.contract, ctx.contractBase) : '',
      gear: ctx && ctx.gear ? (gearDef(ctx.gear) || {}).name || '' : '',
      cityKind: (HC.world.CITY_TYPES.find((c) => c.id === run.cityType) || {}).short || 'the city',
    };
    return text.replace(/\{(\w+)\}/g, (m, k) => (map[k] != null && map[k] !== '' ? map[k] : m));
  }

  function contractLabel(run, id, base) {
    const c = HC.world.CONTRACTS.find((x) => x.id === id);
    if (!c) return '';
    return c.name ? c.label.replace('your worst district', c.name(run, { base })) : c.label;
  }
  function mateOf(run, ctx) {
    if (!run.team) return null;
    return (ctx && ctx.mate && run.team.members.find((m) => m.id === ctx.mate)) || run.team.members.find((m) => m.status === 'ok') || null;
  }
  const mateLabel = (run, ctx) => (mateOf(run, ctx) || {}).alias || 'a teammate';

  // ---------- choice odds ----------
  function rivalFor(run, ctx) {
    return ctx.rival ? run.rivals.find((x) => x.id === ctx.rival) : ctx.villain || null;
  }
  function chanceOf(run, check, ctx, shaky, tags) {
    let diff = check.diff;
    const r = rivalFor(run, ctx);
    if (diff === 'rival') diff = r ? r.power + (check.mod || 0) : 60;
    const stat = run.stats[check.stat] || 50;
    let p = 0.55 + (stat - diff - (check.flat || 0)) / 80;
    if (check.stat === 'power') {
      p += (run.body - 60) / 250;
      p += chronicCount(run) * (hasPerk(run, 'old_wounds') ? 0.04 : -0.04);
      if (run.age > 40 && !hasPerk(run, 'ageless')) p -= (run.age - 40) * 0.01;
      p += run.hq.gym * 0.05;
    }
    if (check.stat === 'wits') p += run.hq.lab * 0.05 + (hasGear(run, 'scanner') ? 0.04 : 0);
    if (check.gearBonus) p += check.gearBonus;
    if (check.stat === 'charm') p += (run.appr.media - 50) / 300;
    p += perkSum(run, 'check_' + check.stat);
    for (const t of tags || []) p += perkSum(run, 'tag_' + t);
    if (check.move) p += perkSum(run, 'move');
    if (check.diff === 'rival' && r) {
      p += perkSum(run, 'rival');
      if (r.adapt && !hasPerk(run, 'adaptive')) p -= Math.min(0.3, 0.12 * (r.adapt[check.stat] || 0));
    }
    if (run.burnout >= 70 && !hasPerk(run, 'iron_will')) p -= 0.08;
    if (shaky) p -= 0.12;
    if (run.flags.team && check.stat === 'power') p += 0.04 + Math.max(0, (run.team ? run.team.morale : 50) - 50) / 500;
    // The people in your corner make you better.
    const sk = relOf(run, 'sidekick');
    if (sk && sk.bond >= 60 && check.stat === 'power') p += 0.03;
    if (relOf(run, 'mentor')) p += check.stat === 'wits' ? 0.04 : 0.02;
    const pt = relOf(run, 'partner');
    if (pt && pt.bond >= 70 && check.stat === 'charm') p += 0.03;
    if (relOf(run, 'ally')) p += 0.03;
    if (check.diff === 'rival' && r && r.id === run.nemesis) p -= 0.04;
    if (check.diff === 'rival' && r && r.tracked) p += 0.08;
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
    if (fx.retire || fx.end || fx.die) out.push({ text: 'ENDS CAREER', good: false, mag: 99 });
    // Keep the three that matter most and avoid duplicate labels.
    const seen = {};
    return out
      .sort((a, b) => b.mag - a.mag)
      .filter((t) => (seen[t.text.slice(1)] ? false : (seen[t.text.slice(1)] = true)))
      .slice(0, 3)
      .map(({ text, good }) => ({ text, good }));
  }

  // ---------- power moves ----------
  // A signature option injected into crisis events, written per power and scene tag.
  const MOVE_BASE = {
    fight: { ok: { win: 1, city: 5, media: 5, saves: 8, rivalGrudge: 8 }, fail: { loss: 1, injury: 'minor', city: -3, casualties: 1 } },
    fire: { ok: { saves: 35, city: 7, media: 4 }, fail: { saves: 12, casualties: 3, injury: 'minor', burnout: 6 } },
    rescue: { ok: { saves: 40, city: 7, media: 4 }, fail: { saves: 15, casualties: 3, burnout: 6 } },
    disaster: { ok: { saves: 120, city: 8, gov: 4 }, fail: { saves: 60, casualties: 8, injury: 'minor', burnout: 8 } },
    crowd: { ok: { city: 7, gov: 3, saves: 10 }, fail: { city: -5, media: -4 } },
    mystery: { ok: { wits: 2, gov: 5, city: 4, saves: 3 }, fail: { burnout: 6, media: -3 } },
  };
  function buildMove(run, ev, ctx) {
    const P = powerOf(run);
    if (!P.moves || !ev.tags) return null;
    const tag = ev.tags.find((t) => P.moves[t]);
    if (!tag) return null;
    const m = P.moves[tag];
    const base = MOVE_BASE[tag];
    const rival = rivalFor(run, ctx);
    const cost = P.perkRemovesCost && hasPerk(run, 'p_' + run.hero.power) ? {} : P.cost || {};
    const ok = Object.assign({}, base.ok, cost, m.fx || {});
    const fail = Object.assign({}, base.fail, cost);
    if (tag === 'fight' && rival) {
      ok.encounter = 1;
      fail.encounter = 1;
      if (ctx.rival && !ev.noJail) ok.rival = 'jailed';
    }
    return {
      label: m.label,
      check: { stat: m.stat || P.stat || 'power', diff: tag === 'fight' && rival ? 'rival' : 45, mod: -8, move: true },
      fx: ok,
      text: m.text,
      fail: { fx: fail, text: m.fail || 'Your {power} misfires at the worst moment.' },
      move: true,
    };
  }

  // A team-up option: whoever is in your corner can take a share of the work,
  // and the risk. Bond makes it easier; failure can cost them.
  const ASSIST_LABEL = {
    fight: ['Tag in {X}. Two on one.', 'Let {X} flank while you hit high', 'Back to back with {X}'],
    fire: ['{X} clears the floors while you fight the fire', 'Send {X} up the stairwell, you take the roof'],
    rescue: ['Split the rescue with {X}', '{X} takes the east side, you take the west'],
    disaster: ['Coordinate it with {X}', 'You hold it, {X} gets people out'],
    crowd: ['Let {X} work the crowd with you', '{X} talks, you keep the peace'],
    mystery: ['Work the case with {X}', 'Put {X} on the paper trail'],
  };
  const ASSIST_STAT = { fight: 'power', fire: 'power', rescue: 'power', disaster: 'wits', crowd: 'charm', mystery: 'wits' };
  function assistCandidates(run) {
    const out = [];
    for (const r of run.rels) {
      if (r.status !== 'ok' || (r.out || 0) > run.issue) continue;
      if (r.role === 'sidekick' || r.role === 'ally') out.push({ kind: 'rel', id: r.id, label: relLabel(r), bond: r.bond + (r.role === 'ally' ? 10 : 0), role: r.role });
      if (r.role === 'contact') out.push({ kind: 'rel', id: r.id, label: relLabel(r), bond: r.bond, role: 'contact', only: ['mystery', 'crowd'] });
      if (r.role === 'mentor' && run.age < 40) out.push({ kind: 'rel', id: r.id, label: relLabel(r), bond: r.bond - 5, role: 'mentor', only: ['mystery', 'fight'] });
    }
    if (teamOn(run) && mates(run).length) out.push({ kind: 'team', id: 'team', label: run.team.name, bond: run.team.morale + 5, role: 'team' });
    return out;
  }
  function buildAssist(run, ev, ctx, rng) {
    if (!ev.tags || ev.noAssist) return null;
    const tag = ev.tags.find((t) => ASSIST_LABEL[t]);
    if (!tag) return null;
    // Events that already give the cast a part don't need a second one.
    if (ev.choices.some((c) => /\{(sidekick|mentor|ally|team|teammate)\}/.test(c.label || ''))) return null;
    const cands = assistCandidates(run).filter((c) => !c.only || c.only.includes(tag));
    if (!cands.length) return null;
    const who = cands.slice().sort((a, b) => b.bond - a.bond)[0];
    const base = MOVE_BASE[tag];
    const rival = rivalFor(run, ctx);
    const ok = Object.assign({}, base.ok, { assist: { id: who.id, ok: true } });
    if (ok.media) ok.media = Math.ceil(ok.media / 2);
    const fail = Object.assign({}, base.fail, { assist: { id: who.id, ok: false } });
    delete fail.injury;
    if (tag === 'fight' && rival) {
      ok.encounter = 1;
      fail.encounter = 1;
      if (ctx.rival && !ev.noJail) ok.rival = 'jailed';
    }
    const name = who.kind === 'team' ? cap(who.label) : who.label;
    const label = rng.pick(ASSIST_LABEL[tag]).replace('{X}', name);
    const stat = ASSIST_STAT[tag];
    const diff = tag === 'fight' && rival ? 'rival' : 50;
    const mod = -Math.round((who.bond - 50) / 3) - (who.role === 'team' ? 6 : who.role === 'ally' ? 4 : 0);
    return {
      label,
      check: { stat, diff, mod: diff === 'rival' ? mod : 0, assist: true, flat: diff === 'rival' ? 0 : mod },
      fx: ok,
      text: who.kind === 'team' ? cap(who.label) + ' hits the scene like a freight train. It’s over in minutes, and it’s a team photo on the front page.' : name + ' is exactly where you need them, exactly when you need them. You don’t even have to say anything anymore.',
      fail: { fx: fail, text: who.kind === 'team' ? 'Too many cooks. {Team} trips over each other and somebody pays for it.' : name + ' zigs when you zag. They pay for it.' },
      assist: true,
    };
  }

  // A GEAR option: whatever you carry that fits this kind of crisis.
  function buildGear(run, ev, ctx, rng) {
    if (!ev.tags || ev.noGear || !run.gear) return null;
    const owned = rng.shuffle(run.gear.filter((g) => !g.broken).map((g) => gearDef(g.id)).filter((d) => d && d.tags));
    for (const d of owned) {
      const tag = ev.tags.find((t) => d.tags.includes(t) && MOVE_BASE[t]);
      if (!tag) continue;
      const base = MOVE_BASE[tag];
      const rival = rivalFor(run, ctx);
      const ok = Object.assign({}, base.ok, { gearUse: { id: d.id, ok: true } });
      const fail = Object.assign({}, base.fail, { gearUse: { id: d.id, ok: false } });
      if (d.id === 'drone') ok.media = (ok.media || 0) + 4;
      if (tag === 'fight' && rival) {
        ok.encounter = 1;
        fail.encounter = 1;
        if (d.id === 'tracker') ok.tracked = true;
        else if (ctx.rival && !ev.noJail) ok.rival = 'jailed';
      }
      return {
        label: d.labels[tag],
        check: { stat: d.stat, diff: tag === 'fight' && rival ? 'rival' : 45, mod: -10, gearBonus: 0.05 },
        fx: ok,
        text: d.id === 'tracker' ? 'The dart sticks. Wherever they run now, you’ll know.' : 'The ' + d.name.toLowerCase() + ' does exactly what it was built to do.',
        fail: { fx: fail, text: 'The ' + d.name.toLowerCase() + ' fails you at the worst possible moment.' },
        gear: d.id,
      };
    }
    return null;
  }

  // ---------- saga selection ----------
  function sagaOptions(run, q) {
    const done = run.flags.sagasDone || [];
    return HC.events.deck.filter((e) => e.saga && e.beat === 1 && !done.includes(e.saga) && (!e.minAge || run.age >= e.minAge) && (!e.maxAge || run.age <= e.maxAge) &&
      (!e.minIssue || run.issue >= e.minIssue) && (!e.eras || e.eras.includes(q.era)) && (!e.originSaga || e.originSaga === run.hero.origin) &&
      (!e.when || e.when(run, q)) && needsOk(run, e));
  }
  // Your own origin's saga comes first; the newer, more personal sagas are favored.
  function sagaWeight(run, q, e) {
    let w = typeof e.w === 'function' ? e.w(run, q) : e.w || 1;
    if (e.originSaga) w *= 1000;
    else if (e.omen) w *= 2.2;
    if (e.needs && e.needs.includes('nemesis')) w *= 1.6;
    return w;
  }
  // One issue before a saga starts, pick it and whisper about it.
  function sagaOmen(run, rng, res) {
    if (run.sagaNext || run.issue !== run.nextSaga - 1) return;
    const q = helpers(run);
    const opts = sagaOptions(run, q);
    if (!opts.length) return;
    const ev = rng.weighted(opts, (e) => sagaWeight(run, q, e));
    run.sagaNext = ev.id;
    if (ev.omen) res.omen = fill(run, ev.omen, { place: rng.pick(HC.data.PLACES), district: rng.int(0, 5) });
  }

  // ---------- two alarms at once ----------
  const CRISIS = ['fight', 'fire', 'rescue', 'disaster', 'crowd'];
  const firstSentence = (t) => (t.match(/^.*?[.!?](\s|$)/) || [t])[0].trim();
  function buildAlarm(run, rng, pool) {
    const crisis = pool.filter((e) => !e.once && !e.cast && (e.tags || []).some((t) => CRISIS.includes(t)));
    if (crisis.length < 4) return null;
    const a = rng.weighted(crisis, (e) => (typeof e.w === 'function' ? 1 : e.w || 1));
    const b = rng.weighted(crisis.filter((e) => e.id !== a.id), (e) => (typeof e.w === 'function' ? 1 : e.w || 1));
    if (!a || !b) return null;
    const ca = bindNeeds(run, rng, a, null);
    const cb = bindNeeds(run, rng, b, null);
    if (!ca || !cb) return null;
    if (cb.place === ca.place) {
      cb.place = rng.pick(HC.data.PLACES.filter((x) => x !== ca.place));
      cb.district = districtOf(run, cb.place);
    }
    const say = (ev, ctx) => {
      const title = fill(run, pickText(rng, ev.title, run, ctx), ctx);
      return { title, desc: firstSentence(fill(run, pickText(rng, ev.text, run, ctx), ctx)), place: ctx.place };
    };
    const A = say(a, ca);
    const B = say(b, cb);
    const cap1 = (x) => x.charAt(0).toUpperCase() + x.slice(1);
    const id = 'alarm_' + run.issue;
    for (const k of Object.keys(run.custom)) if (k.indexOf('alarm_') === 0) delete run.custom[k];
    const skip = (ev, ctx, S) => ({ id: ev.id, title: S.title, place: S.place, district: ctx.district, tags: ev.tags, rival: ctx.rival || null });
    run.custom[id] = {
      id, custom: true, alarm: true, title: 'Two Alarms', scene: 'red', art: 'city', sfx: 'WEEOO WEEOO', cover: 'TWO ALARMS!',
      text: 'Two calls hit the scanner in the same second, from opposite ends of the city. One: ' + A.desc + ' Two: ' + B.desc + ' You can only be in one place.',
      choices: [
        { label: cap1(A.place) + ': ' + A.title, fx: { queue: a.id, queueCtx: ca, noTime: true, alarmSkip: skip(b, cb, B) }, text: 'You go. Behind you, the other call keeps ringing.' },
        { label: cap1(B.place) + ': ' + B.title, fx: { queue: b.id, queueCtx: cb, noTime: true, alarmSkip: skip(a, ca, A) }, text: 'You go. Behind you, the other call keeps ringing.' },
      ],
    };
    run.lastAlarm = run.issue;
    return { ev: run.custom[id], ctx: { place: A.place, civ: ca.civ, district: ca.district } };
  }

  // ---------- turn flow ----------
  function arcDue(run) {
    const a = run.arc;
    if (a.done || run.issue < a.next) return null;
    const q = helpers(run);
    // Skip a chapter that can no longer happen (its villain is gone, say) rather than stalling the story.
    for (let guard = 0; guard < 6; guard++) {
      const steps = HC.events.deck.filter((e) => e.origin === a.origin && e.step === a.step + 1);
      if (!steps.length) {
        a.done = true;
        return null;
      }
      const ok = steps.find((e) => (!e.when || e.when(run, q)) && needsOk(run, e));
      if (ok) return ok;
      a.step++;
    }
    return null;
  }

  function pickEvent(run, rng) {
    const q = helpers(run);
    // Forced follow-ups first (chains, then crises the player can't dodge).
    while (run.queue.length) {
      const next = run.queue.shift();
      const ev = evById(run, next.id);
      if (ev) {
        const ctx = bindNeeds(run, rng, ev, next.ctx);
        if (ctx) return { ev, ctx };
      }
    }
    for (const id of ['breakdown', 'unmasked', 'body_quits', 'last_call', 'final_bell']) {
      const ev = HC.events.byId[id];
      if (ev && ev.when(run, q)) {
        const ctx = bindNeeds(run, rng, ev, null);
        if (ctx) return { ev, ctx };
      }
    }
    // A crossover event every ten or so issues.
    if (run.issue >= run.nextCrossover) {
      const done = run.flags.crossoversDone || [];
      const opts = HC.events.deck.filter((e) => e.crossover && e.beat === 1 && !done.includes(e.crossover) && (!e.when || e.when(run, q)));
      if (opts.length) {
        const ev = rng.pick(opts);
        const ctx = bindNeeds(run, rng, ev, null);
        if (ctx) {
          run.nextSaga = Math.max(run.nextSaga, run.issue + 4);
          return { ev, ctx };
        }
      }
    }
    // Early on, everyone picks who is in their corner.
    if (run.issue >= 2 && !run.flags.castPicked) {
      run.flags.castPicked = true;
      const ev = HC.events.byId.cast_first;
      if (ev) {
        const ctx = bindNeeds(run, rng, ev, null);
        if (ctx) return { ev, ctx };
      }
    }
    // A mid-career challenge, every seven to ten issues.
    if (!run.contract && run.issue >= run.nextContract && HC.events.byId.contract_offer) {
      run.nextContract = run.issue + rng.int(7, 10);
      const defs = HC.world.CONTRACTS.filter((c) => !c.test(run, { base: c.start ? c.start(run) : null }) && (c.id !== 'district' || (run.districts || []).some((d) => d.safety < 65)));
      if (defs.length) {
        const c = rng.pick(defs);
        const ev = HC.events.byId.contract_offer;
        const ctx = bindNeeds(run, rng, ev, { contract: c.id, contractBase: c.start ? c.start(run) : null });
        if (ctx) return { ev, ctx };
      }
    }
    // A saga: several issues back to back.
    if (run.issue >= run.nextSaga) {
      const done = run.flags.sagasDone || [];
      const opts = sagaOptions(run, q);
      const pre = run.sagaNext && opts.find((e) => e.id === run.sagaNext);
      run.sagaNext = null;
      if (opts.length) {
        const ev = pre || rng.weighted(opts, (e) => sagaWeight(run, q, e));
        const ctx = bindNeeds(run, rng, ev, null);
        if (ctx) {
          run.flags.sagasDone = done.concat(ev.saga);
          return { ev, ctx };
        }
      }
      run.nextSaga = run.issue + 2;
    }
    // Now and then an issue in a completely different genre.
    if (run.issue >= run.nextGenre) {
      run.nextGenre = run.issue + rng.int(9, 14);
      const done = run.flags.genresDone || [];
      const opts = HC.events.deck.filter((e) => e.genre && !done.includes(e.genre) && !run.seen[e.id] && (!e.when || e.when(run, q)) && needsOk(run, e));
      if (opts.length) {
        const ev = rng.pick(opts);
        const ctx = bindNeeds(run, rng, ev, null);
        if (ctx) {
          run.flags.genresDone = done.concat(ev.genre);
          return { ev, ctx };
        }
      }
    }
    // Callbacks whose time has come.
    const dueSeed = run.seeds.find((s) => s.due <= run.issue);
    if (dueSeed) {
      run.seeds.splice(run.seeds.indexOf(dueSeed), 1);
      const ev = HC.events.deck.find((e) => e.seed === dueSeed.id);
      if (ev && (!ev.when || ev.when(run, q, dueSeed.ctx))) {
        const ctx = bindNeeds(run, rng, ev, dueSeed.ctx);
        if (ctx) return { ev, ctx };
      }
    }
    // The origin storyline advances when its next chapter is due.
    const arc = arcDue(run);
    if (arc && rng.chance(0.75)) {
      const ctx = bindNeeds(run, rng, arc, null);
      if (ctx) return { ev: arc, ctx };
    }
    const era = q.era;
    const city = HC.world.CITY_TYPES.find((c) => c.id === run.cityType) || { weights: {} };
    const chaos = run.mods.includes('chaos');
    const pool = HC.events.deck.filter((ev) => {
      if (ev.forced || ev.chain || ev.seed || ev.crossover || ev.saga || ev.step || ev.genre) return false;
      if (run.skip[ev.id]) return false;
      if (ev.power && ev.power !== run.hero.power) return false;
      if (ev.origin && ev.origin !== run.hero.origin) return false;
      if (ev.city && ev.city !== run.cityType) return false;
      if (ev.secret && ev.secret !== run.secret) return false;
      if (ev.job && (run.job.status !== 'ok' || run.job.id === 'none' || (ev.job !== '*' && ev.job !== run.job.id))) return false;
      if (ev.once && run.seen[ev.id]) return false;
      if (ev.motive && !run.flags['motive_' + ev.motive]) return false;
      if ((run.cooldowns[ev.id] || 0) > run.issue) return false;
      if (ev.eras && !ev.eras.includes(era)) return false;
      if (ev.minAge && run.age < ev.minAge) return false;
      if (ev.maxAge && run.age > ev.maxAge) return false;
      if (ev.minIssue && run.issue < ev.minIssue) return false;
      if (ev.when && !ev.when(run, q)) return false;
      return needsOk(run, ev);
    });
    // Sometimes two emergencies at once, and you only get to one.
    if (run.issue >= 3 && run.issue - (run.lastAlarm || 0) >= 5 && !run.over && rng.chance(0.22)) {
      const alarm = buildAlarm(run, rng, pool);
      if (alarm) return alarm;
    }
    for (let tries = 0; tries < 20 && pool.length; tries++) {
      const ev = rng.weighted(pool, (e) => {
        let w = typeof e.w === 'function' ? e.w(run, q) : e.w || 1;
        if (e.ew && e.ew[era] != null) w *= e.ew[era];
        for (const t of e.tags || []) if (city.weights[t]) w *= city.weights[t];
        if (e.power) w *= 2.4;
        else if (e.city || e.secret || e.job || e.trait) w *= 1.6;
        else if (e.cast) w *= 4;
        else if (e.local) w *= 4;
        else if (e.motive) w *= 2.5;
        if (chaos) w *= 0.3 + ((HC.hashString(e.id + run.issue) % 100) / 100) * 2.4;
        return w / (1 + (run.seen[e.id] || 0) * 0.9);
      });
      if (!ev) break;
      const ctx = bindNeeds(run, rng, ev, null);
      if (ctx) return { ev, ctx };
      pool.splice(pool.indexOf(ev), 1);
    }
    if (arc) {
      const ctx = bindNeeds(run, rng, arc, null);
      if (ctx) return { ev: arc, ctx };
    }
    return { ev: HC.events.byId.quiet_season, ctx: bindNeeds(run, rng, HC.events.byId.quiet_season, null) };
  }

  const pickText = (rng, t, run, ctx) => {
    const v = typeof t === 'function' ? t(run, ctx) : t;
    return Array.isArray(v) ? rng.pick(v) : v;
  };

  function startTurn(run) {
    if (run.over || run.current) return run.current;
    upgrade(run);
    const rng = HC.makeRng(run);
    const { ev, ctx } = pickEvent(run, rng);
    run.seen[ev.id] = (run.seen[ev.id] || 0) + 1;
    run.cooldowns[ev.id] = run.issue + cooldownIssues(ev.cd);
    const q = helpers(run);
    let base = ev.choices.map((c, i) => ({ c, i })).filter(({ c }) => !c.when || c.when(run, q, ctx));
    const extra = {};
    const move = buildMove(run, ev, ctx);
    if (move && base.length < 4) {
      extra[100] = move;
      base.push({ c: move, i: 100 });
    }
    const assist = base.length < 5 ? buildAssist(run, ev, ctx, rng) : null;
    if (assist) {
      extra[101] = assist;
      base.push({ c: assist, i: 101 });
    }
    const gear = base.length < 5 ? buildGear(run, ev, ctx, rng) : null;
    if (gear) {
      extra[102] = gear;
      base.push({ c: gear, i: 102 });
    }
    // Inside a saga or crossover, the extra options carry the story forward too.
    if (ev.saga || ev.crossover) {
      const cont = ev.choices.map((c) => c.fx && c.fx.queue).find(Boolean);
      if (cont) {
        for (const k of Object.keys(extra)) {
          const x = extra[k];
          extra[k] = Object.assign({}, x, { fx: Object.assign({}, x.fx, { queue: cont, noTime: true }), fail: x.fail ? Object.assign({}, x.fail, { fx: Object.assign({}, x.fail.fx, { queue: cont, noTime: true }) }) : x.fail });
        }
      }
    }
    const rival = rivalFor(run, ctx);
    // Burnout: one option gets shaky hands.
    const shakyIdx = run.burnout >= 70 && base.length > 1 ? rng.pick(base).i : -1;
    const choices = base.map(({ c, i }) => {
      const shaky = i === shakyIdx;
      const ch = c.check ? chanceOf(run, c.check, ctx, shaky, ev.tags) : null;
      const tags = tagsFor(c.fx);
      if (ch != null) tags.unshift({ text: ch >= 0.7 ? 'SAFE BET' : ch >= 0.45 ? 'RISKY' : 'LONG SHOT', good: ch >= 0.7, risk: true });
      if (c.check && c.check.diff === 'rival' && rival && rival.adapt && rival.adapt[c.check.stat] > 0 && !hasPerk(run, 'adaptive')) tags.unshift({ text: 'THEY’RE READY', good: false, risk: true });
      if (c.move) tags.unshift({ text: 'SIGNATURE', good: true, move: true });
      if (c.assist) tags.unshift({ text: 'TEAM-UP', good: true, team: true });
      if (c.gear) tags.unshift({ text: 'GEAR', good: true, gear: true });
      if (shaky) tags.unshift({ text: 'SHAKY', good: false, risk: true });
      return { i, label: fill(run, c.label, ctx), tags: tags.slice(0, 4), shaky, move: !!c.move, assist: !!c.assist, gear: c.gear || null, pct: ch != null ? Math.round(ch * 100) : null };
    });
    // One risky choice may become a playable mini-game instead of a dice roll.
    if (HC.games && run.issue - (run.lastGame != null ? run.lastGame : -9) >= 1) {
      const src = (c) => (c.i >= 100 ? extra[c.i] : ev.choices[c.i]);
      const cands = choices.filter((c) => HC.games.kindFor(run, ev, src(c), ctx));
      const forced = cands.find((c) => src(c).game);
      if (cands.length && (forced || rng.chance(0.8))) {
        const c = forced || cands[0];
        c.game = HC.games.build(HC.games.kindFor(run, ev, src(c), ctx), run, rng, ev, ctx, src(c));
        if (c.game) c.tags = [{ text: 'PLAY IT', good: true, play: true }].concat(c.tags.filter((t) => !t.risk || t.text === 'SHAKY')).slice(0, 4);
      }
    }
    const crossover = ev.crossover ? { name: ev.crossoverName || ev.crossover, beat: ev.beat, of: ev.beats || 3 } : ev.saga ? { name: ev.sagaName || ev.saga, beat: ev.beat, of: ev.beats || 3, saga: true } : null;
    run.current = {
      id: ev.id,
      title: fill(run, pickText(rng, ev.title, run, ctx), ctx),
      caption: fill(run, pickText(rng, ev.caption, run, ctx) || defaultCaption(run), ctx),
      text: fill(run, pickText(rng, ev.text, run, ctx), ctx),
      say: ev.say ? fill(run, pickText(rng, ev.say, run, ctx), ctx) : null,
      sfx: fill(run, ev.sfx || '', ctx),
      scene: ev.scene || 'cyan',
      art: ev.art || (ctx.rival || ctx.villain ? 'villain' : 'hero'),
      villain: ctx.villain ? { ...ctx.villain } : rival ? { ...rival } : null,
      kind: ev.step ? 'origin' : ev.crossover ? 'crossover' : ev.saga ? 'saga' : ev.power ? 'power' : ev.seed ? 'callback' : ev.city ? 'city' : ev.secret ? 'secret' : ev.job ? 'job' : ev.ending ? 'ending' : ev.cast ? 'cast' : null,
      kindText: ev.kindLabel || (ev.alarm ? 'Two alarms' : ev.local ? 'Your block' : null),
      genre: ev.genre || null,
      silent: !!ev.silent,
      crossover,
      ctx,
      extra,
      choices,
    };
    if (ev.cover) markIssue(run, fill(run, ev.cover, ctx), run.current.title);
    return run.current;
  }

  function defaultCaption(run) {
    const yrs = Math.round(run.lastJump / 4);
    const words = ['', '', 'Two', 'Three', 'Four'];
    let lead = '';
    if (run.issue > 0 && run.lastJump > 0) lead = yrs <= 1 ? 'A year later… ' : words[yrs] ? words[yrs] + ' years later… ' : 'Years later… ';
    if (run.issue > 0 && run.lastJump === 0) lead = 'Moments later… ';
    return lead + run.cityName + ', ' + run.year + '.';
  }

  function snapshotOf(run) {
    const copy = Object.assign({}, run, { snapshot: null });
    return JSON.stringify(copy);
  }

  // moves: the player's inputs if the choice was played as a mini-game.
  function choose(run, idx, moves) {
    const cur = run.current;
    if (!cur || run.result) return run.result;
    const ev = evById(run, cur.id);
    const pick = cur.choices.find((c) => c.i === idx) || cur.choices[0];
    const choice = pick.i >= 100 ? cur.extra[pick.i] : ev.choices[pick.i];
    upgrade(run);
    run.snapshot = snapshotOf(run);
    const rng = HC.makeRng(run);
    const ctx = cur.ctx;
    const res = { text: '', deltas: {}, bursts: [], notes: [], outcome: null, where: ctx.place, choice: pick.label, traits: [] };
    let fx = choice.fx;
    let text = choice.text;
    const rival = rivalFor(run, ctx);
    if (choice.check) {
      let p = chanceOf(run, choice.check, ctx, pick.shaky, ev.tags);
      if (pick.game && Array.isArray(moves)) {
        const perf = HC.games.score(pick.game, moves);
        p = HC.games.oddsFor(perf, p);
        res.game = { kind: pick.game.kind, perf, summary: HC.games.summary(pick.game, perf) };
        run.lastGame = run.issue;
        run.counters.games = (run.counters.games || 0) + 1;
      }
      let ok = rng.chance(p);
      if (!ok && hasGear(run, 'coin')) {
        ok = true;
        const coin = run.gear.find((g) => g.id === 'coin');
        coin.uses = 0;
        coin.broken = true;
        res.notes.push('You flip the lucky coin. Heads. It never comes up heads again.');
      }
      res.roll = { pct: Math.round(p * 100), ok };
      res.outcome = ok ? 'ok' : 'fail';
      if (!ok) {
        fx = (choice.fail && choice.fail.fx) || {};
        text = (choice.fail && choice.fail.text) || 'It goes badly.';
      }
      // Villains learn: beat them one way and they'll be ready for it next time.
      if (rival && choice.check.diff === 'rival' && run.rivals.includes(rival)) {
        rival.adapt = rival.adapt || { power: 0, wits: 0, charm: 0 };
        if (ok) {
          rival.adapt[choice.check.stat] = (rival.adapt[choice.check.stat] || 0) + 1;
          rival.scars = (rival.scars || 0) + 1;
        } else if (fx.loss || (fx.injury && !fx.win)) {
          rival.power = Math.min(99, rival.power + 4);
          rival.rank = (rival.rank || 0) + 1;
          if (rival.rank === 2 && !rival.epithet) {
            rival.epithet = rng.pick(HC.data.EPITHETS);
            res.notes.push(rival.name + ' is stronger now. They call themself ' + rivalFull(rival) + '.');
            logIt(run, rival.name + ' grew into ' + rivalFull(rival) + '.', 'rival', 3);
          }
        }
      }
    } else if (pick.shaky) {
      fx = Object.assign({}, fx, { burnout: (fx && fx.burnout ? fx.burnout : 0) + 4 });
    }
    if (choice.move) run.counters.moves++;
    if (choice.assist) run.counters.teamups++;
    applyFx(run, rng, fx || {}, ctx, res, choice.trait);
    if (res.game && res.game.kind === 'fight' && res.outcome === 'ok' && res.game.perf < 0.34) {
      run.body -= 10;
      res.deltas.body = (res.deltas.body || 0) - 10;
      res.notes.push('You won, but you took a beating doing it.');
    }
    res.text = fill(run, typeof text === 'function' ? text(run, ctx, res) : text || '', ctx);
    if (!run.over) res.echo = echoLine(run, ev, res, ctx, rng);
    res.headline = headlineFor(run, ev, res, fx || {}, ctx);
    if (fx && fx.log) logIt(run, fill(run, fx.log, ctx), fx.kind || 'event', fx.w || 2);
    // The origin storyline moves forward.
    if (ev.step && run.arc.origin === ev.origin) {
      run.arc.step = ev.step;
      run.arc.next = run.issue + rng.int(3, 4);
      if (ev.final || (fx && fx.arcEnd)) run.arc.done = true;
    }
    if (ev.crossover) {
      if (ev.beat >= (ev.beats || 3) || !(fx && fx.queue)) {
        run.flags.crossoversDone = (run.flags.crossoversDone || []).concat(ev.crossover);
        run.nextCrossover = run.issue + rng.int(13, 16);
        run.counters.crossovers++;
      }
    }
    if (ev.saga && !(fx && fx.queue)) {
      run.nextSaga = run.issue + rng.int(SAGA_GAP[0], SAGA_GAP[1]);
      run.counters.sagas++;
      logIt(run, 'Lived through ' + (ev.sagaName || ev.saga) + '.', 'saga', 3);
    }
    if (ev.seed) run.counters.callbacks++;
    checkNemesis(run, rng, res);
    // Big moments draw the cameras.
    if (!run.over && !run.pendingPress && !ev.crossover && !(ev.saga && fx && fx.queue) && run.issue - (run.lastPress != null ? run.lastPress : -99) >= 6) {
      const kinds = res.bursts.map((b) => b.kind);
      const big = kinds.some((k) => ['rival', 'bad', 'milestone', 'injury'].includes(k)) || !!(fx && fx.cover);
      if ((big && rng.chance(0.3)) || rng.chance(0.02)) {
        const topic = fx && fx.scandal ? 'scandal' : kinds.includes('injury') ? 'injury' : kinds.includes('rival') ? 'rival' : 'general';
        run.pendingPress = { topic, ctx: {} };
      }
    }
    if (run.pendingPress) run.lastPress = run.issue;
    if (!run.over) {
      // Chained follow-ups happen right away; otherwise skip ahead.
      let jump;
      if (run.queue.length) jump = run.queue[0].noTime ? 0 : 1;
      else jump = run.mods.includes('chaos') ? rng.int(2, 12) : Math.max(3, Math.round(rng.pick(JUMPS) * jumpScale(run)));
      for (let i = 0; i < jump && !run.over; i++) endSeason(run, rng, res);
      run.lastJump = jump;
      run.issue++;
      checkContract(run, rng, res);
      if (!run.queue.length) sagaOmen(run, rng, res);
      const nx = run.queue[0] && run.queue[0].noTime ? evById(run, run.queue[0].id) : null;
      if (nx && nx.teaser) res.teaser = fill(run, nx.teaser, run.queue[0].ctx || ctx);
      const due = PERK_ISSUES.find((n) => run.issue >= n && !run.perkDone.includes(n));
      if (!run.over && due != null && !run.queue.length) {
        run.perkDone.push(due);
        run.pendingPerk = { options: draftPerks(run, rng) };
      }
    }
    run.result = res;
    if (run.over) run.current = null;
    return res;
  }

  function next(run) {
    run.current = null;
    run.result = null;
  }

  // ---------- the rest of your life, in one line ----------
  // A short follow-up that ties the outcome to the people and choices around you.
  function echoLine(run, ev, res, ctx, rng) {
    if (ev.alarm || ev.silent || !rng.chance(0.5)) return null;
    const ok = res.outcome !== 'fail';
    const out = [];
    const sk = relOf(run, 'sidekick');
    const pt = relOf(run, 'partner');
    const mt = relOf(run, 'mentor');
    const nem = nemesisOf(run);
    const bodega = localOf(run, 'bodega');
    const cabbie = localOf(run, 'cabbie');
    const kid = localOf(run, 'kid');
    if (sk) out.push(ok ? '{sidekick}, from the next rooftop: “Show-off.”' : '{sidekick} doesn’t say anything on the way home. They don’t have to.');
    if (pt) out.push(ok ? 'At home, {partner} has the news on with the sound off, waiting for your key in the door.' : '{partner} cleans the cut on your forehead and doesn’t ask. You love them for not asking.');
    if (mt) out.push(ok ? '{mentor} would have done it differently. They’ll tell you so on Tuesday.' : '{mentor} calls. “Again tomorrow. Six a.m.”');
    if (nem && nem.status === 'active' && ctx.rival !== nem.id) out.push('Somewhere across town, {nemesis} watches the footage and takes notes.');
    if (bodega && ok) out.push('{bodega} tapes the front page to the bodega window, next to the lottery numbers.');
    if (bodega && !ok) out.push('{bodega} sweeps up the glass outside the store without a word.');
    if (cabbie) out.push(ok ? '{cabbie} saw the whole thing from the cab rank, and will be telling fares about it for a year.' : '{cabbie} gives you a ride home and won’t take your money.');
    if (kid && kid.fate == null && ok) out.push('{kid} from your block has drawn a picture of it in crayon, and slips it under your door.');
    if (ctx.district != null && run.districts && ok) out.push('People in {district} will remember this one.');
    if (run.flags.motive_protect) out.push(ok ? 'You started this to protect people. Tonight, you did.' : 'You started this to protect people. Tonight it wasn’t enough.');
    if (run.flags.motive_fame && ok) out.push('The flashbulbs go off, and some part of you still loves it.');
    if (run.flags.motive_justice && !ok) out.push('The system failed them again. So did you.');
    if (run.flags.unmasked) out.push('Your neighbors, who all know who you are now, leave a casserole on your step.');
    if (!out.length) return null;
    return fill(run, rng.pick(out), ctx);
  }

  // Tomorrow's front page.
  function headlineFor(run, ev, res, fx, ctx) {
    const paper = eraFor(run).paper;
    const hero = run.hero.heroName.toUpperCase();
    const rival = rivalFor(run, ctx);
    const vil = rival ? rivalFull(rival).toUpperCase() : 'VILLAIN';
    const place = (ctx.place || run.cityName).replace(/^the /i, '').toUpperCase();
    const ok = res.outcome !== 'fail';
    const tags = ev.tags || [];
    const saves = res.deltas.saves || 0;
    const lost = res.deltas.casualties || 0;
    let text;
    if (fx.cover) text = fill(run, fx.cover, ctx).toUpperCase();
    else if (ev.alarm) text = 'TWO EMERGENCIES, ONE HERO';
    else if (fx.rival === 'jailed' && rival) text = vil + ' BEHIND BARS';
    else if (fx.rival === 'reformed' && rival) text = vil + ' TURNS OVER NEW LEAF';
    else if (fx.rival === 'dead' && rival) text = vil + ' DEAD';
    else if (fx.relStatus === 'dead') text = 'TRAGEDY STRIKES CLOSE TO HOME';
    else if (fx.scandal) text = hero + ' IN HOT WATER';
    else if (tags.includes('fight')) text = ok ? (rival ? hero + ' TROUNCES ' + vil : hero + ' CLEANS UP ' + place) : rival ? vil + ' GETS AWAY' : 'CHAOS AT ' + place;
    else if (tags.includes('rescue') || tags.includes('fire')) text = ok ? 'MIRACLE AT ' + place : 'TRAGEDY AT ' + place;
    else if (tags.includes('disaster')) text = ok ? hero + ' HOLDS THE LINE' : 'DISASTER AT ' + place;
    else if (tags.includes('crowd')) text = ok ? 'CALM RETURNS TO ' + place : 'CITY ON EDGE';
    else if (tags.includes('mystery')) text = ok ? 'CASE CLOSED' : 'TRAIL GOES COLD';
    else return null;
    const bits = [];
    if (saves) bits.push(saves.toLocaleString('en-US') + ' saved');
    if (lost) bits.push(lost + ' dead');
    if (res.districtShift && run.districts) bits.push(run.districts[res.districtShift.id].name + (res.districtShift.d > 0 ? ' safer' : ' more dangerous'));
    return { paper, text, sub: bits.join(' · ') };
  }

  // ---------- challenges ----------
  function checkContract(run, rng, res) {
    const c = run.contract;
    if (!c || run.over) return;
    const def = HC.world.CONTRACTS.find((x) => x.id === c.id);
    if (!def) {
      run.contract = null;
      return;
    }
    const pass = def.test(run, c);
    if (pass && (!def.passAtEnd || run.issue >= c.due)) {
      run.contract = null;
      run.contractsDone = (run.contractsDone || 0) + 1;
      applyFx(run, rng, def.reward, {}, res);
      if (def.hq) run.hq[def.hq] = Math.min(2, (run.hq[def.hq] || 0) + 1);
      res.bursts.push({ text: 'CHALLENGE COMPLETE!', kind: 'milestone' });
      const spare = HC.world.GEAR.filter((g) => !g.gift && !run.gear.some((x) => x.id === g.id));
      if (spare.length && rng.chance(0.5)) applyFx(run, rng, { gear: rng.pick(spare).id }, {}, res);
      res.notes.push('Challenge complete: ' + contractLabel(run, def.id, c.base) + '.');
      logIt(run, 'Met the challenge: ' + contractLabel(run, def.id, c.base).toLowerCase() + '.', 'goal', 3);
    } else if (run.issue >= c.due) {
      run.contract = null;
      applyFx(run, rng, { media: -4, burnout: 4 }, {}, res);
      res.notes.push('Challenge failed: ' + contractLabel(run, def.id, c.base) + '.');
      logIt(run, 'Fell short of a challenge.', 'goal', 1);
    }
  }
  const ambitionOf = (run) => (run.ambition ? HC.world.AMBITIONS.find((a) => a.id === run.ambition) : null);

  function cooldownSkip(run, id) {
    const ev = HC.events.byId[id];
    if (ev) run.cooldowns[id] = run.issue + cooldownIssues(ev.cd);
  }
  // The kid on your block grows up into whoever you taught them to be.
  function kidGrows(run, rng, res, ctx) {
    const k = localOf(run, 'kid');
    if (!k || k.fate) return;
    if (k.mood >= 65) {
      k.fate = 'hero';
      const r = addRel(run, rng, 'ally', { name: k.name, alias: rng.pick(GRAD_NAMES), bond: 70 });
      r.xp = 1;
      ctx.rel = r.id;
      res.bursts.push({ text: 'A NEW HERO!', kind: 'good' });
      logIt(run, 'The kid from their block, ' + k.name + ', grew up to become the hero ' + r.alias + '.', 'cast', 6);
    } else if (k.mood >= 40) {
      k.fate = 'cop';
      addRel(run, rng, 'contact', { name: k.name, kin: 'police officer', bond: 60 });
      logIt(run, 'The kid from their block, ' + k.name + ', grew up and joined the police.', 'cast', 4);
    } else {
      k.fate = 'villain';
      const v = makeVillain(run, rng, { style: 'mastermind', realName: k.name, origin: 'the kid from your block', gimmick: 'knows where you live' });
      v.grudge = 70;
      v.turned = true;
      run.rivals.push(v);
      ctx.rival = v.id;
      res.bursts.push({ text: 'NEW RIVAL!', kind: 'rival' });
      logIt(run, 'The kid from their block, ' + k.name + ', grew up to become ' + v.name + '.', 'rival', 6);
    }
  }

  // ---------- nemesis ----------
  // The rival who keeps coming back becomes the one. There is only ever one.
  function checkNemesis(run, rng, res) {
    const cur = nemesisOf(run);
    if (cur && (cur.status === 'active' || cur.status === 'jailed')) return;
    const cands = run.rivals.filter((r) => (r.status === 'active' || r.status === 'jailed') && (r.encounters >= 2 || r.grudge >= 70 || r.turned));
    if (!cands.length) return;
    const n = cands.slice().sort((a, b) => (b.encounters * 12 + b.grudge + (b.turned ? 50 : 0)) - (a.encounters * 12 + a.grudge + (a.turned ? 50 : 0)))[0];
    makeNemesis(run, n, res);
  }
  function makeNemesis(run, n, res) {
    if (run.nemesis === n.id) return;
    const wasOne = !!run.nemesis;
    run.nemesis = n.id;
    n.nemesis = true;
    n.grudge = clamp(n.grudge + 15, 0, 100);
    n.power = Math.min(99, n.power + 3);
    if (res) {
      res.bursts.push({ text: 'NEMESIS!', kind: 'rival' });
      res.notes.push(rivalFull(n) + ' is your nemesis now. They will not stop.');
    }
    logIt(run, rivalFull(n) + ' became ' + (wasOne ? 'their new' : 'their') + ' nemesis.', 'rival', 5);
    markIssue(run, 'NEMESIS!');
  }

  // ---------- perks ----------
  function draftPerks(run, rng) {
    const pool = HC.world.PERKS.filter(
      (p) => !run.perks.includes(p.id) && (!p.power || p.power === run.hero.power) && (!p.origin || p.origin === run.hero.origin) && (!p.when || p.when(run, helpers(run)))
    );
    const own = pool.filter((p) => p.power || p.origin);
    const gen = rng.shuffle(pool.filter((p) => !p.power && !p.origin));
    const out = [];
    if (own.length && rng.chance(0.8)) out.push(rng.pick(own).id);
    for (const p of gen) {
      if (out.length >= 3) break;
      out.push(p.id);
    }
    return out;
  }
  function pickPerk(run, id) {
    if (!run.pendingPerk || !run.pendingPerk.options.includes(id)) return false;
    run.perks.push(id);
    run.pendingPerk = null;
    const p = perkDef(id);
    logIt(run, 'Learned ' + p.name + '.', 'perk', 2);
    if (p.mods && p.mods.power_up) run.stats.power = clamp(run.stats.power + p.mods.power_up, 5, 100);
    if (p.mods && p.mods.wits_up) run.stats.wits = clamp(run.stats.wits + p.mods.wits_up, 5, 100);
    if (p.mods && p.mods.charm_up) run.stats.charm = clamp(run.stats.charm + p.mods.charm_up, 5, 100);
    return true;
  }

  // ---------- headquarters ----------
  const HQ = [
    { id: 'med', label: 'Medical Bay', desc: 'Faster healing, fewer permanent injuries, better odds when you flatline.', cost: [25, 60] },
    { id: 'lab', label: 'Crime Lab', desc: 'Better odds on every Wits check.', cost: [25, 60] },
    { id: 'gym', label: 'Training Room', desc: 'Better odds on every Power check, even as you age.', cost: [25, 60] },
    { id: 'pr', label: 'PR Office', desc: 'Good press lands harder and press conferences go your way.', cost: [20, 50] },
    { id: 'vault', label: 'Safehouse Vault', desc: 'Your secret identity fades faster and your family is harder to reach.', cost: [20, 50] },
  ];
  function buyHq(run, id) {
    const def = HQ.find((h) => h.id === id);
    const lvl = run.hq[id] || 0;
    if (!def || lvl >= 2) return false;
    const cost = def.cost[lvl];
    if (run.cash < cost) return false;
    run.cash -= cost;
    run.hq[id] = lvl + 1;
    logIt(run, 'Built a ' + (lvl ? 'better ' : '') + def.label.toLowerCase() + ' in the hideout.', 'hq', 1);
    return true;
  }

  // ---------- effects ----------
  function shiftTraits(run, fx, explicit, res) {
    const d = {};
    const add = (t, v) => (d[t] = (d[t] || 0) + v);
    if (fx.rival === 'dead') add('mercy', -25);
    if (fx.rival === 'reformed') add('mercy', 15);
    if (fx.rival === 'jailed') add('mercy', 2);
    if (fx.scandal) add('honesty', -8);
    if (fx.media > 0) add('spotlight', Math.ceil(fx.media / 2));
    if (fx.exposure > 0) add('spotlight', 2);
    if (fx.exposure < 0) add('spotlight', -3);
    if (fx.bondRole || fx.addRel === 'sidekick' || (fx.flag && [].concat(fx.flag).includes('team'))) add('team', 5);
    if (fx.casualties > 0 && fx.win) add('mercy', -3);
    for (const src of [fx.trait, explicit]) if (src) for (const [t, v] of Object.entries(src)) add(t, v);
    const before = traitLabels(run).map((x) => x.label);
    for (const [t, v] of Object.entries(d)) run.traits[t] = clamp(run.traits[t] + v, -100, 100);
    const after = traitLabels(run).map((x) => x.label);
    for (const l of after) if (!before.includes(l)) {
      res.traits.push(l);
      res.bursts.push({ text: l.toUpperCase() + '!', kind: 'trait' });
      logIt(run, 'Became known as ' + l.toLowerCase() + '.', 'trait', 3);
    }
  }

  function applyFx(run, rng, fx, ctx, res, explicitTrait) {
    const era = eraFor(run);
    const d = res.deltas;
    const add = (key, v) => (d[key] = (d[key] || 0) + v);
    res.traits = res.traits || [];
    for (const k of APPR) {
      let v = (fx[k] || 0) + (fx.approval || 0);
      if (!v) continue;
      if (v > 0) v = Math.round(v * era.apprMult * (k === 'media' ? 1 + run.hq.pr * 0.25 + perkSum(run, 'media') : 1));
      run.appr[k] = clamp(run.appr[k] + v, 0, 100);
      add(k, v);
    }
    if (fx.body) {
      run.body = Math.min(maxBody(run), run.body + fx.body);
      add('body', fx.body);
    }
    if (fx.burnout) {
      const v = fx.burnout > 0 ? Math.round(fx.burnout * (1 - perkSum(run, 'stress'))) : fx.burnout;
      run.burnout = clamp(run.burnout + v, 0, 100);
      add('burnout', v);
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
      for (const m of [100, 500, 1000, 2500, 5000, 10000]) {
        if (before < m && run.counters.saves >= m) {
          res.bursts.push({ text: m.toLocaleString('en-US') + ' SAVED!', kind: 'milestone' });
          logIt(run, 'Passed ' + m.toLocaleString('en-US') + ' lives saved.', 'milestone', 4);
          markIssue(run, m.toLocaleString('en-US') + ' SAVED!');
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
    const bondMult = 1 + perkSum(run, 'bond');
    if (fx.bond && rel) {
      const v = fx.bond > 0 ? Math.round(fx.bond * bondMult) : fx.bond;
      rel.bond = clamp(rel.bond + v, 0, 100);
      add('bond', v);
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
      const opts = { name: spec.name && fill(run, spec.name, ctx), alias: spec.alias && fill(run, spec.alias, ctx), kin: spec.kin };
      if (spec.role === 'mentor' && run.legacy.mentor && spec.legacy) {
        opts.name = run.legacy.mentor.name;
        opts.alias = run.legacy.mentor.heroName;
        opts.legacyId = run.legacy.mentor.id;
        opts.bond = 60;
      }
      if (spec.role === 'partner' && !opts.name) opts.name = ctx.civ;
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
    if (fx.assist) {
      const a = fx.assist;
      const who = a.id === 'team' ? null : run.rels.find((r) => r.id === a.id);
      if (a.id === 'team' && run.team) {
        run.team.morale = clamp(run.team.morale + (a.ok ? 6 : -8), 0, 100);
        if (!a.ok && rng.chance(0.12)) {
          const m = rng.pick(mates(run));
          if (m) {
            m.status = 'dead';
            res.bursts.push({ text: 'NOOO!', kind: 'bad' });
            res.notes.push(m.alias + ' didn’t make it.');
            logIt(run, m.alias + ' of ' + run.team.name + ' died fighting beside them.', 'loss', 5);
            run.burnout = clamp(run.burnout + 12, 0, 100);
            markIssue(run, 'A HERO FALLS');
          }
        }
      } else if (who) {
        const v = a.ok ? 6 : -6;
        who.bond = clamp(who.bond + v, 0, 100);
        who.xp = (who.xp || 0) + (a.ok ? 2 : 1);
        add('bond', v);
        if (a.ok) res.notes.push(relLabel(who) + ' had your back.');
        else {
          who.out = run.issue + 2;
          if ((who.role === 'sidekick' || who.role === 'ally') && rng.chance(0.08)) {
            who.status = 'dead';
            res.bursts.push({ text: 'NOOO!', kind: 'bad' });
            logIt(run, relLabel(who) + ', your ' + who.role + ', died in the field.', 'loss', 7);
            markIssue(run, 'DEATH IN THE FAMILY');
            run.burnout = clamp(run.burnout + 20, 0, 100);
            res.notes.push(relLabel(who) + ' is gone.');
          } else res.notes.push(relLabel(who) + ' is hurt and out of action for a while.');
        }
      }
      if (a.ok) shiftTraits(run, { trait: { team: 3 } }, null, res);
    }
    if (fx.xp && rel) rel.xp = (rel.xp || 0) + fx.xp;
    if (fx.graduate && rel) {
      rel.role = 'ally';
      rel.alias = fill(run, fx.graduate === true ? rng.pick(GRAD_NAMES) : fx.graduate, ctx);
      rel.bond = clamp(rel.bond + 10, 0, 100);
      res.bursts.push({ text: 'GRADUATED!', kind: 'good' });
      logIt(run, rel.name + ' stepped out of the shadow as ' + rel.alias + '.', 'cast', 5);
      markIssue(run, 'A NEW HERO!');
    }
    if (fx.turnVillain && rel && rel.status !== 'villain') {
      const v = makeVillain(run, rng, { style: fx.turnVillain.style || 'mastermind', name: fx.turnVillain.name || rng.pick(TURNED_NAMES), realName: rel.name, origin: 'once your ' + (rel.kin || rel.role), gimmick: 'knows every one of your moves' });
      v.power = Math.max(v.power, run.stats.power - 5);
      v.grudge = 85;
      v.turned = true;
      v.adapt = { power: 1, wits: 1, charm: 0 };
      run.rivals.push(v);
      rel.status = 'villain';
      ctx.rival = v.id;
      res.bursts.push({ text: 'BETRAYED!', kind: 'rival' });
      logIt(run, relLabel(rel) + ' turned on them and became ' + v.name + '.', 'rival', 7);
      markIssue(run, 'BETRAYAL!');
      makeNemesis(run, v, res);
    }
    if (fx.revive && rel && rel.status === 'dead') {
      rel.status = 'ok';
      rel.bond = clamp(rel.bond - 20, 0, 100);
      logIt(run, relLabel(rel) + ' came back from the dead.', 'cast', 6);
      res.bursts.push({ text: 'ALIVE?!', kind: 'rival' });
    }
    if (fx.relOut && rel) rel.out = run.issue + fx.relOut;
    // The team
    if (fx.flag && [].concat(fx.flag).includes('team') && (!run.team || !run.team.active)) makeTeam(run, rng, fx.teamName && fill(run, fx.teamName, ctx));
    if (fx.unflag && [].concat(fx.unflag).includes('team') && run.team) run.team.active = false;
    if (fx.teamMorale && run.team) run.team.morale = clamp(run.team.morale + fx.teamMorale, 0, 100);
    if (fx.addMate && run.team) {
      const alias = fill(run, fx.addMate.alias || rng.pick(MATE_NAMES), ctx);
      const m = { id: 'm' + run.team.members.length + '_' + rng.int(100, 999), alias, name: HC.names.person(rng), power: fx.addMate.power || rng.pick(MATE_POWERS), status: 'ok', bond: 50 };
      run.team.members.push(m);
      ctx.mate = m.id;
      logIt(run, alias + ' joined ' + run.team.name + '.', 'cast', 2);
    }
    const mate = ctx.mate && run.team && run.team.members.find((m) => m.id === ctx.mate);
    if (fx.mateBond && mate) mate.bond = clamp(mate.bond + fx.mateBond, 0, 100);
    if (fx.mateStatus && mate && mate.status === 'ok') {
      mate.status = fx.mateStatus;
      if (fx.mateStatus === 'dead') {
        res.bursts.push({ text: 'NOOO!', kind: 'bad' });
        logIt(run, mate.alias + ' of ' + run.team.name + ' died.', 'loss', 5);
        markIssue(run, 'A HERO FALLS');
        run.team.morale = clamp(run.team.morale - 15, 0, 100);
        run.burnout = clamp(run.burnout + 12, 0, 100);
      }
      if (fx.mateStatus === 'left') logIt(run, mate.alias + ' quit ' + run.team.name + '.', 'cast', 2);
      if (fx.mateStatus === 'traitor') {
        const v = makeVillain(run, rng, { style: 'mastermind', name: mate.alias, realName: mate.name, origin: 'a former member of ' + run.team.name, gimmick: 'knows the team’s every weakness' });
        v.grudge = 70;
        v.turned = true;
        run.rivals.push(v);
        ctx.rival = v.id;
        res.bursts.push({ text: 'TRAITOR!', kind: 'rival' });
        logIt(run, mate.alias + ' betrayed ' + run.team.name + '.', 'rival', 6);
        run.team.morale = clamp(run.team.morale - 20, 0, 100);
      }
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
      if (fx.rivalPower) rival.power = clamp(rival.power + fx.rivalPower, 20, 99);
      if (fx.win) rival.heroWins++;
      if (fx.loss) rival.heroLosses++;
      if (fx.rival && rival.status !== fx.rival) {
        rival.status = fx.rival;
        const verb = { jailed: 'was locked up', reformed: 'went straight', dead: 'was killed', retired: 'retired', active: 'returned to crime' }[fx.rival];
        if (fx.rival === 'jailed') run.counters.rivalsJailed++;
        if (fx.rival === 'reformed') {
          run.counters.rivalsReformed++;
          res.bursts.push({ text: 'REDEEMED!', kind: 'good' });
        }
        if (fx.rival === 'dead') run.counters.rivalsKilled++;
        logIt(run, rivalFull(rival) + ' ' + verb + '.', 'rival', fx.rival === 'active' ? 2 : 4);
      }
    }
    if (fx.tracked && rival) rival.tracked = true;
    if (fx.makeNemesis && rival && (rival.status === 'active' || rival.status === 'jailed')) makeNemesis(run, rival, res);
    // Sponsors
    if (fx.sign && ctx.offer) {
      const o = ctx.offer;
      if (run.sponsors.some((s) => s.active && s.clause === 'exclusive')) {
        res.notes.push('Your exclusive deal forbids it. The contract is torn up.');
      } else {
        const pay = Math.round(o.pay * (1 + perkSum(run, 'sponsor')));
        run.sponsors.push({ id: o.id, brand: o.brand, pay, left: o.seasons, clause: o.clause, active: true, since: run.turn });
        run.counters.sponsorsSigned++;
        res.bursts.push({ text: 'KA-CHING!', kind: 'money' });
        logIt(run, 'Signed with ' + o.brand + ' for $' + pay * 4 + 'k a year.', 'sponsor', 2);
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
      if (!run.seeds.some((s) => s.id === 'betrayed_sponsor')) run.seeds.push({ id: 'betrayed_sponsor', due: run.issue + rng.int(3, 6), ctx: { brand: sponsor.brand } });
    }
    if (fx.renew && sponsor) {
      sponsor.left += 8;
      sponsor.pay = Math.round(sponsor.pay * 1.2);
    }
    // Civilian job
    if (fx.job) {
      const J = HC.world.JOBS.find((j) => j.id === run.job.id);
      if (fx.job === 'promote' && run.job.level < 3) {
        run.job.level++;
        res.bursts.push({ text: 'PROMOTED!', kind: 'good' });
        logIt(run, 'Promoted to ' + (J.ranks ? J.ranks[run.job.level] : 'a better job') + '.', 'job', 2);
      }
      if (fx.job === 'fired' || fx.job === 'quit') {
        run.job.status = fx.job;
        logIt(run, (fx.job === 'fired' ? 'Fired from ' : 'Quit ') + 'the ' + (J ? J.label.toLowerCase() : 'day') + ' job.', 'job', 2);
        if (fx.job === 'fired') res.bursts.push({ text: 'FIRED!', kind: 'bad' });
      }
      if (typeof fx.job === 'object' && fx.job.id) {
        run.job = { id: fx.job.id, level: 0, status: 'ok' };
        logIt(run, 'Took a new job.', 'job', 1);
      }
    }
    if (fx.hq) for (const [k, v] of Object.entries(fx.hq)) run.hq[k] = clamp((run.hq[k] || 0) + v, 0, 2);
    if (fx.perk && !run.perks.includes(fx.perk)) {
      run.perks.push(fx.perk);
      const p = perkDef(fx.perk);
      res.bursts.push({ text: p.name.toUpperCase() + '!', kind: 'good' });
      logIt(run, 'Gained ' + p.name + '.', 'perk', 3);
    }
    // Flags, chains and callbacks
    if (fx.flag) [].concat(fx.flag).forEach((f) => (run.flags[f] = true));
    if (fx.unflag) [].concat(fx.unflag).forEach((f) => delete run.flags[f]);
    if (fx.flagAdd) for (const [k, v] of Object.entries(fx.flagAdd)) run.flags[k] = (run.flags[k] || 0) + v;
    if (fx.queue) run.queue.push({ id: fx.queue, ctx: fx.queueCtx ? { ...fx.queueCtx } : { ...ctx }, noTime: !!fx.noTime });
    // The emergency you didn't answer plays out without you.
    if (fx.alarmSkip) {
      const sk = fx.alarmSkip;
      const t = sk.tags || [];
      const lost = t.includes('disaster') ? rng.int(12, 40) : t.includes('fire') || t.includes('rescue') ? rng.int(3, 12) : t.includes('fight') ? rng.int(1, 4) : 0;
      const dfx = { city: -5, casualties: lost };
      if (t.includes('crowd')) dfx.gov = -4;
      if (t.includes('fight')) dfx.media = -3;
      applyFx(run, rng, dfx, { district: sk.district }, res);
      if (sk.district != null && run.districts) run.districts[sk.district].safety = clamp(run.districts[sk.district].safety - 8, 0, 100);
      const r = sk.rival && run.rivals.find((x) => x.id === sk.rival);
      if (r) r.grudge = clamp(r.grudge + 8, 0, 100);
      res.notes.push('Meanwhile at ' + sk.place + ': ' + sk.title + (lost ? ' — ' + lost + ' dead, and nobody came.' : ' went badly without you.'));
      logIt(run, 'Chose one emergency over another. At ' + sk.place + ', ' + (lost ? lost + ' died.' : 'nobody came.'), 'alarm', 3);
      cooldownSkip(run, sk.id);
    }
    if (fx.contract && ctx.contract) {
      const def = HC.world.CONTRACTS.find((x) => x.id === ctx.contract);
      if (def) run.contract = { id: def.id, base: ctx.contractBase, due: run.issue + 1 + def.by };
    }
    if (fx.gear && addGear(run, fx.gear)) {
      res.bursts.push({ text: 'NEW GEAR!', kind: 'good' });
      res.notes.push('New gear: ' + gearDef(fx.gear).name + '.');
      logIt(run, 'Picked up a ' + gearDef(fx.gear).name.toLowerCase() + '.', 'gear', 1);
    }
    if (fx.gearUse) {
      const g = run.gear.find((x) => x.id === fx.gearUse.id);
      run.counters.gearUses = (run.counters.gearUses || 0) + 1;
      if (g && !fx.gearUse.ok && rng.chance(0.35)) {
        g.broken = true;
        res.notes.push('Your ' + gearDef(g.id).name.toLowerCase() + ' broke. You can repair it at HQ.');
      }
    }
    if (fx.local) {
      for (const [id, v] of Object.entries(fx.local)) {
        const l = localOf(run, id);
        if (l) l.mood = clamp(l.mood + v, 0, 100);
      }
    }
    if (fx.kidGrow) kidGrows(run, rng, res, ctx);
    // Where it happened gets safer or worse.
    if (ctx.district != null && run.districts && run.districts[ctx.district] && !fx.alarmSkip) {
      let d = 0;
      if (fx.saves > 0) d += Math.min(10, 3 + Math.log10(fx.saves) * 2.5);
      if (fx.win) d += 5;
      if (fx.rival === 'jailed') d += 5;
      if (fx.casualties > 0) d -= Math.min(10, 2 + fx.casualties / 4);
      if (fx.loss) d -= 4;
      if (fx.districtSafety) d += fx.districtSafety;
      d = Math.round(d);
      if (d) {
        const D = run.districts[ctx.district];
        const before = districtWord(D.safety);
        D.safety = clamp(D.safety + d, 0, 100);
        res.districtShift = { id: ctx.district, d, word: districtWord(D.safety), changed: before !== districtWord(D.safety) };
      }
    }
    if (fx.seed) {
      for (const s of [].concat(fx.seed)) {
        const spec = typeof s === 'string' ? { id: s } : s;
        if (!run.seeds.some((x) => x.id === spec.id) && !run.flags['seeded_' + spec.id]) {
          run.seeds.push({ id: spec.id, due: run.issue + rng.int(spec.min || 3, spec.max || 6), ctx: { ...ctx } });
          run.flags['seeded_' + spec.id] = true;
        }
      }
    }
    if (fx.press) run.pendingPress = { topic: fx.press === true ? 'general' : fx.press, ctx: { ...ctx } };
    if (fx.cover) markIssue(run, fill(run, fx.cover, ctx));
    if (fx.arcEnd) {
      run.arc.ending = fill(run, fx.arcEnd, ctx);
      run.arc.done = true;
      logIt(run, run.arc.ending.charAt(0).toUpperCase() + run.arc.ending.slice(1) + '.', 'origin', 6);
    }
    shiftTraits(run, fx, explicitTrait, res);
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
    if (fx.end) endRun(run, fx.end.fate, fill(run, fx.end.cause, ctx));
    if (fx.die) die(run, fill(run, fx.die, ctx));
    // Body at zero: a coin flip with the reaper that gets worse every time.
    if (!run.over && run.body <= 0) {
      let pDeath = clamp(0.4 + (run.age - 30) * 0.01 + run.counters.nearDeaths * 0.15 - run.hq.med * 0.1, 0.2, 0.9);
      if (hasPerk(run, 'second_wind') && !run.flags.secondWindUsed) {
        pDeath = 0;
        run.flags.secondWindUsed = true;
      }
      if (hasPerk(run, 'undying') && !run.flags.undyingUsed) {
        pDeath = 0;
        run.flags.undyingUsed = true;
        res.notes.push('Your heart stops. Then, impossibly, it starts again.');
      }
      const savior = run.rels.find((r) => r.status === 'ok' && (r.role === 'sidekick' || r.role === 'ally') && r.bond >= 55) || (mates(run).length ? { team: true } : null);
      if (savior && pDeath > 0) pDeath *= 0.7;
      if (rng.chance(pDeath)) {
        const who = rival ? ' fighting ' + rivalFull(rival) : '';
        die(run, fill(run, fx.deathCause || 'died of injuries sustained' + who + ' at {place}', ctx));
        if (rival) rival.grudge = 100;
      } else {
        run.counters.nearDeaths++;
        run.body = 12;
        const worst = run.injuries[run.injuries.length - 1];
        if (worst) worst.chronic = true;
        res.bursts.push({ text: 'FLATLINE… BEEP!', kind: 'bad' });
        res.notes.push(savior && savior.team ? 'You died for ninety seconds. ' + cap(run.team.name) + ' got you to the med bay in time.' : savior ? 'You died for ninety seconds. ' + relLabel(savior) + ' did CPR until the paramedics came.' : 'You died for ninety seconds. The paramedics brought you back.');
        if (savior && !savior.team) savior.bond = clamp(savior.bond + 10, 0, 100);
        logIt(run, 'Clinically dead for ninety seconds at ' + (res.where || 'the scene') + '. Revived.', 'injury', 7);
        markIssue(run, 'NEAR DEATH!');
      }
    }
  }

  // ---------- the passage of time ----------
  function endSeason(run, rng, res, quiet) {
    const era = eraFor(run);
    const P = powerOf(run);
    // Injuries heal; bad ones may never fully heal.
    for (const inj of run.injuries.slice()) {
      if (inj.chronic) continue;
      inj.left--;
      if (inj.left <= 0) {
        let chronicP = inj.sev === 3 ? 0.55 : inj.sev === 2 ? 0.25 : 0;
        chronicP *= 1 - run.hq.med * 0.3 - perkSum(run, 'chronic');
        if (rng.chance(chronicP)) {
          inj.chronic = true;
          if (!quiet) res.notes.push('Your ' + inj.part + ' never healed right.');
          logIt(run, 'The ' + inj.part + ' injury became permanent.', 'injury', 3);
        } else run.injuries.splice(run.injuries.indexOf(inj), 1);
      }
    }
    const mb = maxBody(run);
    run.body = Math.min(mb, run.body + 12 + run.hq.med * 4 + perkSum(run, 'heal'));
    // Burnout: hero work grinds, people you love grind it back down.
    const bonds = alive(run).filter((r) => r.status === 'ok').reduce((s, r) => s + r.bond, 0);
    const passive = P.passive || {};
    run.burnout = clamp(run.burnout - 1.2 - Math.min(3, bonds / 60) - perkSum(run, 'calm') + (run.cash < 0 ? 1.5 : 0) + (passive.burnout || 0), 0, 100);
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
    // Each issue spans about six seasons, so these are small per-season amounts.
    const J = HC.world.JOBS.find((j) => j.id === run.job.id);
    if (J && run.job.status === 'ok') income += J.pay * 0.5 + run.job.level * 0.5;
    if (run.flags.team) income += 1;
    if (run.flags.govSalary) income += 1.5;
    if (run.flags.dayJob) income += 1;
    income += perkSum(run, 'income') * 0.5;
    const upkeep =
      0.8 + chronicCount(run) * 0.4 + (run.flags.married ? 0.4 : 0) + (relOf(run, 'child') ? 0.8 : 0) +
      (passive.cash ? -passive.cash * 0.5 : 0) + (run.flags.gambling ? 0.6 : 0);
    // Keep the fractions so small amounts add up instead of rounding away.
    run.cashAcc = (run.cashAcc || 0) + income - upkeep;
    const whole = run.cashAcc > 0 ? Math.floor(run.cashAcc) : Math.ceil(run.cashAcc);
    run.cash += whole;
    run.cashAcc -= whole;
    run.counters.earned += income;
    // Neighborhoods slide back without you, and the city notices how safe it feels.
    if (run.districts) {
      for (const D of run.districts) D.safety = clamp(D.safety + (45 - D.safety) * 0.012, 0, 100);
      const avg = run.districts.reduce((a, D) => a + D.safety, 0) / run.districts.length;
      run.appr.city = clamp(run.appr.city + (avg - 50) * 0.02, 0, 100);
    }
    // Approval drifts toward what the era thinks of heroes.
    for (const k of APPR) run.appr[k] = Math.round(run.appr[k] + (era.drift[k] - run.appr[k]) * 0.06);
    run.counters.peakAppr = Math.max(run.counters.peakAppr, apprAvg(run));
    if (!run.flags.unmasked) run.exposure = clamp(run.exposure - 1 - run.hq.vault + (passive.exposure || 0), 0, 100);
    // Relationships need tending.
    for (const r of run.rels) {
      if (r.status !== 'ok') continue;
      // Each issue spans five to eight seasons, so neglect is slow but steady.
      r.bond = clamp(r.bond - 0.3, 0, 100);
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
    if (run.team && run.team.active) {
      run.team.morale = clamp(run.team.morale + (50 - run.team.morale) * 0.03, 0, 100);
      if (!mates(run).length) {
        run.team.active = false;
        delete run.flags.team;
        logIt(run, cap(run.team.name) + ' disbanded. There was no one left.', 'cast', 3);
      }
    }
    for (const r of run.rels) if (r.status === 'ok' && r.role === 'sidekick' && run.turn % 3 === 0) r.xp = (r.xp || 0) + 1;
    // Rivals age, scheme and escape.
    for (const v of run.rivals) {
      if (run.season === 0) v.age++;
      if (v.status === 'active') v.grudge = clamp(v.grudge + 1, 0, 100);
      if (v.status === 'jailed' && rng.chance((era.id === 'grim' ? 0.07 : 0.045) * (v.id === run.nemesis ? 2.2 : 1))) {
        v.status = 'active';
        v.grudge = clamp(v.grudge + 15, 0, 100);
        if (!quiet) res.notes.push(rivalFull(v) + ' has escaped from prison!');
        logIt(run, rivalFull(v) + ' escaped from prison.', 'rival', 2);
      }
      if (v.status === 'active' && v.age > 62 && rng.chance(0.05)) {
        v.status = 'retired';
        if (!quiet) res.notes.push(rivalFull(v) + ' has retired to Florida.');
        logIt(run, rivalFull(v) + ' retired from villainy.', 'rival', 2);
      }
    }
    // Aging.
    if (run.age >= 38 && !hasPerk(run, 'ageless') && rng.chance(0.35)) run.stats.power = clamp(run.stats.power - 1, 5, 100);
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
      const newEra = eraFor(run);
      const oldEra = eraFor(run, prevYear);
      if (newEra.id !== oldEra.id) {
        logIt(run, 'The ' + newEra.label + ' began.', 'era', 3);
        res.bursts.push({ text: newEra.label.toUpperCase() + '!', kind: 'era' });
        res.eraChange = newEra.id;
      }
    }
    // Natural death.
    if (run.age > 62) {
      const p = Math.pow((run.age - 62) / 40, 3) + chronicCount(run) * 0.002 + (run.flags.illness || 0) * 0.004;
      if (rng.chance(p)) die(run, 'collapsed of heart failure on patrol');
    }
  }

  // ---------- endings ----------
  const FATES = ['died', 'retired', 'villain', 'prison', 'vanished', 'mayor', 'depowered'];
  function endRun(run, fate, cause) {
    if (run.over) return;
    if (!FATES.includes(fate)) fate = 'retired';
    run.over = { fate, cause, year: run.year, age: run.age, turn: run.turn, issue: run.issue };
    const lines = {
      died: cap(cause) + '.',
      retired: 'Hung up the cape at ' + run.age + '.',
      villain: 'Crossed the line and became a villain.',
      prison: 'Went to prison.',
      vanished: cap(cause) + '.',
      mayor: 'Was elected mayor of ' + run.cityName + '.',
      depowered: 'Lost their powers for good.',
    };
    logIt(run, lines[fate], fate === 'died' ? 'death' : 'retire', fate === 'died' ? 10 : 8);
    markIssue(run, 'FINAL ISSUE');
    run.current = null;
  }
  const die = (run, cause) => endRun(run, 'died', cause);
  const retire = (run, how) => endRun(run, 'retired', how || 'retired');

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

  // ---------- wildcard issues (written by Claude when a key is set) ----------
  function wildcardDue(run) {
    return !run.over && !run.flags.wildcardDone && run.issue >= run.wildcardAt && !run.queue.length && !run.current;
  }
  const WILD_KEYS = { city: 15, media: 15, gov: 15, body: 20, burnout: 15, cash: 25, exposure: 20, power: 4, wits: 4, charm: 4, saves: 500 };
  function cleanFx(raw) {
    const fx = {};
    for (const [k, lim] of Object.entries(WILD_KEYS)) {
      const v = Math.round(Number(raw && raw[k]) || 0);
      if (v) fx[k] = clamp(v, k === 'saves' ? 0 : -lim, lim);
    }
    return fx;
  }
  function addWildcard(run, data) {
    run.flags.wildcardDone = true;
    if (!data || !Array.isArray(data.choices) || !data.choices.length) return false;
    const str = (s, n) => String(s || '').replace(/[{}<>]/g, '').slice(0, n);
    const id = 'wild_' + run.issue;
    const scenes = ['red', 'cyan', 'yellow', 'purple', 'night', 'magenta', 'green', 'paper'];
    run.custom[id] = {
      id, custom: true, title: str(data.title, 40) || 'Wildcard', text: str(data.text, 420), say: data.say ? str(data.say, 120) : null,
      sfx: str(data.sfx, 14), scene: scenes.includes(data.scene) ? data.scene : 'purple', art: 'hero', cover: 'WILDCARD!',
      choices: data.choices.slice(0, 3).map((c) => {
        const out = { label: str(c.label, 90), fx: Object.assign(cleanFx(c.effects), { log: str(c.log || '', 90) || undefined }), text: str(c.result, 260) };
        if (!out.fx.log) delete out.fx.log;
        if (c.risky && ['power', 'wits', 'charm'].includes(c.stat)) {
          out.check = { stat: c.stat, diff: 55 };
          out.fail = { fx: cleanFx(c.failEffects), text: str(c.failResult, 260) || 'It goes wrong.' };
        }
        return out;
      }),
    };
    run.queue.unshift({ id });
    return true;
  }

  // ---------- scoring ----------
  function scoreRun(run) {
    const c = run.counters;
    const years = Math.floor(run.turn / 4);
    const avg = apprAvg(run);
    const bonds = run.rels.filter((r) => r.status === 'ok' && r.role !== 'mentor').reduce((s, r) => s + r.bond, 0);
    let score =
      Math.sqrt(Math.min(c.saves, 20000)) * 2.2 + Math.log10(1 + Math.max(0, c.saves - 20000)) * 15 + years * 9 + avg * 2 + c.peakAppr * 1.5 + c.rivalsJailed * 25 +
      c.rivalsReformed * 55 + bonds * 0.6 - c.scandals * 30 - c.casualties * 0.5 - c.rivalsKilled * 20 - c.sponsorsBroken * 10 +
      (run.arc.done ? 60 : run.arc.step * 10) + c.crossovers * 25 + (c.sagas || 0) * 12 + (c.teamups || 0) * 3;
    const amb = ambitionOf(run);
    if (amb && run.over && amb.test(run)) score += 150;
    score += (run.contractsDone || 0) * 20;
    const nem = nemesisOf(run);
    if (nem) score += { jailed: 40, reformed: 90, dead: 20, retired: 10 }[nem.status] || 0;
    const fate = run.over && run.over.fate;
    score += { retired: 40, mayor: 140, vanished: 20, depowered: 20, villain: -220, prison: -160 }[fate] || 0;
    score *= 1 + 0.2 * (run.mods || []).length;
    score = Math.max(0, Math.round(score));
    const grade = score >= 1100 ? 'S' : score >= 900 ? 'A' : score >= 700 ? 'B' : score >= 500 ? 'C' : score >= 320 ? 'D' : 'F';
    return { score, grade };
  }

  function retconsEarned(grade) {
    return { S: 3, A: 2, B: 1, C: 1 }[grade] || 0;
  }

  // What the years have done to the hero, for the portrait.
  function wearOf(run, atIssue) {
    const rookie = atIssue === 0;
    const eraIdx = ERAS.indexOf(eraFor(run)) - ERAS.indexOf(eraFor(run, run.startYear));
    return rookie
      ? { age: run.startAge }
      : {
          age: run.age,
          scars: Math.min(3, (run.flags.faceScars || 0) + (run.counters.nearDeaths ? 1 : 0)),
          crack: run.counters.nearDeaths > 0,
          redesign: Math.max(0, eraIdx),
          tired: run.burnout >= 70,
        };
  }

  HC.engine = {
    ERAS, eraOf, eraFor, SEASONS, JUMPS, HQ, SPECIES, TRAITS, PERK_ISSUES, FATES, rollSetup, createRun, startTurn, choose, next,
    retire, endRun, canRetcon, retcon, scoreRun, retconsEarned, maxBody, chronicCount, apprAvg, activeRivals,
    relOf, relLabel, fill, makeVillain, addRel, helpers, logIt, markIssue, rollCostume, pickPerk, buyHq, perkDef,
    careerYears, careerSpan, secretFor,
    traitLabels, wildcardDue, addWildcard, wearOf, rivalFull, evById, isGeneral, nemesisOf, mates, teamOn, makeTeam, upgrade,
    assistCandidates, gearDef, hasGear, addGear, armoryStock, buyGear, repairGear, districtWord, ambitionOf, contractLabel, localOf,
    _applyFx: applyFx,
  };
  HC.eraOf = eraOf;
})((globalThis.HC = globalThis.HC || {}));
