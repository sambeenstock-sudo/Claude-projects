import { describe, expect, it } from 'vitest';
import { fixturePack } from '../pack/__fixtures__/fixture';
import { factionOptions, roleOptions } from '../pack/query';
import { createRng } from '../rng';
import {
  createCharacter,
  deriveMaxHealth,
  deriveMaxPower,
  suggestName,
  type CharacterDraft,
} from './character';
import { baseAllocation } from './pointBuy';

const pack = fixturePack();

function draft(overrides: Partial<CharacterDraft> = {}): CharacterDraft {
  return {
    name: 'Alda',
    era: 'early',
    faction: 'guard',
    role: 'soldier',
    allocation: baseAllocation(),
    ...overrides,
  };
}

describe('faction and role options', () => {
  it('lists playable factions in the era plus "no faction" when some role allows it', () => {
    expect(factionOptions(pack, 'early').map((f) => f?.id ?? null)).toEqual(['guard']);
    expect(factionOptions(pack, 'late').map((f) => f?.id ?? null)).toEqual(['guard', null]);
  });

  it('filters roles by era and faction', () => {
    expect(roleOptions(pack, 'early', 'guard').map((r) => r.id)).toEqual(['soldier']);
    expect(roleOptions(pack, 'late', 'guard').map((r) => r.id)).toEqual(['soldier', 'mage']);
    expect(roleOptions(pack, 'late', null).map((r) => r.id)).toEqual(['mage']);
  });
});

describe('createCharacter', () => {
  it('builds a character with bonuses, derived pools, items and abilities', () => {
    const result = createCharacter(
      pack,
      draft({ allocation: { might: 5, agility: 4, wits: 3, presence: 2 } }),
    );
    if (!result.ok) throw new Error(result.errors.join(', '));
    const c = result.character;
    expect(c.stats).toEqual({ might: 7, agility: 5, wits: 3, presence: 2 });
    expect(c.maxHealth).toBe(30 + 2 * (7 - 3));
    expect(c.health).toBe(c.maxHealth);
    expect(c.maxPower).toBe(0);
    expect(c.inventory).toEqual({ sword: 1, potion: 2 });
    expect(c.abilities).toEqual(['shove', 'second-wind']);
    expect(c.currency).toBe(10);
  });

  it('gives power-using roles a pool that grows with wits', () => {
    const result = createCharacter(
      pack,
      draft({
        era: 'late',
        faction: null,
        role: 'mage',
        allocation: { might: 3, agility: 3, wits: 5, presence: 3 },
      }),
    );
    if (!result.ok) throw new Error(result.errors.join(', '));
    expect(result.character.stats.wits).toBe(7);
    expect(result.character.maxPower).toBe(15 + 2 * (7 - 3));
    expect(result.character.power).toBe(result.character.maxPower);
  });

  it('rejects impossible combinations with readable errors', () => {
    const errorsOf = (d: CharacterDraft) => {
      const r = createCharacter(pack, d);
      return r.ok ? [] : r.errors;
    };
    expect(errorsOf(draft({ name: '  ' }))).toContain('enter a name');
    expect(errorsOf(draft({ role: 'mage' }))).toContain('Mage is not playable in Early Age');
    expect(errorsOf(draft({ faction: null }))).toContain(
      'Soldier cannot be played without a faction',
    );
    expect(errorsOf(draft({ faction: 'bandits' }))).toContain('Bandits cannot be joined');
    expect(errorsOf(draft({ era: 'future' }))).toContain('unknown era "future"');
    expect(
      errorsOf(draft({ allocation: { might: 7, agility: 7, wits: 7, presence: 7 } }))[0],
    ).toMatch(/spent/);
  });

  it('derives pools from stats', () => {
    const soldier = pack.roles[0]!;
    expect(deriveMaxHealth(soldier, { might: 1, agility: 3, wits: 3, presence: 3 })).toBe(26);
    expect(deriveMaxPower(soldier, { might: 3, agility: 3, wits: 9, presence: 3 })).toBe(0);
  });
});

describe('suggestName', () => {
  it('is deterministic for a seed and uses the role name list', () => {
    const role = pack.roles[0]!;
    const a = suggestName(pack, role, createRng(9));
    expect(a).toBe(suggestName(pack, role, createRng(9)));
    const [given, family] = a.split(' ');
    expect(pack.names.common?.given).toContain(given);
    expect(pack.names.common?.family).toContain(family);
  });
});
