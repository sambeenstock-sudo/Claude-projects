/**
 * Read-only helpers for asking questions about a validated pack.
 * Shared by character creation, the scene runner and the validator.
 */
import type { Faction, Pack, Role } from './schema';

/** `eras` omitted means "every era". */
export function availableIn(eras: readonly string[] | undefined, era: string): boolean {
  return eras === undefined || eras.includes(era);
}

/** A role with a `factions` list must belong to one of them; other roles may join any or none. */
export function roleAllowsFaction(role: Role, faction: string | null): boolean {
  if (role.factions === undefined) return true;
  return faction !== null && role.factions.includes(faction);
}

/** Roles a character in `era` and `faction` (null = no faction) can take. */
export function roleOptions(pack: Pack, era: string, faction: string | null): Role[] {
  return pack.roles.filter((r) => availableIn(r.eras, era) && roleAllowsFaction(r, faction));
}

/**
 * Faction choices for an era: playable factions present in that era that at least one role
 * can join, plus `null` ("no faction") when some role allows it. Pack order is kept; null is last.
 */
export function factionOptions(pack: Pack, era: string): (Faction | null)[] {
  const options: (Faction | null)[] = pack.factions.filter(
    (f) => f.playable && availableIn(f.eras, era) && roleOptions(pack, era, f.id).length > 0,
  );
  if (roleOptions(pack, era, null).length > 0) options.push(null);
  return options;
}

export function findById<T extends { id: string }>(list: readonly T[], id: string): T | undefined {
  return list.find((x) => x.id === id);
}
