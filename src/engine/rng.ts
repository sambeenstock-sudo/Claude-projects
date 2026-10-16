/**
 * Seedable pseudo-random number generator (mulberry32).
 *
 * Every random decision in the game must go through an `Rng` so that a run can be
 * reproduced from its seed. Never call Math.random() directly (enforced by ESLint).
 */

export interface RngState {
  /** Internal 32-bit state; serialise this to save/restore a run. */
  s: number;
}

export interface Rng {
  /** Float in [0, 1). */
  next(): number;
  /** Integer in [min, max] (inclusive on both ends). */
  int(min: number, max: number): number;
  /** True with probability `p` (0..1). */
  chance(p: number): boolean;
  /** Uniformly pick one element. Throws on an empty array. */
  pick<T>(items: readonly T[]): T;
  /** Pick one element with probability proportional to `weight(item)`. */
  weighted<T>(items: readonly T[], weight: (item: T) => number): T;
  /** Return a shuffled copy (Fisher–Yates). The input is not modified. */
  shuffle<T>(items: readonly T[]): T[];
  /** Snapshot of the current state. */
  getState(): RngState;
}

/** Turn any string into a 32-bit seed (FNV-1a), so seeds can be human-friendly words. */
export function seedFromString(text: string): number {
  let h = 0x811c9dc5;
  for (let i = 0; i < text.length; i++) {
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return h >>> 0;
}

export function createRng(seed: number | string): Rng {
  const initial = typeof seed === 'string' ? seedFromString(seed) : seed >>> 0;
  return fromState({ s: initial });
}

export function fromState(state: RngState): Rng {
  let s = state.s >>> 0;

  const next = (): number => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };

  const int = (min: number, max: number): number => {
    if (!Number.isInteger(min) || !Number.isInteger(max) || max < min) {
      throw new RangeError(`rng.int: invalid range [${min}, ${max}]`);
    }
    return min + Math.floor(next() * (max - min + 1));
  };

  const pick = <T>(items: readonly T[]): T => {
    if (items.length === 0) throw new RangeError('rng.pick: empty array');
    return items[int(0, items.length - 1)] as T;
  };

  const weighted = <T>(items: readonly T[], weight: (item: T) => number): T => {
    if (items.length === 0) throw new RangeError('rng.weighted: empty array');
    const weights = items.map((item) => Math.max(0, weight(item)));
    const total = weights.reduce((a, b) => a + b, 0);
    if (total <= 0) throw new RangeError('rng.weighted: total weight must be > 0');
    let roll = next() * total;
    for (let i = 0; i < items.length; i++) {
      roll -= weights[i] as number;
      if (roll < 0) return items[i] as T;
    }
    return items[items.length - 1] as T;
  };

  const shuffle = <T>(items: readonly T[]): T[] => {
    const out = items.slice();
    for (let i = out.length - 1; i > 0; i--) {
      const j = int(0, i);
      [out[i], out[j]] = [out[j] as T, out[i] as T];
    }
    return out;
  };

  return {
    next,
    int,
    chance: (p) => next() < p,
    pick,
    weighted,
    shuffle,
    getState: () => ({ s }),
  };
}
