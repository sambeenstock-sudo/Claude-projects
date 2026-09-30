// Simulation tests: run many full careers with random choices and check that
// nothing crashes, every run ends, text has no unfilled tokens, and a seed
// replays identically.
const test = require('node:test');
const assert = require('node:assert');
const path = require('node:path');

for (const f of ['rng', 'names', 'world', 'engine', 'events', 'powers', 'origins', 'stories', 'worldevents', 'sagas', 'sagas2', 'cast', 'city', 'genres', 'lives', 'games', 'press', 'obituary', 'meta']) {
  require(path.join(__dirname, '..', 'js', f + '.js'));
}
const HC = globalThis.HC;
const ALL_UNLOCKS = { origins: ['time', 'reformed'], powers: ['necro', 'size'] };

// Plays a mini-game spec with made-up moves.
function randomMoves(spec, rng) {
  if (spec.kind === 'fight') return spec.rounds.map(() => rng.pick(['strike', 'block', 'dodge', 'sig', 'team', 'smoke']));
  if (spec.kind === 'triage') return rng.shuffle(spec.people.map((_, i) => i)).slice(0, spec.picks);
  if (spec.kind === 'clues') return rng.shuffle([0, 1, 2, 3, 4]).slice(0, spec.picks).concat(['accuse:' + rng.int(0, 2)]);
  return spec.steps.map(() => rng.int(-1, 1));
}

