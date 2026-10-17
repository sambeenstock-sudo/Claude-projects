/**
 * Point-buy for the four stats. Every stat starts at BASE; raising a stat costs 1 point per
 * step up to 5 and 2 points per step above that; lowering below BASE refunds 1 per step.
 * Role bonuses are added afterwards (see finalStats).
 */
import { STATS, type Role, type Stat } from '../pack/schema';

export const POINT_BUY = {
  base: 3,
  min: 1,
  max: 7,
  budget: 6,
  /** Highest value a stat can reach after role bonuses. */
  cap: 10,
} as const;

export type StatBlock = Record<Stat, number>;

export function baseAllocation(): StatBlock {
  return {
    might: POINT_BUY.base,
    agility: POINT_BUY.base,
    wits: POINT_BUY.base,
    presence: POINT_BUY.base,
  };
}

/** Cost of raising a stat from `from` to `from + 1`. */
export function stepCost(from: number): number {
  return from >= 5 ? 2 : 1;
}

/** Total cost of one stat at `value`, relative to BASE (negative below BASE). */
export function costOf(value: number): number {
  let cost = 0;
  for (let v = POINT_BUY.base; v < value; v++) cost += stepCost(v);
  for (let v = value; v < POINT_BUY.base; v++) cost -= 1;
  return cost;
}

export function pointsSpent(alloc: StatBlock): number {
  return STATS.reduce((sum, s) => sum + costOf(alloc[s]), 0);
}

export function pointsLeft(alloc: StatBlock): number {
  return POINT_BUY.budget - pointsSpent(alloc);
}

export function canRaise(alloc: StatBlock, stat: Stat): boolean {
  return alloc[stat] < POINT_BUY.max && pointsLeft(alloc) >= stepCost(alloc[stat]);
}

export function canLower(alloc: StatBlock, stat: Stat): boolean {
  return alloc[stat] > POINT_BUY.min;
}

export function raise(alloc: StatBlock, stat: Stat): StatBlock {
  return canRaise(alloc, stat) ? { ...alloc, [stat]: alloc[stat] + 1 } : alloc;
}

export function lower(alloc: StatBlock, stat: Stat): StatBlock {
  return canLower(alloc, stat) ? { ...alloc, [stat]: alloc[stat] - 1 } : alloc;
}

export function allocationErrors(alloc: StatBlock): string[] {
  const errors: string[] = [];
  for (const stat of STATS) {
    const v = alloc[stat];
    if (!Number.isInteger(v) || v < POINT_BUY.min || v > POINT_BUY.max) {
      errors.push(`${stat} must be a whole number from ${POINT_BUY.min} to ${POINT_BUY.max}`);
    }
  }
  if (errors.length === 0 && pointsLeft(alloc) < 0) {
    errors.push(`spent ${pointsSpent(alloc)} points but only ${POINT_BUY.budget} are available`);
  }
  return errors;
}

/** Bought values plus role bonuses, capped. */
export function finalStats(alloc: StatBlock, role: Role): StatBlock {
  const out = { ...alloc };
  for (const stat of STATS)
    out[stat] = Math.min(POINT_BUY.cap, alloc[stat] + (role.statBonuses[stat] ?? 0));
  return out;
}

/**
 * A sensible default build: spend points on the role's bonus stats first (largest bonus
 * first), bringing each to 5, then any remaining points go to the remaining stats in order.
 */
export function recommendedAllocation(role: Role): StatBlock {
  const priority = [...STATS].sort(
    (a, b) => (role.statBonuses[b] ?? 0) - (role.statBonuses[a] ?? 0),
  );
  let alloc = baseAllocation();
  for (;;) {
    const next =
      priority.find((s) => alloc[s] < 5 && canRaise(alloc, s)) ??
      priority.find((s) => canRaise(alloc, s));
    if (!next) return alloc;
    alloc = raise(alloc, next);
  }
}
