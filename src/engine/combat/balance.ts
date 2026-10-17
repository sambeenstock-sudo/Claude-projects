/**
 * Fitting generated fights to the character. Pack enemies keep their names, descriptions,
 * defence (capped) and loot; their health and damage are set so that, in expectation, a fight
 * lasts a set number of rounds and costs the character a set share of their maximum health.
 * Because the cost is fixed by rank, armour does not change how much a generated fight hurts;
 * it matters in hand-written fights, which use the pack's own numbers.
 */
import type { Character } from '../character/character';
import { chanceToSucceed } from '../dice';
import type { Enemy, Fight, Pack } from '../pack/schema';
import { playerProfile } from './combat';

export type FoeRank = 'minion' | 'elite' | 'boss';

export const RANKS: Record<FoeRank, { rounds: number; healthShare: number }> = {
  /** A quick scrap on the road. */
  minion: { rounds: 2, healthShare: 0.12 },
  /** A real threat in the middle of a quest. */
  elite: { rounds: 3, healthShare: 0.2 },
  /** The end of a quest. */
  boss: { rounds: 4, healthShare: 0.3 },
};

/**
 * Defence used for generated fights: the pack's value, capped so the player hits at least
 * 70% of the time (when their Agility allows). Long strings of misses are what make fights
 * swingy, so keeping the hit rate up keeps fights fair.
 */
export function fairDefense(pack: Pack, character: Character, enemy: Enemy): number {
  const me = playerProfile(pack, character);
  return Math.max(0, Math.min(enemy.defense, me.hitBonus - 3));
}

export function expectedPlayerDamagePerRound(
  pack: Pack,
  character: Character,
  defense: number,
): number {
  const me = playerProfile(pack, character);
  return chanceToSucceed(me.hitBonus, 10 + defense) * (me.damageBase + 1);
}

/**
 * Health, attack and hit bonus for `enemy` at `rank` against `character`. `level` makes later
 * quests a little tougher (+10% health per level above 1).
 */
export function scaledStats(
  pack: Pack,
  character: Character,
  enemy: Enemy,
  rank: FoeRank,
  level = character.level,
  /** Multiplies health and damage; below 1 makes the fight easier. */
  difficulty = 1,
): Pick<Fight, 'health' | 'attack' | 'defense' | 'hitBonus'> {
  const spec = RANKS[rank];
  const defense = fairDefense(pack, character, enemy);
  const dpr = expectedPlayerDamagePerRound(pack, character, defense);
  const health = Math.max(4, Math.round(dpr * spec.rounds * (1 + 0.1 * (level - 1)) * difficulty));

  // Aim for the enemy to hit about 60% of the time whatever the character's armour: rare,
  // huge hits against heavy armour would make fights swingy without changing their cost.
  const me = playerProfile(pack, character);
  const hitBonus = me.defense - 9;
  const pHit = chanceToSucceed(hitBonus, me.defense);
  // The enemy acts about once per round the fight lasts.
  const attack = Math.max(
    1,
    Math.round(((spec.healthShare * character.maxHealth) / (spec.rounds * pHit)) * difficulty),
  );
  return { health, attack, defense, hitBonus };
}
