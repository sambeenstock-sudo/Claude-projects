/**
 * Character creation: era → faction → role → point-buy → a ready-to-play Character.
 */
import { availableIn, findById, roleAllowsFaction, roleOptions } from '../pack/query';
import type { Pack, Role } from '../pack/schema';
import type { Rng } from '../rng';
import { allocationErrors, finalStats, POINT_BUY, type StatBlock } from './pointBuy';

export interface CharacterDraft {
  name: string;
  era: string;
  /** null = no faction. */
  faction: string | null;
  role: string;
  /** Point-buy values before role bonuses. */
  allocation: StatBlock;
}

export interface Character {
  name: string;
  era: string;
  faction: string | null;
  role: string;
  /** Final stats, role bonuses included. */
  stats: StatBlock;
  maxHealth: number;
  health: number;
  /** 0 for roles that don't use power. */
  maxPower: number;
  power: number;
  currency: number;
  /** Item id → count. */
  inventory: Record<string, number>;
  abilities: string[];
}

export const MAX_NAME_LENGTH = 40;

/** Might adds 2 health per point above the base value (and removes 2 per point below). */
export function deriveMaxHealth(role: Role, stats: StatBlock): number {
  return Math.max(1, role.health + 2 * (stats.might - POINT_BUY.base));
}

/** Wits adds 2 power per point above the base value, for roles that use power. */
export function deriveMaxPower(role: Role, stats: StatBlock): number {
  if (!role.usesPower || role.power === undefined) return 0;
  return Math.max(1, role.power + 2 * (stats.wits - POINT_BUY.base));
}

export type CreateResult = { ok: true; character: Character } | { ok: false; errors: string[] };

export function createCharacter(pack: Pack, draft: CharacterDraft): CreateResult {
  const errors: string[] = [];
  const name = draft.name.trim();
  if (name.length === 0) errors.push('enter a name');
  if (name.length > MAX_NAME_LENGTH)
    errors.push(`names can be at most ${MAX_NAME_LENGTH} characters`);

  const era = findById(pack.eras, draft.era);
  if (!era) errors.push(`unknown era "${draft.era}"`);

  if (draft.faction !== null) {
    const faction = findById(pack.factions, draft.faction);
    if (!faction) errors.push(`unknown faction "${draft.faction}"`);
    else if (!faction.playable) errors.push(`${faction.name} cannot be joined`);
    else if (era && !availableIn(faction.eras, era.id))
      errors.push(`${faction.name} does not exist in ${era.name}`);
  }

  const role = findById(pack.roles, draft.role);
  if (!role) errors.push(`unknown role "${draft.role}"`);
  else {
    if (era && !roleOptions(pack, era.id, draft.faction).some((r) => r.id === role.id)) {
      errors.push(
        !availableIn(role.eras, era.id)
          ? `${role.name} is not playable in ${era.name}`
          : !roleAllowsFaction(role, draft.faction)
            ? `${role.name} cannot be played ${draft.faction === null ? 'without a faction' : 'in that faction'}`
            : `${role.name} is not available`,
      );
    }
  }

  errors.push(...allocationErrors(draft.allocation));
  if (errors.length > 0 || !role) return { ok: false, errors };

  const stats = finalStats(draft.allocation, role);
  const inventory: Record<string, number> = {};
  for (const item of role.startingItems) inventory[item] = (inventory[item] ?? 0) + 1;
  const maxHealth = deriveMaxHealth(role, stats);
  const maxPower = deriveMaxPower(role, stats);

  return {
    ok: true,
    character: {
      name,
      era: draft.era,
      faction: draft.faction,
      role: role.id,
      stats,
      maxHealth,
      health: maxHealth,
      maxPower,
      power: maxPower,
      currency: role.startingCurrency,
      inventory,
      abilities: [...role.abilities],
    },
  };
}

/** A name from the role's name list: given name, plus family name or epithet when available. */
export function suggestName(pack: Pack, role: Role, rng: Rng): string {
  const list = pack.names[role.nameList];
  if (!list) return '';
  const given = rng.pick(list.given);
  const extras: string[] = [];
  if (list.family) extras.push(rng.pick(list.family));
  if (list.epithets) extras.push(rng.pick(list.epithets));
  return extras.length === 0 ? given : `${given} ${rng.pick(extras)}`;
}
