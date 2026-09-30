// Persistence between sessions and between runs: the save file, the Hall of
// Fame, retcons, daily scores and the legacy that carries into the next hero.
(function (HC) {
  'use strict';

  const META_KEY = 'cnc.meta.v1';
  const RUN_KEY = 'cnc.run.v1';

  function store() {
    try {
      return globalThis.localStorage || null;
    } catch (e) {
      return null;
    }
  }
  function read(key) {
    try {
      const s = store();
      const raw = s && s.getItem(key);
      return raw ? JSON.parse(raw) : null;
    } catch (e) {
      return null;
    }
  }
  function write(key, val) {
    try {
      const s = store();
      if (!s) return false;
      if (val == null) s.removeItem(key);
      else s.setItem(key, JSON.stringify(val));
      return true;
    } catch (e) {
      return false;
    }
  }

  function freshMeta() {
    return {
      v: 1, retcons: 1, heroes: [], daily: {}, worldYear: null, cityName: null, runs: 0,
      unlocks: { origins: [], powers: [], modes: [] }, achievements: {},
      settings: { apiKey: '', motion: true, aiAuto: false, wildcards: true },
    };
  }

  function loadMeta() {
    const m = read(META_KEY);
    if (!m) return freshMeta();
    const f = freshMeta();
    return Object.assign(f, m, {
      settings: Object.assign(f.settings, m.settings || {}),
      unlocks: Object.assign(f.unlocks, m.unlocks || {}),
      achievements: m.achievements || {},
    });
  }
  const saveMeta = (m) => write(META_KEY, m);
  const loadRun = () => read(RUN_KEY);
  const saveRun = (r) => write(RUN_KEY, r);
  const clearRun = () => write(RUN_KEY, null);

  function todayKey(d) {
    d = d || new Date();
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  }

  // Everything a later run needs to know about a finished hero.
  function recordRun(meta, run, doc) {
    const rec = {
      id: run.id,
      name: run.hero.name,
      heroName: run.hero.heroName,
      power: run.hero.power,
      origin: run.hero.origin,
      costume: run.hero.costume,
      cityName: run.cityName,
      fate: run.over.fate,
      cause: run.over.cause,
      startYear: run.startYear,
      endYear: run.over.year,
      age: run.over.age,
      grade: doc.grade,
      score: doc.score,
      daily: run.daily ? run.seed : null,
      seed: run.seed,
      issues: run.over.issue + 1,
      saves: run.counters.saves,
      scandals: run.counters.scandals,
      rivals: run.rivals.map((r) => ({ ...r })),
      successorOf: run.hero.successorOf ? run.hero.successorOf.heroName : null,
      rookieAge: run.startAge,
      wear: HC.engine.wearOf(run),
      traits: HC.engine.traitLabels(run).map((t) => t.label),
      arcEnding: run.arc.ending || null,
      doc,
    };
    if (meta.heroes.some((h) => h.id === rec.id)) return { rec, earned: 0, achievements: [] };
    meta.heroes.unshift(rec);
    meta.heroes = meta.heroes.slice(0, 60);
    meta.runs++;
    let earned = 0;
    if (run.daily) {
      const k = run.seed.replace('DAILY-', '');
      meta.daily[k] = Math.max(meta.daily[k] || 0, doc.score);
    } else {
      earned = HC.engine.retconsEarned(doc.grade);
      meta.retcons = Math.min(9, meta.retcons + earned);
      meta.worldYear = run.over.year;
      meta.cityName = run.cityName;
    }
    // Achievements and what they unlock.
    const got = [];
    for (const a of HC.world.ACHIEVEMENTS) {
      if (meta.achievements[a.id]) continue;
      let ok = false;
      try {
        ok = !!a.test(run, doc, meta);
      } catch (e) {
        ok = false;
      }
      if (!ok) continue;
      meta.achievements[a.id] = run.over.year;
      const unlocked = [];
      for (const kind of ['origins', 'powers', 'modes']) {
        for (const id of (a.unlocks && a.unlocks[kind]) || []) {
          if (!meta.unlocks[kind].includes(id)) {
            meta.unlocks[kind].push(id);
            const list = kind === 'origins' ? HC.data.ORIGINS : kind === 'powers' ? HC.data.POWERS : HC.world.MODES;
            const item = list.find((x) => x.id === id);
            unlocked.push((kind === 'origins' ? 'Origin: ' : kind === 'powers' ? 'Power: ' : 'Challenge: ') + (item ? item.label : id));
          }
        }
      }
      got.push({ id: a.id, name: a.name, desc: a.desc, unlocked });
    }
    saveMeta(meta);
    return { rec, earned, achievements: got };
  }

  // Build the legacy a new hero inherits: who has a statue, who might mentor
  // them, which old villains are still out there, and who fell from grace.
  function buildLegacy(meta, startYear) {
    const past = meta.heroes.filter((h) => !h.daily);
    const legacy = { returning: [] };
    legacy.statue = past.find((h) => h.fate === 'died' && HC.obituary.GRADE_RANK[h.grade] >= 2) || null;
    legacy.mentor =
      past.find((h) => (h.fate === 'retired' || h.fate === 'depowered') && h.age + (startYear - h.endYear) <= 84 && HC.obituary.GRADE_RANK[h.grade] >= 2) || null;
    legacy.mayor = past.find((h) => h.fate === 'mayor' && startYear - h.endYear <= 16) || null;
    // A hero who turned villain comes back as one.
    for (const h of past.slice(0, 6)) {
      if (h.fate !== 'villain') continue;
      const ageNow = h.age + Math.max(0, startYear - h.endYear);
      if (ageNow >= 72) continue;
      legacy.returning.push({
        id: 'hv' + h.id, name: h.heroName, realName: h.name, style: 'mastermind', power: 72, grudge: 60, age: ageNow,
        status: 'active', legacyOf: 'their own former heroics', origin: 'once the hero ' + h.heroName, gimmick: 'everything they learned as a hero',
        encounters: 0, heroWins: 0, heroLosses: 0, adapt: { power: 0, wits: 0, charm: 0 }, rank: 1, scars: 2, epithet: null,
      });
    }
    legacy.fallen = past.find((h) => HC.obituary.GRADE_RANK[h.grade] <= 1 || h.scandals >= 3) || null;
    if (legacy.fallen && (legacy.fallen === legacy.mentor || legacy.fallen === legacy.statue)) legacy.fallen = null;
    for (const h of past.slice(0, 6)) {
      for (const r of h.rivals || []) {
        const ageNow = r.age + Math.max(0, startYear - h.endYear);
        if ((r.status === 'active' || r.status === 'jailed') && ageNow < 70 && !legacy.returning.some((x) => x.id === r.id)) {
          legacy.returning.push({ ...r, age: ageNow, grudge: 50, legacyOf: h.heroName });
        }
      }
    }
    // Keep only small, serializable summaries in the run.
    const slim = (h) => (h ? { id: h.id, name: h.name, heroName: h.heroName, grade: h.grade, endYear: h.endYear } : null);
    return { statue: slim(legacy.statue), mentor: slim(legacy.mentor), fallen: slim(legacy.fallen), mayor: slim(legacy.mayor), returning: legacy.returning.slice(0, 4) };
  }

  // World settings for a brand new (non-daily) hero.
  function worldFor(meta, setup) {
    if (!meta.worldYear) return { legacy: buildLegacy(meta, setup.startYear) };
    const startYear = Math.min(2035, meta.worldYear + 1);
    return { startYear, cityName: meta.cityName || setup.cityName, legacy: buildLegacy(meta, startYear) };
  }

  // Sidekick succession: the sidekick takes the mantle and the enemies.
  function successorWorld(meta, run) {
    const sk = run.rels.find((r) => r.role === 'sidekick' && r.status === 'ok' && r.bond >= 40);
    if (!sk || run.daily) return null;
    const rng = HC.rngFromString('succ:' + run.id);
    const yearsTogether = Math.floor((run.turn - sk.since) / 4);
    const pred = { id: run.id, name: run.hero.name, heroName: run.hero.heroName, grade: HC.engine.scoreRun(run).grade, endYear: run.over.year };
    return {
      sidekick: sk,
      world: {
        startYear: run.over.year,
        startAge: Math.min(40, 16 + yearsTogether + rng.int(0, 3)),
        cityName: run.cityName,
        cityType: run.cityType,
        costume: Object.assign(HC.engine.rollCostume(rng), { suit: run.hero.costume.trim, trim: run.hero.costume.suit }),
        successorOf: pred,
        legacy: Object.assign(buildLegacy(meta, run.over.year), run.over.fate === 'died' ? { statue: pred } : {}),
        inherit: {
          appr: run.appr,
          rivals: run.rivals
            .filter((r) => r.status === 'active' || r.status === 'jailed')
            .concat(
              run.over.fate === 'villain'
                ? [{
                    id: 'hv' + run.id, name: run.hero.heroName, realName: run.hero.name, style: 'mastermind', power: Math.max(65, run.stats.power), grudge: 70,
                    age: run.age, status: 'active', origin: 'your own mentor, turned villain', gimmick: 'everything they taught you',
                    encounters: 0, heroWins: 0, heroLosses: 0, adapt: { power: 0, wits: 0, charm: 0 }, rank: 1, scars: 1, epithet: null,
                  }]
                : []
            ),
          mentor: ['retired', 'depowered', 'mayor'].includes(run.over.fate) ? { name: run.hero.name, alias: run.hero.heroName, bond: 70 } : null,
        },
      },
      pick: { name: sk.name, heroName: sk.alias || sk.name.split(' ')[0], jobId: 'none' },
    };
  }

  HC.meta = { loadMeta, saveMeta, loadRun, saveRun, clearRun, recordRun, buildLegacy, worldFor, successorWorld, todayKey, freshMeta };
})((globalThis.HC = globalThis.HC || {}));
