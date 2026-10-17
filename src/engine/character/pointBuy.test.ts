import { describe, expect, it } from 'vitest';
import { fixturePack } from '../pack/__fixtures__/fixture';
import {
  allocationErrors,
  baseAllocation,
  canLower,
  canRaise,
  costOf,
  finalStats,
  lower,
  POINT_BUY,
  pointsLeft,
  raise,
  recommendedAllocation,
} from './pointBuy';

const pack = fixturePack();
const soldier = pack.roles[0]!; // might +2, agility +1
const mage = pack.roles[1]!; // wits +2

describe('point-buy costs', () => {
  it('costs 1 per step up to 5, 2 per step above, and refunds 1 per step below base', () => {
    expect([1, 2, 3, 4, 5, 6, 7].map(costOf)).toEqual([-2, -1, 0, 1, 2, 4, 6]);
  });

  it('starts with the full budget', () => {
    expect(pointsLeft(baseAllocation())).toBe(POINT_BUY.budget);
  });

  it('raises and lowers within limits', () => {
    let a = baseAllocation();
    a = raise(raise(raise(raise(a, 'might'), 'might'), 'might'), 'might'); // 3 → 7 costs 6
    expect(a.might).toBe(7);
    expect(pointsLeft(a)).toBe(0);
    expect(canRaise(a, 'might')).toBe(false); // at max
    expect(canRaise(a, 'agility')).toBe(false); // no points left
    a = lower(a, 'wits'); // refund
    expect(pointsLeft(a)).toBe(1);
    expect(canRaise(a, 'agility')).toBe(true);
    a = lower(lower(a, 'presence'), 'presence');
    expect(a.presence).toBe(POINT_BUY.min);
    expect(canLower(a, 'presence')).toBe(false);
    expect(lower(a, 'presence')).toBe(a);
  });

  it('reports invalid allocations', () => {
    expect(allocationErrors(baseAllocation())).toEqual([]);
    expect(allocationErrors({ might: 7, agility: 7, wits: 3, presence: 3 })[0]).toMatch(/spent 12/);
    expect(allocationErrors({ might: 0, agility: 3, wits: 3, presence: 3 })[0]).toMatch(/might/);
    expect(allocationErrors({ might: 2.5, agility: 3, wits: 3, presence: 3 })).toHaveLength(1);
  });
});

describe('role bonuses', () => {
  it('adds bonuses and caps the result', () => {
    const stats = finalStats({ might: 7, agility: 3, wits: 3, presence: 3 }, soldier);
    expect(stats).toEqual({ might: 9, agility: 4, wits: 3, presence: 3 });
    const capped = finalStats(
      { might: 7, agility: 3, wits: 3, presence: 3 },
      {
        ...soldier,
        statBonuses: { might: 5 },
      },
    );
    expect(capped.might).toBe(POINT_BUY.cap);
  });

  it('recommends a legal build that favours the role bonuses', () => {
    for (const role of [soldier, mage]) {
      const alloc = recommendedAllocation(role);
      expect(allocationErrors(alloc)).toEqual([]);
      expect(pointsLeft(alloc)).toBe(0);
    }
    expect(recommendedAllocation(mage).wits).toBe(5);
    expect(recommendedAllocation(soldier)).toMatchObject({ might: 5, agility: 5 });
  });
});
