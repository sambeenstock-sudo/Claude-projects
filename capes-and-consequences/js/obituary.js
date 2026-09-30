// The Final Issue. Builds an obituary (died), a Hall of Fame plaque (retired
// well) or a tabloid "where are they now" (retired badly) from the life log.
// Works fully offline; ai.js can optionally rewrite it with Claude.
(function (HC) {
  'use strict';

  const GRADE_RANK = { S: 5, A: 4, B: 3, C: 2, D: 1, F: 0 };
  const fmt = (n) => Math.round(n).toLocaleString('en-US');
  const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
  const lc = (s) => s.charAt(0).toLowerCase() + s.slice(1);

  function epithet(run, rng) {
    const a = run.appr;
    const c = run.counters;
    if (c.scandals >= 3) return rng.pick(['a lightning rod for controversy', 'a hero the city never quite trusted']);
    if (c.rivalsReformed >= 2) return 'the hero who believed anyone could change';
    if (a.city >= 70 && a.city >= a.media) return rng.pick(['the people’s champion', 'the city’s guardian', 'a neighborhood hero who became a legend']);
    if (a.media >= 70) return rng.pick(['the most famous face in a mask', 'the hero who belonged to the cameras']);
    if (a.gov >= 70) return 'the government’s favorite hero';
    if (a.gov <= 25) return rng.pick(['an outlaw to some and a savior to others', 'the hero who answered to no one']);
    if (c.saves > 3000) return 'one of the great lifesavers of the age';
    return rng.pick(['a working hero', 'a hero of the streets', 'a quiet protector']);
  }

  function highlights(run) {
    const skip = ['death', 'retire', 'era'];
    const byKind = {};
    const entries = run.log
      .filter((e) => !skip.includes(e.kind))
      .slice()
      .sort((a, b) => b.w - a.w || a.t - b.t);
    const out = [];
    for (const e of entries) {
      if (out.length >= 4) break;
      if ((byKind[e.kind] || 0) >= 2) continue;
      byKind[e.kind] = (byKind[e.kind] || 0) + 1;
      out.push(e);
    }
    return out.sort((a, b) => a.t - b.t);
  }

  function mainRival(run) {
    const nem = run.nemesis && run.rivals.find((r) => r.id === run.nemesis);
    if (nem) return nem;
    return run.rivals.slice().sort((a, b) => b.encounters - a.encounters || b.grudge - a.grudge)[0] || null;
  }

  function rivalLine(run, r) {
    if (!r) return null;
    if (!r.encounters) return 'Their great unfinished rivalry was with ' + r.name + ', whom they never managed to face. ' + ({ jailed: r.name + ' is in prison.', reformed: r.name + ' later reformed.', dead: r.name + ' is dead.', retired: r.name + ' retired from villainy.', active: r.name + ' remains at large.' }[r.status] || '');
    const fights = r.encounters === 1 ? 'once' : r.encounters === 2 ? 'twice' : r.encounters + ' times';
    const ends = {
      jailed: r.name + ' remains behind bars.',
      reformed: r.name + ' later reformed and now runs a youth boxing program.',
      dead: r.name + ' died in their final confrontation.',
      retired: r.name + ' retired from villainy and reportedly sent flowers.',
      active: r.name + ' remains at large.',
    };
    return 'Their defining rivalry was with ' + r.name + ', whom they fought ' + fights + '. ' + (ends[r.status] || '');
  }

  function personalLine(run, died) {
    const bits = [];
    const partner = run.rels.find((r) => r.role === 'partner');
    const kids = run.rels.filter((r) => r.role === 'child');
    const sidekick = run.rels.find((r) => r.role === 'sidekick');
    const mentor = run.rels.find((r) => r.role === 'mentor');
    if (partner && partner.status === 'ok') bits.push((run.flags.married ? 'spouse ' : 'partner ') + partner.name);
    if (kids.length) bits.push(kids.length === 1 ? 'a child, ' + kids[0].name.split(' ')[0] : kids.length + ' children');
    const fam = run.rels.find((r) => r.role === 'family' && r.status === 'ok');
    if (fam) bits.push('their ' + (fam.kin || 'family') + ' ' + fam.name);
    let line = bits.length ? (died ? 'They are survived by ' : 'They leave behind ') + joinList(bits) + '.' : died ? 'They leave no immediate family.' : 'They have no immediate family.';
    if (partner && partner.status === 'left') line += ' A long relationship with ' + partner.name + ' ended when the mask came first.';
    const lost = run.rels.filter((r) => r.status === 'dead' && r.role !== 'mentor');
    if (lost.length) line += ' They never fully recovered from the loss of ' + lost.map((r) => r.name).join(' and ') + '.';
    if (sidekick) line += ' Former partner ' + (sidekick.alias || sidekick.name) + (sidekick.status === 'ok' ? ' was at their side to the end.' : ' went on to a career of their own.');
    if (mentor && mentor.alias) line += ' They trained under the legendary ' + mentor.alias + '.';
    const kid = (run.locals || []).find((l) => l.id === 'kid' && l.fate);
    if (kid) line += ' ' + kid.name + ', a kid from their block, ' + ({ hero: 'grew up to become a hero', cop: 'grew up to join the police', villain: 'grew up to become a villain' }[kid.fate]) + '.';
    const amb = run.ambition && HC.world.AMBITIONS.find((x) => x.id === run.ambition);
    if (amb) line += amb.test(run) ? ' They set out to ' + amb.obit + ', and they did.' : ' They set out to ' + amb.obit + ', and never quite got there.';
    const gear = (run.gear || []).filter((g) => !g.broken).map((g) => HC.world.GEAR.find((x) => x.id === g.id)).filter(Boolean);
    if (gear.length) line += ' They were buried with their ' + gear[0].name.toLowerCase() + '.';
    return line;
  }

  function moneyLine(run) {
    const c = run.counters;
    if (!c.sponsorsSigned && run.cash < 20) return 'They never took a sponsor’s dollar and died with little in the bank.';
    const bits = [];
    if (c.sponsorsSigned) bits.push('signed ' + c.sponsorsSigned + ' sponsorship deal' + (c.sponsorsSigned > 1 ? 's' : ''));
    if (c.sponsorsBroken) bits.push('walked away from ' + c.sponsorsBroken);
    let line = bits.length ? 'Over their career they ' + joinList(bits) + '.' : '';
    if (c.scandals) line += ' ' + (c.scandals === 1 ? 'One scandal' : c.scandals + ' scandals') + ' followed them, and the tabloids never let go.';
    return line.trim();
  }

  function joinList(xs) {
    if (xs.length <= 1) return xs.join('');
    return xs.slice(0, -1).join(', ') + ' and ' + xs[xs.length - 1];
  }

  function quote(run, rng) {
    const r = mainRival(run);
    const close = run.rels.filter((x) => x.status === 'ok' && x.role !== 'mentor').sort((a, b) => b.bond - a.bond)[0];
    const hero = run.hero.heroName;
    const pool = [];
    if (close && close.bond > 50) {
      pool.push({ by: close.name + ', ' + (close.role === 'family' ? close.kin || 'family' : close.role), text: rng.pick([
        'Everybody saw the cape. I saw the person who fell asleep at the kitchen table every morning at six.',
        'They always came home. Until they didn’t, I guess, but they always tried.',
        'People want to know what ' + hero + ' was like. Kind. Stubborn. Terrible at card games.',
      ]) });
    }
    if (r && r.status !== 'dead') {
      pool.push({ by: r.name, text: rng.pick([
        'I spent my whole life trying to beat ' + hero + '. I don’t know what I’ll do now.',
        'A worthy enemy. The only one.',
        'Tell them I said nothing. Actually, tell them I said thank you.',
      ]) });
    }
    pool.push({ by: 'a ' + run.cityName + ' cab driver', text: rng.pick([
      hero + ' pulled my kid out of the river in ’' + String(run.startYear + 3).slice(2) + '. I never got to say thanks.',
      'You felt safer knowing ' + hero + ' was up there somewhere.',
      'Some folks didn’t like ' + hero + '. Those folks never needed saving.',
    ]) });
    return rng.pick(pool);
  }

  function generate(run) {
    const rng = HC.rngFromString('obit:' + run.id);
    const { score, grade } = HC.engine.scoreRun(run);
    const over = run.over;
    const died = over.fate === 'died';
    const era = HC.engine.eraFor(run, over.year);
    const years = Math.max(1, Math.floor(over.turn / 4));
    const hero = run.hero.heroName;
    const HERO = hero.toUpperCase();
    const c = run.counters;
    const fate = over.fate;
    const format =
      fate === 'died' ? 'obit'
        : fate === 'villain' || fate === 'prison' ? 'wanted'
          : fate === 'mayor' ? 'campaign'
            : fate === 'vanished' ? 'mystery'
              : GRADE_RANK[grade] >= 3 ? 'plaque' : 'tabloid';
    const ep = epithet(run, rng);
    const r = mainRival(run);

    let headline;
    let subhead;
    let lede;
    if (format === 'obit') {
      const killedBy = run.rivals.find((x) => over.cause.includes(x.name));
      headline = killedBy
        ? rng.pick([HERO + ' FALLS IN BATTLE WITH ' + killedBy.name.toUpperCase(), killedBy.name.toUpperCase() + ' KILLS ' + HERO])
        : rng.pick([run.cityName.toUpperCase() + ' MOURNS “' + HERO + ',” ' + over.age, 'FAREWELL, ' + HERO, HERO + ' DEAD AT ' + over.age]);
      subhead = 'Masked defender of ' + run.cityName + ' for ' + years + ' year' + (years > 1 ? 's' : '') + '; credited with ' + fmt(c.saves) + ' lives saved';
      lede = run.hero.name + ', who as ' + hero + ' was ' + ep + ', ' + lc(over.cause) + ' in ' + over.year + '. ' + cap(pronounAge(over.age)) + '.';
    } else if (format === 'plaque') {
      headline = hero;
      subhead = 'Hall of Fame · Class of ' + over.year;
      lede = run.hero.name + ' served ' + run.cityName + ' for ' + years + ' years as ' + ep + ', saving ' + fmt(c.saves) + ' lives before retiring at ' + over.age + '.';
    } else if (format === 'wanted') {
      const prison = fate === 'prison';
      headline = prison ? rng.pick([HERO + ' SENTENCED', 'FALLEN HERO ' + HERO + ' BEHIND BARS']) : rng.pick(['WANTED: ' + HERO, HERO + ': FROM HERO TO VILLAIN', 'THE FALL OF ' + HERO]);
      subhead = prison ? 'The former defender of ' + run.cityName + ' begins a federal sentence' : 'Authorities warn the public: do not approach';
      lede = run.hero.name + ', once known as ' + ep + ', ' + lc(over.cause) + ' in ' + over.year + ', after ' + years + ' year' + (years > 1 ? 's' : '') + ' as ' + hero + '. ' + (prison ? 'They were ' + over.age + '.' : 'Every hero in the region has been told to consider them dangerous.');
    } else if (format === 'campaign') {
      headline = rng.pick([HERO + ' WINS IN LANDSLIDE', 'MAYOR ' + HERO + '!', 'FROM ROOFTOPS TO CITY HALL']);
      subhead = 'Masked hero trades cape for the mayor’s office after ' + years + ' years';
      lede = run.hero.name + ', who as ' + hero + ' was ' + ep + ', ' + lc(over.cause) + ' on Tuesday night by a margin nobody predicted. They are ' + over.age + '.';
    } else if (format === 'mystery') {
      headline = rng.pick(['WHERE IS ' + HERO + '?', HERO + ' VANISHES', 'THE MYSTERY OF ' + HERO]);
      subhead = 'No body. No note. No sign of the hero who protected ' + run.cityName + ' for ' + years + ' years';
      lede = run.hero.name + ', better known as ' + hero + ', ' + lc(over.cause) + ' in ' + over.year + '. They were ' + over.age + ', and ' + ep + '.';
    } else {
      headline = rng.pick(['WHATEVER HAPPENED TO ' + HERO + '?', 'WHERE ARE THEY NOW: ' + HERO, HERO + ' QUIETLY QUITS']);
      subhead = 'The once-famous hero ' + (over.cause.includes('private') ? 'traded the cape for a corner office' : 'has vanished from public life');
      lede = run.hero.name + ', better known as ' + hero + ', ' + over.cause + (/\d/.test(over.cause) ? '' : ' at ' + over.age) + '. After ' + years + ' years in the mask, ' + run.cityName + ' barely noticed. Once ' + ep + ', ' + hero + ' leaves a mixed record.';
    }

    const hl = highlights(run);
    const paras = [lede];
    const names = [run.hero.heroName, run.hero.name, run.cityName].concat(run.rivals.map((x) => x.name), run.rels.map((x) => x.alias || x.name), run.rels.map((x) => x.name), run.sponsors.map((x) => x.brand));
    const soft = (t) => (names.some((n) => n && t.startsWith(n)) ? t : lc(t));
    if (hl.length) paras.push('Among the moments ' + run.cityName + ' will remember: ' + hl.map((e) => soft(e.text.replace(/\.$/, '')) + ' (' + e.y + ')').join('; ') + '.');
    if (run.arc && run.arc.ending) paras.push('In the end, the story that began with their origin closed the way they chose: they ' + run.arc.ending + '.');
    const rl = rivalLine(run, r);
    if (rl) paras.push(rl);
    const tl = HC.engine.traitLabels(run);
    if (tl.length) paras.push('Those who knew them called them ' + joinList(tl.map((t) => t.label.toLowerCase())) + '.');
    const ml = moneyLine(run);
    if (ml) paras.push(ml);
    paras.push(personalLine(run, died));
    if (run.flags.unmasked) paras.push('Their identity became public in their later career, a choice they said they never regretted.');
    else if (format === 'obit' || format === 'tabloid') paras.push('Until today, their real name was known only to a handful of people.');

    const q = quote(run, rng);
    const ledger =
      format === 'plaque'
        ? [{ v: years, k: 'Years served' }, { v: fmt(c.saves), k: 'Lives saved' }, { v: grade, k: 'Legacy' }]
        : format === 'wanted'
          ? [{ v: fmt(c.saves), k: 'Once saved' }, { v: c.scandals, k: 'Scandals' }, { v: grade, k: 'Legacy' }]
          : format === 'campaign'
            ? [{ v: fmt(c.saves), k: 'Lives saved' }, { v: run.appr.city + '%', k: 'City approval' }, { v: grade, k: 'Legacy' }]
            : [{ v: fmt(c.saves), k: 'Saves' }, { v: c.bones, k: 'Broken bones' }, { v: grade, k: 'Legacy' }];

    return {
      format, paper: era.paper, headline, subhead, paragraphs: paras, quote: q, ledger, grade, score,
      dateline: seasonName(over.turn) + ' ' + over.year,
      price: era.id === 'golden' ? '10¢' : era.id === 'grim' ? '50¢' : 'FREE',
    };
  }

  function pronounAge(age) {
    return 'they were ' + age;
  }

  function seasonName(turn) {
    return ['Winter', 'Spring', 'Summer', 'Fall'][turn % 4];
  }

  // Compact facts for the optional AI rewrite.
  function facts(run, doc) {
    return {
      hero: run.hero.heroName, realName: run.hero.name, city: run.cityName,
      power: (HC.data.POWERS.find((p) => p.id === run.hero.power) || {}).label,
      origin: (HC.data.ORIGINS.find((o) => o.id === run.hero.origin) || {}).label,
      fate: run.over.fate, cause: run.over.cause, year: run.over.year, age: run.over.age,
      yearsActive: Math.floor(run.over.turn / 4), era: HC.engine.eraFor(run, run.over.year).label,
      reputation: HC.engine.traitLabels(run).map((t) => t.label), originStoryEnding: run.arc.ending || null,
      dayJob: run.job.id, cityType: run.cityType,
      approval: run.appr, counters: run.counters, legacyGrade: doc.grade, format: doc.format, paper: doc.paper,
      rivals: run.rivals.map((r) => ({ name: r.name, status: r.status, fights: r.encounters })),
      people: run.rels.map((r) => ({ name: r.name, alias: r.alias, role: r.role, kin: r.kin, status: r.status })),
      lifeLog: run.log.filter((e) => e.w >= 2).slice(-40).map((e) => e.y + ': ' + e.text),
    };
  }

  HC.obituary = { generate, facts, GRADE_RANK };
})((globalThis.HC = globalThis.HC || {}));
