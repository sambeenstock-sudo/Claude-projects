import { describe, expect, it } from 'vitest';
import { createRng, fromState, seedFromString } from './rng';

describe('rng', () => {
  it('is deterministic for the same seed', () => {
    const a = createRng(42);
    const b = createRng(42);
    const seqA = Array.from({ length: 20 }, () => a.next());
    const seqB = Array.from({ length: 20 }, () => b.next());
    expect(seqA).toEqual(seqB);
  });

  it('differs for different seeds', () => {
    expect(createRng(1).next()).not.toEqual(createRng(2).next());
  });

  it('accepts string seeds deterministically', () => {
    expect(seedFromString('hello')).toBe(seedFromString('hello'));
    expect(createRng('hello').next()).toBe(createRng('hello').next());
  });

  it('next() stays within [0, 1)', () => {
    const rng = createRng(7);
    for (let i = 0; i < 10_000; i++) {
      const v = rng.next();
      expect(v).toBeGreaterThanOrEqual(0);
      expect(v).toBeLessThan(1);
    }
  });

  it('int() covers the inclusive range roughly uniformly', () => {
    const rng = createRng(123);
    const counts = [0, 0, 0, 0, 0, 0];
    const n = 60_000;
    for (let i = 0; i < n; i++) counts[rng.int(1, 6) - 1]!++;
    for (const c of counts) expect(c / n).toBeCloseTo(1 / 6, 1);
  });

  it('int() rejects invalid ranges', () => {
    expect(() => createRng(1).int(5, 1)).toThrow(RangeError);
  });

  it('can be saved and restored mid-sequence', () => {
    const rng = createRng(99);
    rng.next();
    rng.next();
    const saved = rng.getState();
    const expected = [rng.next(), rng.next(), rng.next()];
    const restored = fromState(saved);
    expect([restored.next(), restored.next(), restored.next()]).toEqual(expected);
  });

  it('pick() throws on empty arrays and returns members otherwise', () => {
    const rng = createRng(5);
    expect(() => rng.pick([])).toThrow();
    const items = ['a', 'b', 'c'];
    for (let i = 0; i < 50; i++) expect(items).toContain(rng.pick(items));
  });

  it('weighted() never picks zero-weight items', () => {
    const rng = createRng(8);
    const items = [
      { id: 'never', w: 0 },
      { id: 'always', w: 3 },
    ];
    for (let i = 0; i < 200; i++) expect(rng.weighted(items, (x) => x.w).id).toBe('always');
  });

  it('shuffle() returns a permutation without mutating the input', () => {
    const input = [1, 2, 3, 4, 5, 6, 7, 8];
    const out = createRng(3).shuffle(input);
    expect(input).toEqual([1, 2, 3, 4, 5, 6, 7, 8]);
    expect([...out].sort((a, b) => a - b)).toEqual(input);
  });
});
