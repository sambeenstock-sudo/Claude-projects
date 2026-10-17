import { describe, expect, it } from 'vitest';
import { chanceToSucceed, formatModifier, skillCheck, statModifier } from './dice';
import { createRng } from './rng';

describe('skillCheck', () => {
  it('adds the stat modifier to a d20 roll', () => {
    const r = skillCheck(createRng(1), 7, 12);
    expect(r.modifier).toBe(4);
    expect(r.total).toBe(r.roll + 4);
    expect(r.roll).toBeGreaterThanOrEqual(1);
    expect(r.roll).toBeLessThanOrEqual(20);
    expect(r.success).toBe(r.roll === 20 || (r.roll !== 1 && r.total >= 12));
  });

  it('is deterministic for a seed', () => {
    expect(skillCheck(createRng(5), 5, 10)).toEqual(skillCheck(createRng(5), 5, 10));
  });

  it('treats natural 20 as success and natural 1 as failure', () => {
    let sawNat20 = false;
    let sawNat1 = false;
    for (let seed = 0; seed < 2000; seed++) {
      const high = skillCheck(createRng(seed), 1, 30); // impossible except on a 20
      const low = skillCheck(createRng(seed), 10, 2); // certain except on a 1
      if (high.roll === 20) {
        sawNat20 = true;
        expect(high.success).toBe(true);
      } else expect(high.success).toBe(false);
      if (low.roll === 1) {
        sawNat1 = true;
        expect(low.success).toBe(false);
      } else expect(low.success).toBe(true);
    }
    expect(sawNat20 && sawNat1).toBe(true);
  });

  it('matches the predicted success rate', () => {
    let wins = 0;
    const n = 20_000;
    const rng = createRng(77);
    for (let i = 0; i < n; i++) if (skillCheck(rng, 5, 12).success) wins++;
    expect(wins / n).toBeCloseTo(chanceToSucceed(statModifier(5), 12), 1);
  });
});

describe('helpers', () => {
  it('computes modifiers and odds', () => {
    expect([1, 3, 10].map(statModifier)).toEqual([-2, 0, 7]);
    expect(chanceToSucceed(0, 11)).toBe(0.5);
    expect(chanceToSucceed(0, 40)).toBe(0.05);
    expect(chanceToSucceed(10, 2)).toBe(0.95);
    expect(formatModifier(3)).toBe('+3');
    expect(formatModifier(-1)).toBe('−1');
  });
});
