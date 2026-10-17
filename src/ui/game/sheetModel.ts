/**
 * Turns a character into display-ready rows for the character sheet, in the universe's own
 * words. Pure, so it can be tested without React.
 */
import type { Character } from '../../engine/character/character';
import { findById } from '../../engine/pack/query';
import { STATS, type Ability, type Pack, type Stat } from '../../engine/pack/schema';
import { formatCurrency, resolveTerms, type Terms } from '../../engine/terms';

export interface SheetModel {
  terms: Terms;
  name: string;
  role: string;
  faction: string;
  era: string;
  level: string;
  health: { label: string; value: number; max: number };
  /** null for characters without a power pool. */
  power: { label: string; short: string; value: number; max: number } | null;
  money: string;
  stats: { id: Stat; name: string; description: string; value: number }[];
  abilities: { id: string; name: string; description: string; cost: string }[];
  inventory: { id: string; name: string; description: string; count: number; type: string }[];
}

export function abilityCost(ability: Ability, terms: Terms): string {
  if (ability.cost > 0) return `${ability.cost} ${terms.power?.points ?? 'power'}`;
  const uses = ability.uses ?? 1;
  return `${uses} ${uses === 1 ? 'use' : 'uses'} per rest`;
}

export function sheetModel(pack: Pack, c: Character): SheetModel {
  const terms = resolveTerms(pack);
  const faction = c.faction === null ? undefined : findById(pack.factions, c.faction);
  return {
    terms,
    name: c.name,
    role: findById(pack.roles, c.role)?.name ?? c.role,
    faction: faction?.name ?? 'No faction',
    era: findById(pack.eras, c.era)?.name ?? c.era,
    level: `${terms.level} ${c.level}`,
    health: { label: terms.health, value: c.health, max: c.maxHealth },
    power:
      terms.power && c.maxPower > 0
        ? { label: terms.power.points, short: terms.power.short, value: c.power, max: c.maxPower }
        : null,
    money: formatCurrency(terms, c.currency),
    stats: STATS.map((id) => ({ id, ...terms.stats[id], value: c.stats[id] })),
    abilities: c.abilities.flatMap((id) => {
      const a = findById(pack.abilities, id);
      return a
        ? [{ id, name: a.name, description: a.description, cost: abilityCost(a, terms) }]
        : [];
    }),
    inventory: Object.entries(c.inventory).flatMap(([id, count]) => {
      const item = findById(pack.items, id);
      return item
        ? [{ id, name: item.name, description: item.description, count, type: item.type }]
        : [];
    }),
  };
}
