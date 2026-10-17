/**
 * Turn-based combat. One call to `resolveRound` = the player acts, then (if still standing)
 * the enemy acts, then buffs and cooldowns tick down. Pure: returns new values.
 *
 * Hit:    d20 + attacker bonus ≥ 10 + defender defence (natural 20 hits, natural 1 misses)
 * Player: bonus = Agility modifier; damage = weapon + half the Might modifier + 0–2
 * Enemy:  bonus = hitBonus; damage = attack −1…+1 (minimum 1)
 * Player defence = best armour + half the Agility modifier.
 */
import type { Character } from '../character/character';
import { rollD20, skillCheck, statModifier } from '../dice';
import { findById } from '../pack/query';
import {
  type Ability,
  type Fight,
  type Item,
  type Outcome,
  type Pack,
  type Stat,
} from '../pack/schema';
import type { Rng } from '../rng';
import { say } from '../text/say';
import { resolveTerms } from '../terms';

export interface Combatant {
  enemyId: string;
  name: string;
  health: number;
  maxHealth: number;
  attack: number;
  defense: number;
  hitBonus: number;
}

export interface Buff {
  stat: Stat;
  amount: number;
  /** Rounds left, including the current one. */
  turns: number;
}

export interface CombatState {
  enemy: Combatant;
  round: number;
  canFlee: boolean;
  buffs: Buff[];
  /** Ability id → rounds before it can be used again. */
  cooldowns: Record<string, number>;
  win: Outcome;
  flee?: Outcome;
  location?: string;
}

export type CombatAction =
  | { type: 'attack' }
  | { type: 'ability'; id: string }
  | { type: 'item'; id: string }
  | { type: 'flee' };

/** One line of combat narration, plus the numbers behind it for the UI. */
export interface CombatLine {
  text: string;
  by: 'player' | 'enemy';
  enemyHealth?: number;
  playerHealth?: number;
  power?: number;
}

export type RoundOutcome = 'ongoing' | 'won' | 'lost' | 'fled';

export const FLEE_DIFFICULTY = 11;
export const FIRST_ROUND = 1;

// ---------------------------------------------------------------------------

export function startCombat(pack: Pack, fight: Fight, location?: string): CombatState {
  const enemy = findById(pack.enemies, fight.enemy);
  if (!enemy) throw new Error(`Unknown enemy "${fight.enemy}"`);
  const health = fight.health ?? enemy.health;
  return {
    enemy: {
      enemyId: enemy.id,
      name: fight.name ?? enemy.name,
      health,
      maxHealth: health,
      attack: fight.attack ?? enemy.attack,
      defense: fight.defense ?? enemy.defense,
      hitBonus: fight.hitBonus ?? enemy.tier,
    },
    round: FIRST_ROUND,
    canFlee: fight.canFlee,
    buffs: [],
    cooldowns: {},
    win: fight.win,
    ...(fight.flee ? { flee: fight.flee } : {}),
    ...(location ? { location } : {}),
  };
}

export function effectiveStats(character: Character, buffs: readonly Buff[]): Record<Stat, number> {
  const out = { ...character.stats };
  for (const b of buffs) out[b.stat] += b.amount;
  return out;
}

/** The character's best weapon (highest attack), or undefined when unarmed. */
export function bestWeapon(pack: Pack, character: Character): Item | undefined {
  return bestOf(pack, character, 'weapon', (i) => i.attack ?? 0);
}

export function bestArmor(pack: Pack, character: Character): Item | undefined {
  return bestOf(pack, character, 'armor', (i) => i.defense ?? 0);
}

function bestOf(pack: Pack, c: Character, type: Item['type'], score: (i: Item) => number) {
  let best: Item | undefined;
  for (const [id, count] of Object.entries(c.inventory)) {
    const item = count > 0 ? findById(pack.items, id) : undefined;
    if (item?.type === type && (!best || score(item) > score(best))) best = item;
  }
  return best;
}

export const UNARMED_ATTACK = 2;

/** Numbers the balance code and the UI need about the player's side of a fight. */
export function playerProfile(pack: Pack, character: Character, buffs: readonly Buff[] = []) {
  const stats = effectiveStats(character, buffs);
  const weapon = bestWeapon(pack, character);
  const armor = bestArmor(pack, character);
  const agility = statModifier(stats.agility);
  return {
    hitBonus: agility,
    damageBase:
      (weapon?.attack ?? UNARMED_ATTACK) + Math.floor(Math.max(0, statModifier(stats.might)) / 2),
    defense: 10 + (armor?.defense ?? 0) + Math.floor(agility / 2),
    weaponName: weapon?.name ?? resolveTerms(pack).unarmed,
  };
}

