/**
 * Dice and skill checks. A check is d20 + stat modifier against a difficulty; a natural 20
 * always succeeds and a natural 1 always fails.
 */
import type { Rng } from './rng';

/** Difficulty guide for content authors and the quest generator. */
export const DIFFICULTY = { easy: 8, moderate: 12, hard: 15, heroic: 18 } as const;

/** Stats start at 3, so the modifier is the distance from that baseline (-2 … +7). */
export function statModifier(value: number): number {
  return value - 3;
}

export function rollD20(rng: Rng): number {
  return rng.int(1, 20);
}

export interface CheckResult {
  roll: number;
  modifier: number;
  total: number;
  difficulty: number;
  success: boolean;
}

export function skillCheck(rng: Rng, statValue: number, difficulty: number): CheckResult {
  const roll = rollD20(rng);
  const modifier = statModifier(statValue);
  const total = roll + modifier;
  const success = roll === 20 || (roll !== 1 && total >= difficulty);
  return { roll, modifier, total, difficulty, success };
}

/** Chance that d20 + modifier ≥ target, with natural 1 and 20 rules (0.05 … 0.95). */
export function chanceToSucceed(modifier: number, target: number): number {
  const needed = target - modifier; // the d20 roll needed
  const p = (21 - needed) / 20;
  return Math.min(0.95, Math.max(0.05, p));
}

/** "+3" / "−1" for display. */
export function formatModifier(modifier: number): string {
  return modifier >= 0 ? `+${modifier}` : `−${Math.abs(modifier)}`;
}
