/**
 * The scene runner: start an adventure, show the current scene, take choices.
 */
import type { Character } from '../character/character';
import { findById } from '../pack/query';
import { END_SCENE, type Choice, type Pack, type Scene } from '../pack/schema';
import { createRng } from '../rng';
import { renderTemplate, type TemplateVars } from '../text/template';
import { evaluate, unmetReasons, type ConditionContext } from './conditions';
import { applyEffects } from './effects';
import type { GameState, LogEntry } from './state';

export function contextOf(state: Pick<GameState, 'character' | 'flags'>): ConditionContext {
  return { character: state.character, flags: new Set(state.flags) };
}

/** Opening scenes whose `when` matches this character, in pack order. */
export function openingScenesFor(pack: Pack, character: Character): Scene[] {
  const ctx: ConditionContext = { character, flags: new Set() };
  return pack.scenes.filter((s) => s.opening && (s.when === undefined || evaluate(s.when, ctx)));
}

/** Values for {placeholders} in scene text. */
export function sceneVars(pack: Pack, character: Character, scene: Scene): TemplateVars {
  const role = findById(pack.roles, character.role);
  const faction =
    character.faction === null ? undefined : findById(pack.factions, character.faction);
  const location =
    scene.location === undefined ? undefined : findById(pack.locations, scene.location);
  return {
    player: character.name,
    role: role?.name ?? character.role,
    faction: faction?.name ?? 'no faction',
    era: findById(pack.eras, character.era)?.name ?? character.era,
    location: location?.name ?? '',
    currency: pack.currency.plural,
    power: pack.powerResource?.name ?? '',
  };
}

/** The scene's paragraphs whose conditions hold, rendered. */
export function renderScene(
  pack: Pack,
  state: Pick<GameState, 'character' | 'flags'>,
  scene: Scene,
): string[] {
  const ctx = contextOf(state);
  const vars = sceneVars(pack, state.character, scene);
  return scene.text
    .filter((p) => typeof p === 'string' || evaluate(p.when, ctx))
    .map((p) => renderTemplate(typeof p === 'string' ? p : p.text, vars));
}

function entryFor(
  pack: Pack,
  state: Pick<GameState, 'character' | 'flags'>,
  scene: Scene,
): LogEntry {
  return { sceneId: scene.id, title: scene.title, paragraphs: renderScene(pack, state, scene) };
}

export function startGame(pack: Pack, character: Character, seed: number): GameState {
  const rng = createRng(seed);
  const openings = openingScenesFor(pack, character);
  if (openings.length === 0) throw new Error('No opening scene matches this character');
  const scene = rng.pick(openings);
  const base = { character, flags: [] as string[] };
  return {
    packId: pack.id,
    seed,
    rng: rng.getState(),
    ...base,
    sceneId: scene.id,
    status: 'playing',
    log: [entryFor(pack, base, scene)],
  };
}

export function currentScene(pack: Pack, state: GameState): Scene {
  const scene = findById(pack.scenes, state.sceneId);
  if (!scene) throw new Error(`Unknown scene "${state.sceneId}"`);
  return scene;
}

export interface ChoiceView {
  /** Index into the scene's `choices`; pass this to `choose`. */
  index: number;
  text: string;
  available: boolean;
  /** Why it is locked, in the universe's terms. Empty when available. */
  reasons: string[];
}

/** The choices to show for the current scene. Locked choices with `hideWhenLocked` are left out. */
export function choiceViews(pack: Pack, state: GameState): ChoiceView[] {
  if (state.status !== 'playing') return [];
  const ctx = contextOf(state);
  const scene = currentScene(pack, state);
  const vars = sceneVars(pack, state.character, scene);
  return scene.choices.flatMap((choice: Choice, index) => {
    const reasons = choice.when ? unmetReasons(choice.when, ctx, pack) : [];
    const available = reasons.length === 0;
    if (!available && choice.hideWhenLocked) return [];
    return [{ index, text: renderTemplate(choice.text, vars), available, reasons }];
  });
}

/** Take choice `index` in the current scene. Throws if the game is over or the choice is locked. */
export function choose(pack: Pack, state: GameState, index: number): GameState {
  if (state.status !== 'playing') throw new Error('The adventure is over');
  const scene = currentScene(pack, state);
  const choice = scene.choices[index];
  if (!choice) throw new Error(`Scene "${scene.id}" has no choice ${index}`);
  if (choice.when && !evaluate(choice.when, contextOf(state))) {
    throw new Error(`Choice ${index} in "${scene.id}" is locked`);
  }

  const choiceText = renderTemplate(choice.text, sceneVars(pack, state.character, scene));
  let next = applyEffects(state, choice.effects);
  const result = choice.result
    ? renderTemplate(choice.result, sceneVars(pack, next.character, scene))
    : undefined;
  const log = [...next.log];
  log[log.length - 1] = {
    ...(log[log.length - 1] as LogEntry),
    choice: choiceText,
    ...(result ? { result } : {}),
  };
  next = { ...next, log };

  if (next.character.health <= 0) return { ...next, status: 'defeated' };
  if (choice.next === END_SCENE) return { ...next, status: 'ended' };

  const target = findById(pack.scenes, choice.next);
  if (!target) throw new Error(`Unknown scene "${choice.next}"`);
  return { ...next, sceneId: target.id, log: [...next.log, entryFor(pack, next, target)] };
}