export interface ActionAvailability {
  ok: boolean;
  /** Why not, for the UI. */
  reason?: string;
}

export function abilityAvailability(
  pack: Pack,
  character: Character,
  combat: Pick<CombatState, 'cooldowns'>,
  ability: Ability,
): ActionAvailability {
  const terms = resolveTerms(pack);
  if (!character.abilities.includes(ability.id)) return { ok: false, reason: 'Not known' };
  const cd = combat.cooldowns[ability.id] ?? 0;
  if (cd > 0) return { ok: false, reason: `Ready in ${cd} ${cd === 1 ? 'round' : 'rounds'}` };
  if (ability.cost > character.power) {
    return { ok: false, reason: `Needs ${ability.cost} ${terms.power?.points ?? 'power'}` };
  }
  if (ability.uses !== undefined && (character.abilityUses[ability.id] ?? 0) <= 0) {
    return { ok: false, reason: 'No uses left until you rest' };
  }
  return { ok: true };
}

/** Consumables the character carries that do something in a fight. */
export function usableItems(pack: Pack, character: Character): Item[] {
  return Object.entries(character.inventory).flatMap(([id, count]) => {
    const item = findById(pack.items, id);
    return item && count > 0 && item.type === 'consumable' && item.effect ? [item] : [];
  });
}

// ---------------------------------------------------------------------------

export interface RoundResult {
  character: Character;
  combat: CombatState;
  lines: CombatLine[];
  outcome: RoundOutcome;
}

