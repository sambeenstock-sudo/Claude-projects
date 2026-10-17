import { describe, expect, it } from 'vitest';
import type { SceneEffect } from '../pack/schema';
import * as fx from './effects';
import type { GameState } from './state';
import { mage, makeState, pack } from './testHelpers';

const applyEffect = (s: GameState, e: SceneEffect) => fx.applyEffect(s, e, pack);
const applyEffects = (s: GameState, e: SceneEffect[]) => fx.applyEffects(s, e, pack);

describe('applyEffect', () => {
  it('changes health and clamps it to [0, max]', () => {
    const state = makeState();
    const max = state.character.maxHealth;
    expect(applyEffect(state, { health: -5 }).character.health).toBe(max - 5);
    expect(applyEffect(state, { health: 50 }).character.health).toBe(max);
    expect(applyEffect(state, { health: -999 }).character.health).toBe(0);
  });

  it('changes power and clamps it to [0, max]', () => {
    const state = makeState(mage());
    const max = state.character.maxPower;
    expect(applyEffect(state, { power: -4 }).character.power).toBe(max - 4);
    expect(applyEffect(state, { power: 4 }).character.power).toBe(max);
    expect(applyEffect(state, { power: -999 }).character.power).toBe(0);
  });

  it('changes currency and never goes negative', () => {
    const state = makeState(); // 10 coins
    expect(applyEffect(state, { currency: 15 }).character.currency).toBe(25);
    expect(applyEffect(state, { currency: -4 }).character.currency).toBe(6);
    expect(applyEffect(state, { currency: -40 }).character.currency).toBe(0);
  });

  it('adds and removes items, stacking counts', () => {
    const state = makeState(); // sword 1, potion 2
    expect(applyEffect(state, { addItem: 'potion' }).character.inventory.potion).toBe(3);
    expect(applyEffect(state, { addItem: 'shield' }).character.inventory.shield).toBe(1);
    expect(applyEffect(state, { removeItem: 'potion' }).character.inventory.potion).toBe(1);
    expect(applyEffect(state, { removeItem: 'sword' }).character.inventory).not.toHaveProperty(
      'sword',
    );
    expect(applyEffect(state, { removeItem: 'shield' })).toBe(state); // nothing to remove
  });

  it('sets and clears flags without duplicates', () => {
    const state = makeState(undefined, ['b']);
    const set = applyEffect(state, { setFlag: 'a' });
    expect(set.flags).toEqual(['a', 'b']);
    expect(applyEffect(set, { setFlag: 'a' })).toBe(set);
    expect(applyEffect(set, { clearFlag: 'b' }).flags).toEqual(['a']);
  });

  it('never mutates the input state', () => {
    const state = makeState();
    const before = structuredClone(state);
    applyEffects(state, [
      { health: -3 },
      { addItem: 'shield' },
      { removeItem: 'potion' },
      { setFlag: 'x' },
      { currency: 5 },
    ]);
    expect(state).toEqual(before);
  });

  it('applies a list of effects in order', () => {
    const out = applyEffects(makeState(), [
      { currency: -10 },
      { currency: 3 },
      { addItem: 'tonic' },
    ]);
    expect(out.character.currency).toBe(3);
    expect(out.character.inventory.tonic).toBe(1);
  });

  it('rests fully: health, power and ability uses', () => {
    const tired = applyEffects(makeState(mage()), [{ health: -10 }, { power: -10 }]);
    const used = { ...tired, character: { ...tired.character, abilityUses: { 'second-wind': 0 } } };
    const rested = applyEffect(used, { rest: true }).character;
    expect(rested.health).toBe(rested.maxHealth);
    expect(rested.power).toBe(rested.maxPower);
    expect(rested.abilityUses).toEqual({ 'second-wind': 1 });
  });

  it('levels up: +5 max health, +3 max power for power users only', () => {
    const m = applyEffect(makeState(mage()), { levelUp: true }).character;
    expect(m.level).toBe(2);
    expect(m.maxHealth).toBe(mage().maxHealth + fx.LEVEL_UP.health);
    expect(m.maxPower).toBe(mage().maxPower + fx.LEVEL_UP.power);
    const s = applyEffect(makeState(), { levelUp: true }).character;
    expect(s.maxPower).toBe(0);
  });

  it('throws on an empty effect', () => {
    expect(() => applyEffect(makeState(), {})).toThrow();
  });
});
