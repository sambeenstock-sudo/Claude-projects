import { describe, expect, it } from 'vitest';
import type { Character } from '../character/character';
import { findById } from '../pack/query';
import type { Enemy } from '../pack/schema';
import { createRng } from '../rng';
import { mage, makeCharacter, pack } from '../scene/testHelpers';
import { fairDefense, RANKS, scaledStats, type FoeRank } from './balance';
import { resolveRound, startCombat } from './combat';

const ogre = findById(pack.enemies, 'ogre') as Enemy;

describe('scaledStats', () => {
  it('makes bosses tougher than elites tougher than minions', () => {
    const c = makeCharacter();
    const [minion, elite, boss] = (['minion', 'elite', 'boss'] as const).map((r) =>
      scaledStats(pack, c, ogre, r),
    );
    expect(minion!.health!).toBeLessThan(elite!.health!);
    expect(elite!.health!).toBeLessThan(boss!.health!);
  });

  it('eases with a lower difficulty and toughens with level', () => {
    const c = makeCharacter();
    const normal = scaledStats(pack, c, ogre, 'boss');
    const eased = scaledStats(pack, c, ogre, 'boss', 1, 0.5);
    expect(eased.health!).toBeLessThan(normal.health!);
    expect(eased.attack!).toBeLessThanOrEqual(normal.attack!);
    expect(scaledStats(pack, c, ogre, 'boss', 3).health!).toBeGreaterThan(normal.health!);
  });

  it("caps defence so the player's hit chance stays high", () => {
    expect(fairDefense(pack, makeCharacter(), { ...ogre, defense: 20 })).toBeLessThanOrEqual(0);
    expect(
      fairDefense(
        pack,
        { ...makeCharacter(), stats: { might: 3, agility: 9, wits: 3, presence: 3 } },
        ogre,
      ),
    ).toBe(2);
  });
});

/** Attack-only fights; returns the average share of max health lost and the win rate. */
function simulate(character: Character, rank: FoeRank, fights = 3000) {
  let lost = 0;
  let wins = 0;
  const stats = scaledStats(pack, character, ogre, rank);
  for (let seed = 0; seed < fights; seed++) {
    const rng = createRng(seed);
    let c = { ...character, health: 10_000, maxHealth: character.maxHealth };
    let k = startCombat(pack, {
      enemy: 'ogre',
      ...stats,
      canFlee: false,
      win: { effects: [], next: 'end' },
    });
    for (let round = 0; round < 100; round++) {
      const r = resolveRound(pack, c, k, { type: 'attack' }, rng);
      c = r.character;
      k = r.combat;
      if (r.outcome !== 'ongoing') break;
    }
    lost += (10_000 - c.health) / character.maxHealth;
    if (k.enemy.health <= 0) wins++;
  }
  return { share: lost / fights, wins: wins / fights };
}

describe('fight cost matches its rank', () => {
  it.each(['minion', 'elite', 'boss'] as const)('a %s costs about its share of health', (rank) => {
    for (const c of [makeCharacter(), mage()]) {
      const { share, wins } = simulate(c, rank);
      expect(wins).toBe(1);
      expect(share).toBeGreaterThan(RANKS[rank].healthShare * 0.6);
      expect(share).toBeLessThan(RANKS[rank].healthShare * 1.5);
    }
  });
});
