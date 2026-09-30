// Playable issues. Some risky choices become a short mini-game instead of a
// blind dice roll: a three-round fight, a rescue where you pick who to save,
// an investigation, or a chase. The engine builds the game when the issue
// starts (so it replays exactly), the UI collects the player's moves, and
// score() turns them into a 0-1 performance that shifts the odds.
//
// Everything here is DOM-free and deterministic.
(function (HC) {
  'use strict';

  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const Q = { great: 1, ok: 0.5, bad: 0 };

  // ---------------------------------------------------------------- fight
  const TELLS = {
    haymaker: ['{foe} plants their feet and winds up a haymaker.', '{foe} roars and swings everything they have.', '{foe} rips a car door off its hinges and raises it overhead.', '{foe} rears back. You can see it coming a mile away.'],
    grapple: ['{foe} lunges low, arms wide, going for a grab.', '{foe} closes the distance, reaching for your throat.', '{foe} dives at your legs.', '{foe} circles in close, looking for a hold.'],
    blast: ['{foe} levels {gimmick} at your chest.', '{foe} backs off and starts charging something up.', '{foe} hurls something that glows.', '{foe} takes aim from across the rooftop.'],
  };
  const COUNTER = {
    haymaker: { dodge: 'great', block: 'ok', strike: 'bad' },
    grapple: { strike: 'great', dodge: 'ok', block: 'bad' },
    blast: { block: 'great', dodge: 'ok', strike: 'bad' },
  };
  const FIGHT_TEXT = {
    great: ['You read it perfectly and answer. WHAM!', 'Perfect timing. KRAK!', 'You slip it and counter. THWAK!', 'Exactly what you expected. POW!'],
    ok: ['You take some of it, but you hold. OOF.', 'Half a step late. It grazes you.', 'Not clean, but not bad.'],
    bad: ['Wrong read. It lands flush. KRUNCH!', 'They saw that coming. You hit the pavement.', 'That was the one thing you shouldn’t have done.'],
    lie: ['It was a fake. They were ready for that.'],
  };
  function fightSpec(run, rng, ctx) {
    const E = HC.engine;
    const foe = ctx.villain || (ctx.rival && run.rivals.find((r) => r.id === ctx.rival)) || null;
    const adapt = foe && foe.adapt ? (foe.adapt.power || 0) + (foe.adapt.wits || 0) : 0;
    const lieP = clamp(0.1 + adapt * 0.1 + (foe && foe.rank ? foe.rank * 0.07 : 0), 0.1, 0.45);
    const kinds = Object.keys(TELLS);
    const rounds = [];
    for (let i = 0; i < 3; i++) {
      const actual = rng.pick(kinds);
      const lie = rng.chance(lieP);
      const shown = lie ? rng.pick(kinds.filter((k) => k !== actual)) : actual;
      const foeName = foe ? HC.engine.rivalFull(foe) : 'The biggest one';
      const tell = rng.pick(TELLS[shown]).replace(/\{foe\}/g, foeName).replace(/\{gimmick\}/g, (foe && foe.gimmick) || 'a weapon');
      rounds.push({ actual, lie, tell: tell.charAt(0).toUpperCase() + tell.slice(1) });
    }
    const P = HC.powers.byId[run.hero.power] || {};
    const sig = P.moves && P.moves.fight ? E.fill(run, P.moves.fight.label, ctx) : null;
    const buddy = E.assistCandidates ? E.assistCandidates(run).filter((c) => !c.only || c.only.includes('fight')).sort((a, b) => b.bond - a.bond)[0] : null;
    const gear = (run.gear || []).some((g) => g.id === 'smoke' && !g.broken);
    return {
      kind: 'fight', foe: foe ? E.rivalFull(foe) : 'the biggest one', gimmick: (foe && foe.gimmick) || 'a weapon',
      rounds, sig, team: buddy ? buddy.label : null, smoke: gear,
    };
  }

  // ---------------------------------------------------------------- rescue triage
  const PEOPLE = {
    fire: [
      [3, 'A child’s voice from the fourth floor, getting quieter'], [3, 'A firefighter pinned under a beam, radio dead'], [3, 'An old man on oxygen, the tank hissing next to the flames'],
      [2, 'A parent pounding on a jammed door, kids behind them'], [2, 'Two teenagers on a ledge, arguing about jumping'], [2, 'Someone trapped in the stairwell, smoke pouring in'],
      [1, 'A man calmly filming from his balcony'], [1, 'A cat on the fire escape, very annoyed'], [1, 'A woman already climbing down the ladder on her own'],
    ],
    rescue: [
      [3, 'A bus hanging off the edge, front wheels in the air'], [3, 'A worker under the rubble, breathing in shallow gasps'], [3, 'A kid in the water, the current pulling them out'],
      [2, 'A family on a roof, water still rising'], [2, 'A driver trapped in a car that’s starting to smoke'], [2, 'A nurse wheeling patients out alone'],
      [1, 'A news crew that refuses to leave'], [1, 'A jogger with a sprained ankle, sitting safely on a bench'], [1, 'A man shouting for his dog, which is standing next to him'],
    ],
  };
  const TRIAGE_TEXT = { 3: 'Just in time. Another minute and they were gone.', 2: 'They’ll be all right, thanks to you.', 1: 'They were fine without you. Somewhere else, someone wasn’t.' };
  function triageSpec(run, rng, ev) {
    const pool = (ev.tags || []).includes('fire') ? PEOPLE.fire : PEOPLE.rescue;
    const people = [];
    for (const u of [3, 2, 1]) for (const p of rng.shuffle(pool.filter((x) => x[0] === u)).slice(0, 2)) people.push({ urg: p[0], text: p[1] });
    const fast = ['speed', 'wind', 'gravity'].includes(run.hero.power) || run.stats.power >= 72 || (run.gear || []).some((g) => g.id === 'grapple' && !g.broken);
    return { kind: 'triage', people: rng.shuffle(people), picks: fast ? 4 : 3 };
  }

  // ---------------------------------------------------------------- investigation
  const SUSPECT_ROLES = ['the night watchman', 'the business partner', 'the ex-con upstairs', 'the victim’s cousin', 'the delivery driver', 'the landlord', 'the rival chemist', 'the harbor pilot'];
  const CLUE_LABELS = ['Pull the security tapes', 'Cast the footprints', 'Check the torn glove', 'Examine the window', 'Ask about the dog', 'Test the ash in the tray', 'Read the victim’s diary', 'Trace the phone call'];
  const HERRINGS = ['The window was open, but the dust on the sill is undisturbed. Nobody came in that way.', 'The dog didn’t bark. Every suspect knew the dog.', 'A cigarette butt. Everyone in the building smokes.', 'The diary is mostly about the weather.'];
  // The people in your life, for a mystery that's personal.
  function castPool(run) {
    const out = [];
    for (const r of run.rels) if (r.status === 'ok') out.push({ name: r.alias ? r.alias + ' (' + r.name + ')' : r.name, role: 'your ' + (r.kin || { sidekick: 'student', ally: 'ally', contact: 'contact' }[r.role] || r.role) });
    if (run.team && run.team.active) for (const m of run.team.members) if (m.status === 'ok') out.push({ name: m.alias, role: 'your teammate' });
    for (const l of run.locals || []) if (!l.fate) out.push({ name: l.name, role: { bodega: 'from the bodega', cabbie: 'the cab driver', kid: 'the kid from your block' }[l.id] || 'a neighbor' });
    return out;
  }
  function cluesSpec(run, rng, choice) {
    const cast = choice && choice.castSuspects ? rng.shuffle(castPool(run)) : [];
    const roles = rng.shuffle(SUSPECT_ROLES).slice(0, 3);
    const suspects = roles.map((r, i) => cast[i] || { name: HC.names.person(rng), role: r });
    const culprit = rng.int(0, 2);
    const innocents = [0, 1, 2].filter((i) => i !== culprit);
    const labels = rng.shuffle(CLUE_LABELS).slice(0, 5);
    const n = (i) => suspects[i].name + ' (' + suspects[i].role + ')';
    const facts = rng.shuffle([
      { elim: innocents[0], text: n(innocents[0]) + ' was on camera across town all night. Not them.' },
      { elim: innocents[1], text: n(innocents[1]) + ' has an alibi that checks out. Not them.' },
      { point: culprit, text: 'It all leads back to ' + n(culprit) + '.' },
      { text: rng.pick(HERRINGS) },
      { text: rng.pick(HERRINGS.filter((h) => h !== HERRINGS[0])) },
    ]);
    const clues = labels.map((label, i) => Object.assign({ label }, facts[i]));
    const sharp = run.stats.wits >= 65 || (run.gear || []).some((g) => g.id === 'scanner' && !g.broken);
    return { kind: 'clues', suspects, clues, culprit, picks: sharp ? 3 : 2 };
  }

  // ---------------------------------------------------------------- chase
  const CHASE = [
    ['They cut into the crowded night market.', 'Over the awnings', 'Push through the crowd'],
    ['They jump onto a moving train.', 'Run along the roof of the cars', 'Wait for the next station'],
    ['They drive the wrong way down a one-way street.', 'Take the parallel alley', 'Follow them into traffic'],
    ['They duck into the subway.', 'Cut them off at the next platform', 'Chase them down the stairs'],
    ['They leap across a gap between rooftops.', 'Take the fire escape down and around', 'Jump after them without looking'],
    ['They throw a trash can into your path.', 'Vault it', 'Stop and move it'],
    ['They split up. Two figures, two directions.', 'Follow the one carrying the bag', 'Follow the one who looked back'],
    ['They grab a hostage at the corner.', 'Talk, and keep walking closer', 'Rush them'],
    ['They’re heading for the harbor, where a boat is waiting.', 'Beat them to the boat', 'Chase them on foot'],
    ['A dead end. Then they climb a drainpipe.', 'Go up the inside stairwell', 'Climb after them'],
  ];
  function chaseSpec(run, rng) {
    return {
      kind: 'chase',
      steps: rng.shuffle(CHASE).slice(0, 4).map(([text, good, bad]) => {
        const opts = [{ label: good, good: true }, { label: bad, good: false }];
        return { text, options: rng.chance(0.5) ? opts : opts.reverse() };
      }),
      boots: (run.gear || []).some((g) => g.id === 'boots' && !g.broken),
    };
  }

  // ---------------------------------------------------------------- which choice becomes which game
  function kindFor(run, ev, choice, ctx) {
    if (!choice || !choice.check || choice.move || choice.assist || choice.gear) return null;
    if (choice.game) return choice.game;
    const tags = ev.tags || [];
    const rivalish = choice.check.diff === 'rival' && (ctx.rival || ctx.villain);
    if (tags.includes('fight') && choice.check.stat === 'power' && (rivalish || choice.check.diff !== 'rival')) return 'fight';
    // Triage only where there's a crowd to save, not one patient.
    const crowd = choice.fx && choice.fx.saves >= 10 && !ev.power && !ev.step && !ev.saga && !ev.cast;
    if ((tags.includes('rescue') || tags.includes('fire')) && choice.check.diff !== 'rival' && crowd) return 'triage';
    if (tags.includes('mystery') && choice.check.stat === 'wits' && choice.check.diff !== 'rival') return 'clues';
    return null;
  }
  function build(kind, run, rng, ev, ctx, choice) {
    if (kind === 'fight') return fightSpec(run, rng, ctx);
    if (kind === 'triage') return triageSpec(run, rng, ev);
    if (kind === 'clues') return cluesSpec(run, rng, choice);
    if (kind === 'chase') return chaseSpec(run, rng);
    return null;
  }

  // One move's immediate result, for the UI to show as the game goes.
  // fight: move is 'strike' | 'block' | 'dodge' | 'sig' | 'team' | 'smoke'
  // triage: move is a person index; clues: a clue index, then 'accuse:<n>'
  // chase: an option index, or -1 for running out of time
  function step(spec, i, move, used) {
    if (spec.kind === 'fight') {
      const r = spec.rounds[i];
      let q;
      if (move === 'sig' && spec.sig && !(used || []).includes('sig')) q = 'great';
      else if (move === 'team' && spec.team && !(used || []).includes('team')) q = 'great';
      else if (move === 'smoke' && spec.smoke && !(used || []).includes('smoke')) q = 'ok';
      else q = (COUNTER[r.actual] || {})[move] || 'bad';
      const pick = (arr) => arr[(i * 7 + move.length) % arr.length];
      let text = pick(FIGHT_TEXT[q]);
      if (move === 'team') text = spec.team + ' hits them from the blind side. Perfect.';
      if (move === 'sig') text = 'Your signature move. They never stood a chance. ' + pick(FIGHT_TEXT.great).split('. ').pop();
      if (move === 'smoke') text = 'Smoke pellet. You reset, and they swing at nothing.';
      if (r.lie && q === 'bad') text = FIGHT_TEXT.lie[0] + ' ' + text;
      return { quality: q, text };
    }
    if (spec.kind === 'triage') {
      const p = spec.people[move];
      return p ? { quality: p.urg === 3 ? 'great' : p.urg === 2 ? 'ok' : 'bad', text: TRIAGE_TEXT[p.urg] } : { quality: 'bad', text: '' };
    }
    if (spec.kind === 'clues') {
      if (typeof move === 'string' && move.indexOf('accuse:') === 0) {
        const s = Number(move.slice(7));
        return s === spec.culprit ? { quality: 'great', text: 'The look on their face tells you everything. You were right.' } : { quality: 'bad', text: 'Wrong. The real culprit is already on a bus out of town.' };
      }
      const c = spec.clues[move];
      return c ? { quality: c.elim != null || c.point != null ? 'great' : 'bad', text: c.text } : { quality: 'bad', text: '' };
    }
    if (spec.kind === 'chase') {
      const s = spec.steps[i];
      const o = move >= 0 && s ? s.options[move] : null;
      if (!o) return { quality: 'bad', text: 'Too slow. They’re getting away.' };
      return o.good ? { quality: 'great', text: 'Good call. You’re gaining.' } : { quality: 'bad', text: 'Wrong way. You lose them for a second.' };
    }
    return { quality: 'bad', text: '' };
  }

  // Overall performance, 0 (hopeless) to 1 (perfect).
  function score(spec, moves) {
    if (!spec || !Array.isArray(moves)) return 0.5;
    if (spec.kind === 'fight') {
      const used = [];
      let s = 0;
      spec.rounds.forEach((r, i) => {
        const m = moves[i] || 'strike';
        s += Q[step(spec, i, m, used).quality];
        if (['sig', 'team', 'smoke'].includes(m)) used.push(m);
      });
      return s / spec.rounds.length;
    }
    if (spec.kind === 'triage') {
      const picked = [...new Set(moves.filter((m) => Number.isInteger(m) && spec.people[m]))].slice(0, spec.picks);
      const best = spec.people.map((p) => p.urg).sort((a, b) => b - a).slice(0, spec.picks).reduce((a, b) => a + b, 0);
      const got = picked.reduce((a, m) => a + spec.people[m].urg, 0);
      return best ? got / best : 0;
    }
    if (spec.kind === 'clues') {
      const acc = moves.find((m) => typeof m === 'string' && m.indexOf('accuse:') === 0);
      const useful = [...new Set(moves.filter((m) => Number.isInteger(m)))].slice(0, spec.picks).filter((m) => spec.clues[m] && (spec.clues[m].elim != null || spec.clues[m].point != null)).length;
      const right = acc && Number(acc.slice(7)) === spec.culprit;
      return right ? clamp(0.8 + useful * 0.1, 0, 1) : 0.15;
    }
    if (spec.kind === 'chase') {
      const good = spec.steps.filter((s, i) => moves[i] >= 0 && s.options[moves[i]] && s.options[moves[i]].good).length;
      return clamp(good / spec.steps.length + (spec.boots ? 0.15 : 0), 0, 1);
    }
    return 0.5;
  }

  // How the performance turns into odds: playing well matters more than
  // stats, but stats still count.
  const oddsFor = (perf, dice) => clamp(0.12 + perf * 0.78 + (dice - 0.5) * 0.35, 0.05, 0.97);

  // A one-line summary of how it went, for the result panel.
  function summary(spec, perf) {
    const grade = perf >= 0.85 ? 'flawless' : perf >= 0.6 ? 'strong' : perf >= 0.35 ? 'shaky' : 'rough';
    return { fight: { flawless: 'A flawless fight.', strong: 'You won most of the exchanges.', shaky: 'A messy, even fight.', rough: 'They had your number all night.' },
      triage: { flawless: 'You got to everyone who needed you.', strong: 'You made mostly the right calls.', shaky: 'Some of your calls were wrong.', rough: 'You went to the wrong people first.' },
      clues: { flawless: 'Airtight case.', strong: 'You cracked it.', shaky: 'A hunch, more than a case.', rough: 'You accused the wrong person.' },
      chase: { flawless: 'A textbook pursuit.', strong: 'You stayed on them.', shaky: 'You lost them twice.', rough: 'They ran rings around you.' } }[spec.kind][grade];
  }

  HC.games = { kindFor, build, step, score, oddsFor, summary, COUNTER };
})((globalThis.HC = globalThis.HC || {}));