export function resolveRound(
  pack: Pack,
  character: Character,
  combat: CombatState,
  action: CombatAction,
  rng: Rng,
): RoundResult {
  let c = character;
  let k: CombatState = {
    ...combat,
    enemy: { ...combat.enemy },
    buffs: [...combat.buffs],
    cooldowns: { ...combat.cooldowns },
  };
  const lines: CombatLine[] = [];
  const terms = resolveTerms(pack);
  const vars = { player: c.name, enemy: k.enemy.name, location: k.location ?? '' };

  const applyEffect = (effect: Ability['effect'], targetName: string) => {
    switch (effect.kind) {
      case 'damage':
        k.enemy.health = Math.max(0, k.enemy.health - effect.amount);
        return { enemyHealth: -effect.amount, target: k.enemy.name };
      case 'heal': {
        const healed = Math.min(effect.amount, c.maxHealth - c.health);
        c = { ...c, health: c.health + healed };
        return { playerHealth: healed, target: targetName };
      }
      case 'restorePower': {
        const restored = Math.min(effect.amount, c.maxPower - c.power);
        c = { ...c, power: c.power + restored };
        return { power: restored, target: targetName };
      }
      case 'buff':
        k.buffs.push({
          stat: effect.stat as Stat,
          amount: effect.amount,
          turns: effect.turns ?? 1,
        });
        return { target: targetName };
    }
  };

  // --- player's action ------------------------------------------------------
  if (action.type === 'attack') {
    const me = playerProfile(pack, c, k.buffs);
    const roll = rollD20(rng);
    const hit = roll === 20 || (roll !== 1 && roll + me.hitBonus >= 10 + k.enemy.defense);
    if (hit) {
      const damage = Math.max(1, me.damageBase + rng.int(0, 2));
      k.enemy.health = Math.max(0, k.enemy.health - damage);
      lines.push({
        by: 'player',
        text: say(pack, 'combat.playerHit', { ...vars, damage, weapon: me.weaponName }, rng),
        enemyHealth: -damage,
      });
    } else {
      lines.push({
        by: 'player',
        text: say(pack, 'combat.playerMiss', { ...vars, weapon: me.weaponName }, rng),
      });
    }
  } else if (action.type === 'ability') {
    const ability = findById(pack.abilities, action.id);
    if (!ability) throw new Error(`Unknown ability "${action.id}"`);
    const can = abilityAvailability(pack, c, k, ability);
    if (!can.ok) throw new Error(`${ability.name} cannot be used: ${can.reason}`);
    if (ability.cost > 0) c = { ...c, power: c.power - ability.cost };
    if (ability.uses !== undefined) {
      c = {
        ...c,
        abilityUses: { ...c.abilityUses, [ability.id]: (c.abilityUses[ability.id] ?? 0) - 1 },
      };
    }
    if (ability.cooldown > 0) k.cooldowns[ability.id] = ability.cooldown + 1;
    const delta = applyEffect(ability.effect, c.name);
    const text =
      ability.cost > 0 && terms.power
        ? say(
            pack,
            'power.use',
            { player: c.name, power: terms.power.name, amount: ability.cost, target: delta.target },
            rng,
          )
        : say(
            pack,
            'ability.use',
            { player: c.name, ability: ability.name, target: delta.target },
            rng,
          );
    lines.push({
      by: 'player',
      text,
      ...(delta.enemyHealth ? { enemyHealth: delta.enemyHealth } : {}),
      ...(delta.playerHealth ? { playerHealth: delta.playerHealth } : {}),
      power: (delta.power ?? 0) - ability.cost || undefined,
    });
  } else if (action.type === 'item') {
    const item = findById(pack.items, action.id);
    if (!item?.effect || item.type !== 'consumable' || (c.inventory[item.id] ?? 0) <= 0) {
      throw new Error(`Cannot use item "${action.id}"`);
    }
    const inventory = { ...c.inventory };
    if ((inventory[item.id] ?? 0) <= 1) delete inventory[item.id];
    else inventory[item.id] = (inventory[item.id] ?? 0) - 1;
    c = { ...c, inventory };
    const delta = applyEffect(item.effect, c.name);
    lines.push({
      by: 'player',
      text: say(pack, 'item.use', { player: c.name, item: item.name }, rng),
      ...(delta.enemyHealth ? { enemyHealth: delta.enemyHealth } : {}),
      ...(delta.playerHealth ? { playerHealth: delta.playerHealth } : {}),
      ...(delta.power ? { power: delta.power } : {}),
    });
  } else {
    if (!k.canFlee) throw new Error('There is no escape from this fight');
    const check = skillCheck(rng, effectiveStats(c, k.buffs).agility, FLEE_DIFFICULTY);
    if (check.success) {
      lines.push({ by: 'player', text: say(pack, 'combat.flee', vars, rng) });
      return { character: c, combat: k, lines, outcome: 'fled' };
    }
    lines.push({ by: 'player', text: say(pack, 'combat.fleeFail', vars, rng) });
  }

  if (k.enemy.health <= 0) {
    lines.push({ by: 'player', text: say(pack, 'combat.victory', vars, rng) });
    return { character: c, combat: k, lines, outcome: 'won' };
  }

  // --- enemy's turn ---------------------------------------------------------
  const me = playerProfile(pack, c, k.buffs);
  const roll = rollD20(rng);
  const hit = roll === 20 || (roll !== 1 && roll + k.enemy.hitBonus >= me.defense);
  if (hit) {
    const damage = Math.max(1, k.enemy.attack + rng.int(-1, 1));
    c = { ...c, health: Math.max(0, c.health - damage) };
    lines.push({
      by: 'enemy',
      text: say(pack, 'combat.enemyHit', { ...vars, damage }, rng),
      playerHealth: -damage,
    });
  } else {
    lines.push({ by: 'enemy', text: say(pack, 'combat.enemyMiss', vars, rng) });
  }
  if (c.health <= 0) {
    lines.push({ by: 'enemy', text: say(pack, 'combat.defeat', vars, rng) });
    return { character: c, combat: k, lines, outcome: 'lost' };
  }

  // --- end of round ---------------------------------------------------------
  k.buffs = k.buffs.map((b) => ({ ...b, turns: b.turns - 1 })).filter((b) => b.turns > 0);
  for (const id of Object.keys(k.cooldowns)) {
    const left = (k.cooldowns[id] ?? 0) - 1;
    if (left > 0) k.cooldowns[id] = left;
    else delete k.cooldowns[id];
  }
  k = { ...k, round: k.round + 1 };
  return { character: c, combat: k, lines, outcome: 'ongoing' };
}

/** Items and money dropped by a defeated enemy, rolled from its own loot list. */
export function rollEnemyLoot(
  pack: Pack,
  enemyId: string,
  rng: Rng,
): { items: string[]; currency: number } {
  const enemy = findById(pack.enemies, enemyId);
  if (!enemy) return { items: [], currency: 0 };
  const items = enemy.loot.filter((l) => rng.next() < l.chance).map((l) => l.item);
  const currency = enemy.currency ? rng.int(enemy.currency[0], enemy.currency[1]) : 0;
  return { items, currency };
}