function playCareer(seed, policy, opts) {
  opts = opts || {};
  const setup = HC.engine.rollSetup(seed, ALL_UNLOCKS);
  const meta = opts.meta || HC.meta.freshMeta();
  const world = opts.world || HC.meta.worldFor(meta, setup);
  const pick = Object.assign({ originId: setup.origins[0].id, powerId: setup.powers[0].id, jobId: setup.jobs[0].id, ambitionId: setup.ambitions[0] }, opts.pick || {});
  const moveRng = HC.rngFromString('moves:' + seed);
  let run = HC.engine.createRun(setup, pick, world);
  const texts = [];
  let guard = 0;
  while (!run.over && guard++ < 200) {
    const cur = HC.engine.startTurn(run);
    texts.push(cur.title, cur.caption, cur.text, cur.say || '', ...cur.choices.map((c) => c.label));
    const pick = policy(run, cur);
    const chosen = cur.choices.find((c) => c.i === pick);
    const res = opts.play && chosen && chosen.game ? HC.engine.choose(run, pick, randomMoves(chosen.game, moveRng)) : HC.engine.choose(run, pick);
    texts.push(res.text, ...res.notes, res.echo || '', res.omen || '', res.teaser || '', res.headline ? res.headline.text + ' ' + res.headline.sub : '');
    if (chosen && chosen.game) texts.push(...JSON.stringify(chosen.game).match(/"(text|tell|label)":"[^"]*"/g) || []);
    if (run.pendingPress) {
      const qs = HC.press.generate(run, run.pendingPress.topic);
      qs.forEach((q) => texts.push(q.q, ...q.answers.map((a) => a.text)));
      HC.press.resolve(run, qs.map((q, i) => (i === 1 ? null : q.answers[0])));
      run.pendingPress = null;
    }
    if (run.pendingPerk) HC.engine.pickPerk(run, run.pendingPerk.options[0]);
    // Round-trip through JSON like the save file does.
    run = JSON.parse(JSON.stringify(run));
    HC.engine.next(run);
  }
  return { run, texts, guard };
}

const randomPolicy = (run, cur) => {
  const rng = HC.makeRng(run, 'policyRng');
  if (run.policyRng == null) run.policyRng = 7;
  return rng.pick(cur.choices).i;
};

test('many random careers finish cleanly', () => {
  const grades = {};
  const fates = {};
  let turns = 0;
  for (let i = 0; i < 300; i++) {
    const { run, texts, guard } = playCareer('T' + i, randomPolicy, { play: i % 2 === 0 });
    assert.ok(run.over, 'run ' + i + ' did not end (turns ' + guard + ')');
    for (const t of texts) {
      assert.ok(!/\{\w+\}/.test(t), 'unfilled token in run ' + i + ': ' + t);
      assert.ok(!/undefined|NaN|\[object/.test(t), 'bad text in run ' + i + ': ' + t);
    }
    const doc = HC.obituary.generate(run);
    const all = [doc.headline, doc.subhead, ...doc.paragraphs, doc.quote.text, doc.quote.by].join(' ');
    assert.ok(!/undefined|NaN|\{\w+\}|\[object/.test(all), 'bad obituary: ' + all);
    grades[doc.grade] = (grades[doc.grade] || 0) + 1;
    fates[run.over.fate] = (fates[run.over.fate] || 0) + 1;
    turns += run.issue;
  }
  console.log('grades', grades, 'fates', fates, 'avg issues', Math.round(turns / 300));
});

// Careful play: skip long shots and career-ending choices until the hero is old.
const careful = (run, cur) => {
  const ok = cur.choices.filter((c) => !c.tags.some((t) => t.text === 'ENDS CAREER') || run.age >= 60);
  const pool = ok.length ? ok : cur.choices;
  const safe = pool.filter((c) => !c.tags.some((t) => ['LONG SHOT', 'RISKY', 'HURT'].includes(t.text)));
  return (safe[0] || pool[0]).i;
};

test('a full career takes about 30 to 40 choices', () => {
  const counts = [];
  for (let i = 0; i < 60; i++) counts.push(playCareer('P' + i, careful).run.issue);
  counts.sort((a, b) => a - b);
  const median = counts[counts.length >> 1];
  console.log('issues per careful career', counts[0], median, counts[counts.length - 1]);
  assert.ok(median >= 24 && median <= 46, 'median issues ' + median);
});

test('same seed and same choices replay identically', () => {
  const first = (run, cur) => cur.choices[0].i;
  const a = playCareer('REPLAY', first).run;
  const b = playCareer('REPLAY', first).run;
  assert.deepStrictEqual(a.log.map((e) => e.text), b.log.map((e) => e.text));
  assert.strictEqual(a.over.cause, b.over.cause);
});

test('retcon restores the state before the last choice', () => {
  const setup = HC.engine.rollSetup('RETCON');
  const run = HC.engine.createRun(setup, { originId: setup.origins[0].id, powerId: setup.powers[0].id }, {});
  HC.engine.startTurn(run);
  HC.engine.choose(run, run.current.choices[0].i);
  HC.engine.next(run);
  HC.engine.startTurn(run);
  const before = JSON.stringify({ appr: run.appr, turn: run.turn, rng: run.rng, current: run.current.id });
  HC.engine.choose(run, run.current.choices[0].i);
  assert.ok(HC.engine.canRetcon(run, { retcons: 1 }));
  const restored = HC.engine.retcon(run);
  assert.strictEqual(JSON.stringify({ appr: restored.appr, turn: restored.turn, rng: restored.rng, current: restored.current.id }), before);
  assert.ok(restored.retconUsed);
  assert.ok(!HC.engine.canRetcon(restored, { retcons: 1 }));
});

test('legacy carries into the next hero, and sidekicks can succeed', () => {
  const store = {};
  globalThis.localStorage = { getItem: (k) => store[k] || null, setItem: (k, v) => (store[k] = v), removeItem: (k) => delete store[k] };
  const meta = HC.meta.freshMeta();
  let successors = 0;
  for (let i = 0; i < 40; i++) {
    const { run } = playCareer('L' + i, randomPolicy, { meta });
    const doc = HC.obituary.generate(run);
    HC.meta.recordRun(meta, run, doc);
    const succ = HC.meta.successorWorld(meta, run);
    if (succ) {
      successors++;
      const setup = HC.engine.rollSetup('S' + i);
      const r2 = HC.engine.createRun(setup, succ.pick, succ.world);
      assert.strictEqual(r2.hero.heroName, succ.pick.heroName);
      assert.strictEqual(r2.startYear, run.over.year);
      const cur = HC.engine.startTurn(r2);
      assert.strictEqual(cur.id, 'successor_origin');
      assert.ok(!/\{\w+\}/.test(cur.text), cur.text);
    }
  }
  assert.ok(meta.worldYear > 1958);
  const legacy = HC.meta.buildLegacy(meta, meta.worldYear + 1);
  assert.ok(legacy.statue || legacy.mentor || legacy.fallen || legacy.returning.length, 'no legacy after 40 heroes');
  console.log('successors available', successors, 'of 40; legacy', JSON.stringify({ s: !!legacy.statue, m: !!legacy.mentor, f: !!legacy.fallen, r: legacy.returning.length }));
});

test('two careers share few events', () => {
  const sets = [];
  for (let i = 0; i < 40; i++) {
    const { run } = playCareer('J' + i, careful, { pick: {} });
    sets.push(new Set(Object.keys(run.seen)));
  }
  let total = 0;
  let pairs = 0;
  for (let i = 0; i < sets.length; i++) {
    for (let j = i + 1; j < sets.length; j++) {
      let inter = 0;
      for (const x of sets[i]) if (sets[j].has(x)) inter++;
      total += inter / (sets[i].size + sets[j].size - inter);
      pairs++;
    }
  }
  const avg = total / pairs;
  console.log('average event overlap between careers', avg.toFixed(3));
  assert.ok(avg < 0.3, 'careers overlap too much: ' + avg);
});

test('every power and origin gets its own content', () => {
  for (const p of HC.data.POWERS) {
    assert.ok(HC.powers.byId[p.id], 'no power table for ' + p.id);
    assert.ok(HC.events.deck.some((e) => e.power === p.id), 'no events for power ' + p.id);
    for (const tag of ['fight', 'fire', 'rescue', 'disaster', 'crowd', 'mystery']) assert.ok(HC.powers.byId[p.id].moves[tag], p.id + ' has no ' + tag + ' move');
  }
  for (const o of HC.data.ORIGINS) {
    const steps = HC.events.deck.filter((e) => e.origin === o.id && e.step);
    assert.ok(steps.length >= 4, 'origin ' + o.id + ' has only ' + steps.length + ' chapters');
    assert.ok(steps.some((e) => e.final), 'origin ' + o.id + ' has no final chapter');
  }
  // Played careers actually reach their origin story and see signature moves.
  let chapters = 0;
  let moves = 0;
  const N = 60;
  for (let i = 0; i < N; i++) {
    const { run } = playCareer('O' + i, careful);
    chapters += run.arc.step;
    moves += run.counters.moves;
  }
  console.log('avg origin chapters reached', (chapters / N).toFixed(1), 'avg signature moves offered+used', (moves / N).toFixed(1));
  assert.ok(chapters / N >= 3, 'origin stories rarely progress');
});

test('every seed planted has a payoff event', () => {
  const src = require('node:fs').readdirSync(path.join(__dirname, '..', 'js')).map((f) => require('node:fs').readFileSync(path.join(__dirname, '..', 'js', f), 'utf8')).join('\n');
  const planted = new Set([...src.matchAll(/seed: '([a-z_]+)'/g)].map((m) => m[1]));
  planted.add('betrayed_sponsor');
  const payoffs = new Set(HC.events.deck.filter((e) => e.seed).map((e) => e.seed));
  for (const id of planted) assert.ok(payoffs.has(id), 'seed ' + id + ' has no payoff');
});

test('sagas are wired together and play back to back', () => {
  const deck = HC.events.deck;
  const byId = HC.events.byId;
  // Every queued follow-up exists, and saga follow-ups are chain events.
  const queued = (fx) => (fx && fx.queue ? [fx.queue] : []);
  for (const ev of deck) {
    for (const c of ev.choices) {
      for (const id of queued(c.fx).concat(queued(c.fail && c.fail.fx))) {
        assert.ok(byId[id], ev.id + ' queues missing event ' + id);
        if (ev.saga) assert.ok(byId[id].chain && byId[id].saga === ev.saga, ev.id + ' queues ' + id + ' outside its saga');
      }
    }
  }
  const sagas = new Set(deck.filter((e) => e.saga).map((e) => e.saga));
  assert.ok(sagas.size >= 38, 'only ' + sagas.size + ' sagas');
  for (const s of sagas) assert.ok(deck.some((e) => e.saga === s && e.beat === 1 && !e.chain), 'saga ' + s + ' has no opening');
  // In play, later saga parts never skip time, and careers see several sagas.
  let seen = 0;
  for (let i = 0; i < 40; i++) {
    const setup = HC.engine.rollSetup('SG' + i, ALL_UNLOCKS);
    let run = HC.engine.createRun(setup, { originId: setup.origins[0].id, powerId: setup.powers[0].id, jobId: setup.jobs[0].id }, {});
    for (let g = 0; g < 200 && !run.over; g++) {
      const age = run.turn;
      const cur = HC.engine.startTurn(run);
      if (cur.crossover && cur.crossover.saga) {
        if (cur.crossover.beat === 1) seen++;
        else assert.strictEqual(run.lastJump, 0, cur.id + ' skipped time');
      }
      HC.engine.choose(run, careful(run, cur));
      run.pendingPress = null;
      if (run.pendingPerk) HC.engine.pickPerk(run, run.pendingPerk.options[0]);
      HC.engine.next(run);
      assert.ok(run.turn >= age);
    }
  }
  console.log('sagas per career', (seen / 40).toFixed(1));
  assert.ok(seen / 40 >= 2, 'too few sagas');
});

test('the cast shows up: nemesis, allies and team-ups', () => {
  let nem = 0;
  let cast = 0;
  let offers = 0;
  for (let i = 0; i < 40; i++) {
    const setup = HC.engine.rollSetup('C' + i, ALL_UNLOCKS);
    let run = HC.engine.createRun(setup, { originId: setup.origins[0].id, powerId: setup.powers[0].id, jobId: setup.jobs[0].id }, {});
    for (let g = 0; g < 200 && !run.over; g++) {
      const cur = HC.engine.startTurn(run);
      if (cur.choices.some((c) => c.assist)) offers++;
      HC.engine.choose(run, careful(run, cur));
      run.pendingPress = null;
      if (run.pendingPerk) HC.engine.pickPerk(run, run.pendingPerk.options[0]);
      HC.engine.next(run);
    }
    if (run.nemesis) nem++;
    if (run.rels.some((r) => r.role !== 'family')) cast++;
  }
  console.log('nemesis', nem, 'cast', cast, 'team-up offers per career', (offers / 40).toFixed(1));
  assert.ok(nem >= 25, 'nemesis in only ' + nem + ' of 40');
  assert.ok(cast >= 36, 'cast in only ' + cast + ' of 40');
  assert.ok(offers / 40 >= 3, 'too few team-up offers');
});

test('press conferences do not repeat questions back to back', () => {
  const setup = HC.engine.rollSetup('PRESS', ALL_UNLOCKS);
  const run = HC.engine.createRun(setup, { originId: setup.origins[0].id, powerId: setup.powers[0].id }, {});
  const asked = [];
  for (let i = 0; i < 4; i++) asked.push(...HC.press.generate(run, 'general').map((q) => q.topic));
  assert.strictEqual(new Set(asked).size, asked.length, 'repeated: ' + asked.join(', '));
  assert.ok(HC.press.QUESTIONS.length >= 60);
});

test('portraits draw every species and face shape', () => {
  for (const f of ['art', 'portraits']) require(path.join(__dirname, '..', 'js', f + '.js'));
  for (const sp of HC.engine.SPECIES) {
    for (let face = 0; face < HC.art.FACES.length; face++) {
      const c = HC.engine.rollCostume(HC.rngFromString(sp + face), sp);
      c.face = face;
      for (const mask of [0, 1, 2, 3]) {
        const svg = HC.art.hero(Object.assign({}, c, { mask }), { wear: { age: 60, scars: 2, crack: true, redesign: 1 } });
        assert.ok(svg.startsWith('<svg') && !/NaN|undefined/.test(svg), sp + ' face ' + face + ' mask ' + mask);
      }
    }
  }
});

test('mini-games score perfect play as perfect and are playable end to end', () => {
  const setup = HC.engine.rollSetup('GAMES', ALL_UNLOCKS);
  const run = HC.engine.createRun(setup, { originId: setup.origins[0].id, powerId: setup.powers[0].id }, {});
  const rng = HC.rngFromString('g');
  const villain = HC.engine.makeVillain(run, rng, {});
  for (const kind of ['fight', 'triage', 'clues', 'chase']) {
    for (let k = 0; k < 20; k++) {
      const spec = HC.games.build(kind, run, rng, { tags: [kind === 'triage' ? 'fire' : 'fight'] }, { villain });
      let best;
      if (kind === 'fight') best = spec.rounds.map((r) => Object.keys(HC.games.COUNTER[r.actual]).find((m) => HC.games.COUNTER[r.actual][m] === 'great'));
      if (kind === 'triage') best = spec.people.map((p, i) => [p.urg, i]).sort((a, b) => b[0] - a[0]).slice(0, spec.picks).map((x) => x[1]);
      if (kind === 'clues') best = spec.clues.map((c, i) => (c.elim != null || c.point != null ? i : -1)).filter((i) => i >= 0).slice(0, spec.picks).concat(['accuse:' + spec.culprit]);
      if (kind === 'chase') best = spec.steps.map((st) => st.options.findIndex((o) => o.good));
      assert.ok(HC.games.score(spec, best) >= 0.99, kind + ' perfect play scored ' + HC.games.score(spec, best));
      assert.ok(HC.games.score(spec, randomMoves(spec, rng)) <= 1);
      assert.ok(HC.games.oddsFor(1, 0.3) > HC.games.oddsFor(0, 0.7), kind + ': skill should beat stats');
    }
  }
  // Careers where every offered game is played.
  let played = 0;
  for (let i = 0; i < 30; i++) {
    const { run: r } = playCareer('PLAY' + i, (run, cur) => (cur.choices.find((c) => c.game) || { i: careful(run, cur) }).i, { play: true });
    played += r.counters.games || 0;
    assert.ok(r.over);
  }
  console.log('games played per career', (played / 30).toFixed(1));
  assert.ok(played / 30 >= 2, 'too few playable issues');
});

test('two alarms, genres, challenges, gear and districts all show up', () => {
  const seen = { alarm: 0, genre: 0, contract: 0, gearOpt: 0, local: 0, headline: 0, echo: 0, shift: 0 };
  const genres = new Set();
  for (let i = 0; i < 40; i++) {
    const setup = HC.engine.rollSetup('W' + i, ALL_UNLOCKS);
    let run = HC.engine.createRun(setup, { originId: setup.origins[0].id, powerId: setup.powers[0].id, jobId: setup.jobs[0].id, ambitionId: setup.ambitions[0] }, {});
    for (let g = 0; g < 200 && !run.over; g++) {
      const cur = HC.engine.startTurn(run);
      if (cur.id.indexOf('alarm_') === 0) {
        seen.alarm++;
        assert.strictEqual(cur.choices.length, 2);
      }
      if (cur.genre) { seen.genre++; genres.add(cur.genre); }
      if (cur.id === 'contract_offer') seen.contract++;
      if (cur.choices.some((c) => c.gear)) seen.gearOpt++;
      if (cur.kindText === 'Your block') seen.local++;
      const alarm = cur.id.indexOf('alarm_') === 0;
      const res = HC.engine.choose(run, careful(run, cur));
      if (alarm) {
        assert.ok(res.notes.some((n) => n.indexOf('Meanwhile') === 0), 'skipped alarm has no consequence');
        assert.strictEqual(run.lastJump, 0, 'alarm follow-up skipped time');
      }
      if (res.headline) seen.headline++;
      if (res.echo) seen.echo++;
      if (res.districtShift) seen.shift++;
      run.pendingPress = null;
      if (run.pendingPerk) HC.engine.pickPerk(run, run.pendingPerk.options[0]);
      run = JSON.parse(JSON.stringify(run));
      HC.engine.next(run);
    }
    for (const a of HC.world.AMBITIONS) {
      assert.strictEqual(typeof a.test(run), 'boolean');
      assert.ok(typeof a.progress(run) === 'string' && !/undefined|NaN/.test(a.progress(run)), a.id);
    }
    const doc = HC.obituary.generate(run);
    assert.ok(!/undefined|NaN|\{\w+\}/.test(doc.paragraphs.join(' ')), doc.paragraphs.join(' '));
  }
  console.log('per 40 careers', JSON.stringify(seen), 'genres', [...genres].join(','));
  assert.ok(seen.alarm >= 15 && seen.genre >= 40 && seen.contract >= 60 && seen.gearOpt >= 30 && seen.local >= 20, JSON.stringify(seen));
  assert.ok(seen.headline >= 200 && seen.echo >= 300 && seen.shift >= 200, JSON.stringify(seen));
  assert.strictEqual(genres.size, 5);
});

test('gear can be bought, broken and repaired', () => {
  const setup = HC.engine.rollSetup('GEAR', ALL_UNLOCKS);
  const run = HC.engine.createRun(setup, { originId: setup.origins[0].id, powerId: setup.powers[0].id }, {});
  assert.strictEqual(run.gear.length, 1);
  run.cash = 100;
  const id = HC.engine.armoryStock(run)[0];
  assert.ok(HC.engine.buyGear(run, id));
  assert.ok(!HC.engine.buyGear(run, id), 'bought the same gear twice');
  run.gear[0].broken = true;
  assert.ok(!HC.engine.hasGear(run, run.gear[0].id));
  assert.ok(HC.engine.repairGear(run, run.gear[0].id));
  assert.ok(HC.engine.hasGear(run, run.gear[0].id));
});

test('origins stay consistent: secrets and family fit the origin', () => {
  for (let i = 0; i < 200; i++) {
    const setup = HC.engine.rollSetup('ORI' + i, ALL_UNLOCKS);
    for (const o of setup.origins) {
      const run = HC.engine.createRun(setup, { originId: o.id, powerId: setup.powers[0].id }, {});
      const sec = HC.world.SECRETS.find((x) => x.id === run.secret);
      assert.ok(!(sec.not || []).includes(o.id), o.id + ' got incompatible secret ' + sec.id);
      const fam = run.rels.find((r) => r.role === 'family');
      if (o.id === 'rich') assert.notStrictEqual(fam.kin, 'parent', 'grieving heir with a living parent');
      if (o.id === 'alien') assert.ok(/adoptive|foster/.test(fam.kin), 'alien with a birth family: ' + fam.kin);
    }
  }
});

test('careers last anywhere from about 20 to 50 years', () => {
  const years = [];
  for (let i = 0; i < 80; i++) years.push(Math.floor(playCareer('SPAN' + i, careful).run.turn / 4));
  years.sort((a, b) => a - b);
  const p = (q) => years[Math.floor(q * (years.length - 1))];
  console.log('career years (careful play): min', years[0], 'p10', p(0.1), 'median', p(0.5), 'p90', p(0.9), 'max', years[years.length - 1]);
  assert.ok(p(0.1) <= 28 && p(0.9) >= 38, 'career lengths are not varied enough');
  assert.ok(years[years.length - 1] <= 56, 'careers run too long');
});

test('twelve motives with payoffs, and plenty of day jobs with their own stories', () => {
  assert.strictEqual(HC.lives.MOTIVES.length, 12);
  for (const m of HC.lives.MOTIVES) assert.ok(HC.events.byId['motive_' + m.id], 'motive ' + m.id + ' has no payoff');
  for (let i = 0; i < 40; i++) {
    const setup = HC.engine.rollSetup('MOT' + i, ALL_UNLOCKS);
    const run = HC.engine.createRun(setup, { originId: setup.origins[i % 3].id, powerId: setup.powers[0].id }, {});
    const cur = HC.engine.startTurn(run);
    assert.strictEqual(cur.id, 'origin');
    assert.strictEqual(cur.choices.length, 4, 'first issue should offer four reasons');
  }
  const jobs = HC.world.JOBS.filter((j) => j.id !== 'none');
  assert.ok(jobs.length >= 12, 'only ' + jobs.length + ' jobs');
  for (const j of jobs) assert.ok(HC.events.deck.filter((e) => e.job === j.id).length >= 2, j.id + ' has too few events');
});

test('every villain type draws, and origin sagas cover every origin', () => {
  for (const f of ['art', 'portraits']) require(path.join(__dirname, '..', 'js', f + '.js'));
  assert.ok(HC.data.VILLAIN_STYLES.length >= 11);
  for (const st of HC.data.VILLAIN_STYLES) {
    for (let k = 0; k < 12; k++) {
      const svg = HC.art.villain({ id: st.id + k, name: 'X', style: st.id, rank: k % 3, scars: k % 4 });
      assert.ok(svg.startsWith('<svg') && !/NaN|undefined/.test(svg), st.id);
    }
  }
  for (const o of HC.data.ORIGINS) assert.ok(HC.events.deck.some((e) => e.originSaga === o.id && e.beat === 1), 'no saga for origin ' + o.id);
  // Extra options (signature, team-up, gear) never cut a saga short.
  let cut = 0;
  for (let i = 0; i < 40; i++) {
    const setup = HC.engine.rollSetup('CUT' + i, ALL_UNLOCKS);
    const run = HC.engine.createRun(setup, { originId: setup.origins[0].id, powerId: setup.powers[0].id }, {});
    let open = false;
    for (let g = 0; g < 250 && !run.over; g++) {
      const cur = HC.engine.startTurn(run);
      const sg = cur.crossover && cur.crossover.saga;
      if (open && !sg) cut++;
      open = !!sg && cur.crossover.beat < cur.crossover.of;
      const extra = cur.choices.find((c) => c.i >= 100);
      HC.engine.choose(run, (extra || cur.choices[0]).i);
      run.pendingPress = null;
      if (run.pendingPerk) HC.engine.pickPerk(run, run.pendingPerk.options[0]);
      HC.engine.next(run);
    }
  }
  assert.strictEqual(cut, 0, cut + ' sagas were cut short');
});
