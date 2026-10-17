import { describe, expect, it } from 'vitest';
import type { Fight } from '../pack/schema';
import { createRng } from '../rng';
import { mage, makeCharacter, pack } from '../scene/testHelpers';
import {
  abilityAvailability,
  playerProfile,
  resolveRound,
  rollEnemyLoot,
  startCombat,
  type CombatState,
} from './combat';

const fight = (overrides: Partial<Fight> = {}): Fight => ({
  enemy: 'wolf',
  canFlee: true,
  win: { effects: [], next: 'square' },
  flee: { effects: [], next: 'square' },
  ...overrides,
});

describe('startCombat', () => {
  it("uses the enemy's own stats by default and the fight's overrides when given", () => {
    const plain = startCombat(pack, fight());
    expect(plain.enemy).toMatchObject({
      name: 'Wolf',
      health: 10,
      maxHealth: 10,
      attack: 3,
      defense: 1,
      hitBonus: 1,
    });
    const custom = startCombat(
      pack,
      fight({ name: 'Old Grey', health: 30, attack: 5, defense: 0, hitBonus: 4 }),
    );
    expect(custom.enemy).toMatchObject({
      name: 'Old Grey',
      health: 30,
      attack: 5,
      defense: 0,
      hitBonus: 4,
    });
    expect(custom.round).toBe(1);
  });
});

describe('resolveRound: attacking', () => {
  it('hits for weapon + might bonus + 0–2, or misses without damage', () => {
    const soldier = makeCharacter(); // sword (4), might 5 → +1
    const base = playerProfile(pack, soldier).damageBase;
    expect(base).toBe(5);
    let hits = 0;
    let misses = 0;
    for (let seed = 0; seed < 300; seed++) {
      const combat = startCombat(pack, fight({ health: 100 }));
      const r = resolveRound(pack, soldier, combat, { type: 'attack' }, createRng(seed));
      const playerLine = r.lines[0];
      if (playerLine?.enemyHealth !== undefined) {
        hits++;
        expect(-playerLine.enemyHealth).toBeGreaterThanOrEqual(base);
        expect(-playerLine.enemyHealth).toBeLessThanOrEqual(base + 2);
        expect(r.combat.enemy.health).toBe(100 + playerLine.enemyHealth);
      } else {
        misses++;
        expect(r.combat.enemy.health).toBe(100);
      }
    }
    expect(hits).toBeGreaterThan(0);
    expect(misses).toBeGreaterThan(0);
  });

  it('wins when the enemy drops to 0 and loses when the player does', () => {
    const won = (() => {
      for (let seed = 0; seed < 50; seed++) {
        const r = resolveRound(
          pack,
          makeCharacter(),
          startCombat(pack, fight({ health: 1 })),
          { type: 'attack' },
          createRng(seed),
        );
        if (r.outcome === 'won') return r;
      }
    })();
    expect(won?.lines.at(-1)?.text).toMatch(/defeats Wolf/);

    const lost = (() => {
      for (let seed = 0; seed < 50; seed++) {
        const fragile = { ...makeCharacter(), health: 1 };
        const r = resolveRound(
          pack,
          fragile,
          startCombat(pack, fight({ health: 999, hitBonus: 30 })),
          { type: 'attack' },
          createRng(seed),
        );
        if (r.outcome === 'lost') return r;
      }
    })();
    expect(lost?.character.health).toBe(0);
    expect(lost?.lines.at(-1)?.text).toMatch(/defeats Alda/);
  });

  it('is deterministic for a seed and never mutates its inputs', () => {
    const c = makeCharacter();
    const combat = startCombat(pack, fight({ health: 50 }));
    const before = structuredClone({ c, combat });
    const a = resolveRound(pack, c, combat, { type: 'attack' }, createRng(3));
    const b = resolveRound(pack, c, combat, { type: 'attack' }, createRng(3));
    expect(a).toEqual(b);
    expect({ c, combat }).toEqual(before);
  });
});

