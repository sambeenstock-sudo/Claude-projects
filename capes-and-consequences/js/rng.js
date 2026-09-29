// Seeded randomness. Every run carries its RNG state in `run.rng`, so a seed
// replays the same career and a retcon (state restore) rewinds the dice too.
(function (HC) {
  'use strict';

  function hashString(str) {
    let h = 1779033703 ^ str.length;
    for (let i = 0; i < str.length; i++) {
      h = Math.imul(h ^ str.charCodeAt(i), 3432918353);
      h = (h << 13) | (h >>> 19);
    }
    h = Math.imul(h ^ (h >>> 16), 2246822507);
    h = Math.imul(h ^ (h >>> 13), 3266489909);
    return (h ^= h >>> 16) >>> 0;
  }

  // mulberry32 over a holder object so the state lives inside the run.
  function makeRng(holder, key) {
    key = key || 'rng';
    const next = () => {
      let t = (holder[key] = (holder[key] + 0x6d2b79f5) >>> 0);
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
    const rng = {
      next,
      int: (a, b) => a + Math.floor(next() * (b - a + 1)),
      chance: (p) => next() < p,
      pick: (arr) => arr[Math.floor(next() * arr.length)],
      weighted(items, weightOf) {
        let total = 0;
        const ws = items.map((it) => {
          const w = Math.max(0, weightOf(it));
          total += w;
          return w;
        });
        if (total <= 0) return null;
        let r = next() * total;
        for (let i = 0; i < items.length; i++) {
          r -= ws[i];
          if (r < 0) return items[i];
        }
        return items[items.length - 1];
      },
      shuffle(arr) {
        const a = arr.slice();
        for (let i = a.length - 1; i > 0; i--) {
          const j = Math.floor(next() * (i + 1));
          [a[i], a[j]] = [a[j], a[i]];
        }
        return a;
      },
    };
    return rng;
  }

  // Throwaway RNG from a string, for things that must be stable per seed
  // (portraits, obituary wording) without advancing the run's dice.
  function rngFromString(str) {
    return makeRng({ rng: hashString(str) });
  }

  HC.hashString = hashString;
  HC.makeRng = makeRng;
  HC.rngFromString = rngFromString;
})((globalThis.HC = globalThis.HC || {}));
