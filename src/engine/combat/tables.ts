/**
 * Weighted random encounters and loot, per location.
 */
import { availableIn, findById } from '../pack/query';
import type { Enemy, Location, Pack } from '../pack/schema';
import type { Rng } from '../rng';

/** Chance of a random encounter when passing through a location: 12% per danger level. */
export function encounterChance(location: Location): number {
  return Math.min(0.6, location.danger * 0.12);
}

/** Enemies that can appear at a location in an era, with their weights. */
export function encounterTable(
  pack: Pack,
  location: Location,
  era: string,
  filter: (enemy: Enemy) => boolean = () => true,
): { enemy: Enemy; weight: number }[] {
  return location.encounters.flatMap(({ enemy: id, weight }) => {
    const enemy = findById(pack.enemies, id);
    return enemy && availableIn(enemy.eras, era) && filter(enemy) ? [{ enemy, weight }] : [];
  });
}

/** Pick an enemy by weight, or undefined if the table is empty. */
export function pickEncounter(
  pack: Pack,
  location: Location,
  era: string,
  rng: Rng,
  filter?: (enemy: Enemy) => boolean,
): Enemy | undefined {
  const table = encounterTable(pack, location, era, filter);
  return table.length > 0 ? rng.weighted(table, (e) => e.weight).enemy : undefined;
}

export type LootDrop = { item: string } | { currency: number };

/** Roll a location's loot table once. Undefined when the table is empty (or holds no item available in the era). */
export function rollLocationLoot(
  pack: Pack,
  location: Location,
  era: string,
  rng: Rng,
): LootDrop | undefined {
  const table = location.loot.filter(
    (entry) => !('item' in entry) || availableIn(findById(pack.items, entry.item)?.eras, era),
  );
  if (table.length === 0) return undefined;
  const entry = rng.weighted(table, (e) => e.weight);
  return 'item' in entry
    ? { item: entry.item }
    : { currency: rng.int(entry.currency[0], entry.currency[1]) };
}

/** Shortest route between two locations over two-way connections, through places that exist in the era. */
export function route(pack: Pack, from: string, to: string, era: string): string[] {
  if (from === to) return [from];
  const open = new Set(pack.locations.filter((l) => availableIn(l.eras, era)).map((l) => l.id));
  const adjacency = new Map<string, string[]>();
  for (const loc of pack.locations) {
    for (const other of loc.connections) {
      if (!open.has(loc.id) || !open.has(other)) continue;
      adjacency.set(loc.id, [...(adjacency.get(loc.id) ?? []), other]);
      adjacency.set(other, [...(adjacency.get(other) ?? []), loc.id]);
    }
  }
  const previous = new Map<string, string>([[from, from]]);
  const queue = [from];
  while (queue.length > 0) {
    const current = queue.shift() as string;
    for (const next of adjacency.get(current) ?? []) {
      if (previous.has(next)) continue;
      previous.set(next, current);
      if (next === to) {
        const path = [to];
        while (path[0] !== from) path.unshift(previous.get(path[0] as string) as string);
        return path;
      }
      queue.push(next);
    }
  }
  return [from, to]; // not connected in this era: travel directly
}
