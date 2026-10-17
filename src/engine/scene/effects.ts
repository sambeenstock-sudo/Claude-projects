/**
 * Applying scene effects. Pure: returns a new state, never mutates.
 * Numbers are clamped: health and power to [0, max], currency to ≥ 0.
 */
import { freshAbilityUses } from '../character/character';
import type { Pack, SceneEffect } from '../pack/schema';
import type { GameState } from './state';

const clamp = (n: number, min: number, max: number) => Math.min(max, Math.max(min, n));

/** What a level brings. */
export const LEVEL_UP = { health: 5, power: 3 } as const;

export function applyEffect(state: GameState, effect: SceneEffect, pack: Pack): GameState {
  const c = state.character;
  if (effect.health !== undefined) {
    return {
      ...state,
      character: { ...c, health: clamp(c.health + effect.health, 0, c.maxHealth) },
    };
  }
  if (effect.power !== undefined) {
    return { ...state, character: { ...c, power: clamp(c.power + effect.power, 0, c.maxPower) } };
  }
  if (effect.currency !== undefined) {
    return { ...state, character: { ...c, currency: Math.max(0, c.currency + effect.currency) } };
  }
  if (effect.addItem !== undefined) {
    const inventory = { ...c.inventory, [effect.addItem]: (c.inventory[effect.addItem] ?? 0) + 1 };
    return { ...state, character: { ...c, inventory } };
  }
  if (effect.removeItem !== undefined) {
    const count = c.inventory[effect.removeItem] ?? 0;
    if (count === 0) return state;
    const inventory = { ...c.inventory };
    if (count === 1) delete inventory[effect.removeItem];
    else inventory[effect.removeItem] = count - 1;
    return { ...state, character: { ...c, inventory } };
  }
  if (effect.setFlag !== undefined) {
    if (state.flags.includes(effect.setFlag)) return state;
    return { ...state, flags: [...state.flags, effect.setFlag].sort() };
  }
  if (effect.clearFlag !== undefined) {
    return { ...state, flags: state.flags.filter((f) => f !== effect.clearFlag) };
  }
  if (effect.rest !== undefined) {
    return {
      ...state,
      character: {
        ...c,
        health: c.maxHealth,
        power: c.maxPower,
        abilityUses: freshAbilityUses(pack, c.abilities),
      },
    };
  }
  if (effect.levelUp !== undefined) {
    const power = c.maxPower > 0 ? LEVEL_UP.power : 0;
    return {
      ...state,
      character: {
        ...c,
        level: c.level + 1,
        maxHealth: c.maxHealth + LEVEL_UP.health,
        health: c.health + LEVEL_UP.health,
        maxPower: c.maxPower + power,
        power: c.power + power,
      },
    };
  }
  throw new Error(`Empty effect: ${JSON.stringify(effect)}`);
}

export function applyEffects(
  state: GameState,
  effects: readonly SceneEffect[],
  pack: Pack,
): GameState {
  return effects.reduce((s, e) => applyEffect(s, e, pack), state);
}