describe('resolveRound: abilities', () => {
  it('spends power, applies the effect and starts the cooldown', () => {
    const m = mage();
    let combat: CombatState = startCombat(pack, fight({ health: 100, hitBonus: -10 }));
    const r = resolveRound(pack, m, combat, { type: 'ability', id: 'spark-bolt' }, createRng(1));
    expect(r.character.power).toBe(m.power - 4);
    expect(r.combat.enemy.health).toBe(91);
    expect(r.lines[0]?.text).toBe('Alda spends 4 Spark on Wolf.');
    // Cooldown 1: unavailable next round, available the round after.
    combat = r.combat;
    expect(abilityAvailability(pack, r.character, combat, pack.abilities[2]!)).toEqual({
      ok: false,
      reason: 'Ready in 1 round',
    });
    const r2 = resolveRound(pack, r.character, combat, { type: 'attack' }, createRng(2));
    expect(abilityAvailability(pack, r2.character, r2.combat, pack.abilities[2]!).ok).toBe(true);
  });

  it('uses up limited abilities until rest, and refuses unavailable ones', () => {
    const s = makeCharacter();
    const combat = startCombat(pack, fight({ health: 100, hitBonus: -10 }));
    const r = resolveRound(pack, s, combat, { type: 'ability', id: 'second-wind' }, createRng(1));
    expect(r.character.abilityUses['second-wind']).toBe(0);
    expect(r.lines[0]?.text).toBe('Alda uses Second Wind on Alda.');
    expect(abilityAvailability(pack, r.character, r.combat, pack.abilities[1]!).reason).toMatch(
      /rest/,
    );
    expect(() =>
      resolveRound(
        pack,
        r.character,
        r.combat,
        { type: 'ability', id: 'second-wind' },
        createRng(2),
      ),
    ).toThrow();
    expect(() =>
      resolveRound(pack, s, combat, { type: 'ability', id: 'spark-bolt' }, createRng(2)),
    ).toThrow(/Not known/);
  });

  it('says why power abilities cannot be afforded, in pack terms', () => {
    const drained = { ...mage(), power: 1 };
    expect(abilityAvailability(pack, drained, { cooldowns: {} }, pack.abilities[2]!).reason).toBe(
      'Needs 4 spark points',
    );
  });

  it('applies buffs to rolls and lets them expire', () => {
    const m = mage();
    const combat = startCombat(pack, fight({ health: 100, hitBonus: -10 }));
    const r = resolveRound(pack, m, combat, { type: 'ability', id: 'focus' }, createRng(1)); // +2 wits, 3 turns
    expect(r.combat.buffs).toEqual([{ stat: 'wits', amount: 2, turns: 2 }]);
    let k = r.combat;
    let c = r.character;
    for (let i = 0; i < 2; i++)
      ({ combat: k, character: c } = resolveRound(
        pack,
        c,
        k,
        { type: 'attack' },
        createRng(10 + i),
      ));
    expect(k.buffs).toEqual([]);
  });
});

describe('resolveRound: items and fleeing', () => {
  it('uses a consumable and removes one from the inventory', () => {
    const hurt = { ...makeCharacter(), health: 5 };
    const r = resolveRound(
      pack,
      hurt,
      startCombat(pack, fight({ health: 100, hitBonus: -10 })),
      { type: 'item', id: 'potion' },
      createRng(1),
    );
    expect(r.character.inventory.potion).toBe(1);
    expect(r.character.health).toBe(15);
    expect(() =>
      resolveRound(
        pack,
        hurt,
        startCombat(pack, fight()),
        { type: 'item', id: 'sword' },
        createRng(1),
      ),
    ).toThrow();
  });

  it('can flee only when allowed, and fleeing can fail', () => {
    expect(() =>
      resolveRound(
        pack,
        makeCharacter(),
        startCombat(pack, fight({ canFlee: false })),
        { type: 'flee' },
        createRng(1),
      ),
    ).toThrow(/escape/);
    const outcomes = new Set<string>();
    for (let seed = 0; seed < 100; seed++) {
      outcomes.add(
        resolveRound(
          pack,
          makeCharacter(),
          startCombat(pack, fight({ health: 100, hitBonus: -10 })),
          { type: 'flee' },
          createRng(seed),
        ).outcome,
      );
    }
    expect(outcomes).toEqual(new Set(['fled', 'ongoing']));
  });
});

describe('rollEnemyLoot', () => {
  it("rolls the enemy's loot chances and currency range", () => {
    const drops = Array.from({ length: 400 }, (_, seed) =>
      rollEnemyLoot(pack, 'wolf', createRng(seed)),
    );
    const pelts = drops.filter((d) => d.items.includes('pelt')).length;
    expect(pelts / drops.length).toBeCloseTo(0.5, 1);
    for (let seed = 0; seed < 50; seed++) {
      const { currency } = rollEnemyLoot(pack, 'bandit', createRng(seed));
      expect(currency).toBeGreaterThanOrEqual(2);
      expect(currency).toBeLessThanOrEqual(8);
    }
  });
});
