/**
 * A simple reference player. Used by tests to prove content can be finished, and handy for
 * balancing. It never cheats: it only takes actions the UI would offer.
 *
 * Scenes: pick the available choice most likely to succeed (or a random one, given `explore`).
 * Combat: heal when hurt, use damaging abilities when ready, otherwise attack.
 */
import { findById } from '../pack/query';
import type { Pack } from '../pack/schema';
import type { CombatAction } from '../combat/combat';
import type { Rng } from '../rng';
import { choiceViews, choose, combatAction, combatOptions } from '../scene/runner';
import type { GameState } from '../scene/state';

export interface AutoPlayOptions {
  /** Pick scene choices at random (seeded) instead of the best one. */
  explore?: Rng;
  maxSteps?: number;
}

export const HEAL_BELOW = 0.45;

export function pickChoice(pack: Pack, state: GameState, explore?: Rng): number {
  const options = choiceViews(pack, state).filter((v) => v.available);
  if (options.length === 0) throw new Error(`No available choice in "${state.sceneId}"`);
  if (explore) return explore.pick(options).index;
  const score = (v: (typeof options)[number]) => (v.check ? v.check.chance : v.fight ? 0.5 : 1);
  return options.reduce((best, v) => (score(v) > score(best) ? v : best)).index;
}

export function pickCombatAction(pack: Pack, state: GameState): CombatAction {
  const c = state.character;
  const usable = combatOptions(pack, state).filter((o) => o.available);
  const effectOf = (a: CombatAction) =>
    a.type === 'ability'
      ? findById(pack.abilities, a.id)?.effect
      : a.type === 'item'
        ? findById(pack.items, a.id)?.effect
        : undefined;

  if (c.health <= c.maxHealth * HEAL_BELOW) {
    const heal = usable.find((o) => effectOf(o.action)?.kind === 'heal');
    if (heal) return heal.action;
  }
  const damaging = usable
    .filter((o) => o.action.type === 'ability' && effectOf(o.action)?.kind === 'damage')
    .sort((a, b) => (effectOf(b.action)?.amount ?? 0) - (effectOf(a.action)?.amount ?? 0));
  if (damaging[0]) return damaging[0].action;
  return { type: 'attack' };
}

/** Play until the adventure ends (or `maxSteps` actions). */
export function autoPlay(pack: Pack, start: GameState, options: AutoPlayOptions = {}): GameState {
  let state = start;
  const maxSteps = options.maxSteps ?? 2000;
  for (let step = 0; step < maxSteps && state.status === 'playing'; step++) {
    state = state.combat
      ? combatAction(pack, state, pickCombatAction(pack, state))
      : choose(pack, state, pickChoice(pack, state, options.explore));
  }
  return state;
}
