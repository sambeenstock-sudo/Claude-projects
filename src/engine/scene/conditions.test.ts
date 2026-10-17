import { describe, expect, it } from 'vitest';
import type { Condition } from '../pack/schema';
import { evaluate, unmetReasons, type ConditionContext } from './conditions';
import { mage, makeCharacter, pack } from './testHelpers';

const soldier = makeCharacter(); // early, guard, might 5, agility 4, sword + 2 potions, 10 coins
const ctx = (flags: string[] = [], character = soldier): ConditionContext => ({
  character,
  flags: new Set(flags),
});

describe('evaluate', () => {
  const cases: [string, Condition, boolean][] = [
    ['has item', { item: 'sword' }, true],
    ['lacks item', { item: 'shield' }, false],
    ['stat at least (met)', { stat: { might: 5 } }, true],
    ['stat at least (unmet)', { stat: { might: 6 } }, false],
    ['several stats must all be met', { stat: { might: 5, wits: 4 } }, false],
    ['role match', { role: 'soldier' }, true],
    ['role list', { role: ['mage', 'soldier'] }, true],
    ['role mismatch', { role: 'mage' }, false],
    ['faction match', { faction: 'guard' }, true],
    ['faction mismatch', { faction: ['bandits'] }, false],
    ['era', { era: 'early' }, true],
    ['currency at least', { currency: 10 }, true],
    ['currency short', { currency: 11 }, false],
    ['power (none)', { power: 1 }, false],
    ['all', { all: [{ item: 'sword' }, { role: 'soldier' }] }, true],
    ['all with one false', { all: [{ item: 'sword' }, { role: 'mage' }] }, false],
    ['any', { any: [{ role: 'mage' }, { item: 'potion' }] }, true],
    ['any all false', { any: [{ role: 'mage' }, { item: 'shield' }] }, false],
    ['not', { not: { item: 'shield' } }, true],
  ];
  it.each(cases)('%s', (_label, cond, expected) => {
    expect(evaluate(cond, ctx())).toBe(expected);
  });

  it('checks flags', () => {
    expect(evaluate({ flag: 'met-guard' }, ctx())).toBe(false);
    expect(evaluate({ flag: 'met-guard' }, ctx(['met-guard']))).toBe(true);
  });

  it('treats "no faction" as matching no faction condition', () => {
    expect(evaluate({ faction: 'guard' }, ctx([], mage()))).toBe(false);
    expect(evaluate({ not: { faction: ['guard', 'bandits'] } }, ctx([], mage()))).toBe(true);
  });

  it('checks power against the current pool', () => {
    const m = mage();
    expect(evaluate({ power: m.power }, ctx([], m))).toBe(true);
    expect(evaluate({ power: m.power + 1 }, ctx([], m))).toBe(false);
  });

  it('throws on an empty condition', () => {
    expect(() => evaluate({}, ctx())).toThrow();
  });
});

describe('unmetReasons', () => {
  const reasons = (cond: Condition, c = ctx()) => unmetReasons(cond, c, pack);

  it('is empty when the condition holds', () => {
    expect(reasons({ item: 'sword' })).toEqual([]);
  });

  it("uses the pack's names and terms", () => {
    expect(reasons({ item: 'shield' })).toEqual(['Requires Shield']);
    expect(reasons({ stat: { might: 9, agility: 1 } })).toEqual(['Requires Brawn 9']);
    expect(reasons({ role: ['mage'] })).toEqual(['Mage only']);
    expect(reasons({ faction: ['bandits', 'guard'] }, ctx([], mage()))).toEqual([
      'Bandits or The Guard only',
    ]);
    expect(reasons({ era: 'late' })).toEqual(['Only during Late Age']);
    expect(reasons({ currency: 1 }, ctx([], { ...soldier, currency: 0 }))).toEqual([
      'Requires 1 coin',
    ]);
    expect(reasons({ currency: 50 })).toEqual(['Requires 50 coins']);
    expect(reasons({ power: 3 })).toEqual(['Requires 3 spark points']);
    expect(reasons({ flag: 'secret' })).toEqual(['Not available yet']);
  });

  it('lists only the failing parts of "all", and summarises "any"', () => {
    expect(reasons({ all: [{ item: 'sword' }, { item: 'shield' }, { currency: 99 }] })).toEqual([
      'Requires Shield',
      'Requires 99 coins',
    ]);
    expect(reasons({ any: [{ item: 'shield' }, { role: 'mage' }] })).toEqual([
      'One of: Requires Shield; Mage only',
    ]);
    expect(reasons({ not: { item: 'sword' } })).toEqual(['Not available']);
  });
});
