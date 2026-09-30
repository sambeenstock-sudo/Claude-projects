// Simulation tests: run many full careers with random choices and check that
// nothing crashes, every run ends, text has no unfilled tokens, and a seed
// replays identically.
const test = require('node:test');
const assert = require('node:assert');
const path = require('node:path');

for (const f of ['rng', 'names', 'world', 'engine', 'events', 'powers', 'origins', 'stories', 'worldevents', 'press', 'obituary', 'meta']) {
  require(path.join(__dirname, '..', 'js', f + '.js'));
}
const HC = globalThis.HC;
const ALL_UNLOCKS = { origins: ['time', 'reformed'], powers: ['necro', 'size'] };

function playCareer(seed, policy, opts) {
  opts = opts || {};
  const setup = HC.engine.rollSetup(seed, ALL_UNLOCKS);
  const meta = opts.meta || HC.meta.freshMeta();
  const world = opts.world || HC.meta.worldFor(meta, setup);
  const pick = Object.assign({ originId: setup.origins[0].id, powerId: setup.powers[0].id, jobId: setup.jobs[0].id }, opts.pick || {});
  let run = HC.engine.createRun(setup, pick, world);
  const texts = [];
  let guard = 0;
  while (!run.over && guard++ < 200) {
    const cur = HC.engine.startTurn(run);
    texts.push(cur.title, cur.caption, cur.text, cur.say || '', ...cur.choices.map((c) => c.label));
    const pick = policy(run, cur);
    const res = HC.engine.choose(run, pick);
    texts.push(res.text, ...res.notes);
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
    const { run, texts, guard } = playCareer('T' + i, randomPolicy);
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

test('a full career takes about 30 choices', () => {
  const counts = [];
  for (let i = 0; i < 60; i++) counts.push(playCareer('P' + i, careful).run.issue);
  counts.sort((a, b) => a - b);
  const median = counts[counts.length >> 1];
  console.log('issues per careful career', counts[0], median, counts[counts.length - 1]);
  assert.ok(median >= 20 && median <= 40, 'median issues ' + median);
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
