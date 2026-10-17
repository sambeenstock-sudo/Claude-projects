/**
 * The scene runner: start an adventure, show the current scene, take choices, run skill checks
 * and fights. Works the same for a pack's own scenes and for a generated campaign.
 */
import type { Character } from '../character/character';
import {
  abilityAvailability,
  resolveRound,
  rollEnemyLoot,
  startCombat,
  usableItems,
  type CombatAction,
} from '../combat/combat';
import { chanceToSucceed, formatModifier, skillCheck, statModifier } from '../dice';
import { findById } from '../pack/query';
import {
  END_SCENE,
  type Choice,
  type Outcome,
  type Pack,
  type Scene,
  type Stat,
} from '../pack/schema';
import type { Campaign } from '../quest/campaign';
import { createRng, fromState } from '../rng';
import { resolveTerms } from '../terms';
import { say } from '../text/say';
import { renderTemplate, type TemplateVars } from '../text/template';
import { evaluate, unmetReasons, type ConditionContext } from './conditions';
import { applyEffects } from './effects';
import type { GameState, LogEntry, LogLine } from './state';

export function contextOf(state: Pick<GameState, 'character' | 'flags'>): ConditionContext {
  return { character: state.character, flags: new Set(state.flags) };
}

/** The scenes this run is playing: the campaign's, or the pack's own. */
export function scenesOf(pack: Pack, state: Pick<GameState, 'campaign'>): readonly Scene[] {
  return state.campaign?.scenes ?? pack.scenes;
}

/** Opening scenes whose `when` matches this character, in order. */
export function openingScenesFor(
  pack: Pack,
  character: Character,
  scenes: readonly Scene[] = pack.scenes,
): Scene[] {
  const ctx: ConditionContext = { character, flags: new Set() };
  return scenes.filter((s) => s.opening && (s.when === undefined || evaluate(s.when, ctx)));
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
  return {
    sceneId: scene.id,
    title: scene.title,
    paragraphs: renderScene(pack, state, scene),
    lines: [],
  };
}

/** Start the pack's own adventure, or a generated `campaign`. */
export function startGame(
  pack: Pack,
  character: Character,
  seed: number,
  campaign?: Campaign,
): GameState {
  const rng = createRng(seed);
  const openings = openingScenesFor(pack, character, campaign?.scenes ?? pack.scenes);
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
    combat: null,
    ...(campaign ? { campaign } : {}),
  };
}

export function currentScene(pack: Pack, state: GameState): Scene {
  const scene = findById(scenesOf(pack, state), state.sceneId);
  if (!scene) throw new Error(`Unknown scene "${state.sceneId}"`);
  return scene;
}

// ---------------------------------------------------------------------------
// Choices
// ---------------------------------------------------------------------------

export interface ChoiceView {
  /** Index into the scene's `choices`; pass this to `choose`. */
  index: number;
  text: string;
  available: boolean;
  /** Why it is locked, in the universe's terms. Empty when available. */
  reasons: string[];
  /** For skill checks: what is rolled and the chance of success. */
  check?: { stat: Stat; statName: string; difficulty: number; chance: number };
  /** For fights: who you will face. */
  fight?: { enemy: string };
}

/** The choices to show for the current scene. Empty while fighting or after the end. */
export function choiceViews(pack: Pack, state: GameState): ChoiceView[] {
  if (state.status !== 'playing' || state.combat) return [];
  const ctx = contextOf(state);
  const scene = currentScene(pack, state);
  const vars = sceneVars(pack, state.character, scene);
  const terms = resolveTerms(pack);
  return scene.choices.flatMap((choice: Choice, index) => {
    const reasons = choice.when ? unmetReasons(choice.when, ctx, pack) : [];
    const available = reasons.length === 0;
    if (!available && choice.hideWhenLocked) return [];
    const view: ChoiceView = { index, text: renderTemplate(choice.text, vars), available, reasons };
    if (choice.check) {
      const { stat, difficulty } = choice.check;
      view.check = {
        stat,
        statName: terms.stats[stat].name,
        difficulty,
        chance: chanceToSucceed(statModifier(state.character.stats[stat]), difficulty),
      };
    }
    if (choice.fight) {
      view.fight = {
        enemy: choice.fight.name ?? findById(pack.enemies, choice.fight.enemy)?.name ?? '',
      };
    }
    return [view];
  });
}

/** Append lines to the current (last) log entry. */
function withLines(state: GameState, lines: LogLine[], choice?: string): GameState {
  if (lines.length === 0 && choice === undefined) return state;
  const log = [...state.log];
  const last = log[log.length - 1] as LogEntry;
  log[log.length - 1] = {
    ...last,
    ...(choice !== undefined ? { choice } : {}),
    lines: [...last.lines, ...lines],
  };
  return { ...state, log };
}

/** Move to `next` (or finish), after checking the character is still standing. */
function goTo(pack: Pack, state: GameState, next: string): GameState {
  if (state.character.health <= 0) return { ...state, status: 'defeated', combat: null };
  if (next === END_SCENE) return { ...state, status: 'ended', combat: null };
  const target = findById(scenesOf(pack, state), next);
  if (!target) throw new Error(`Unknown scene "${next}"`);
  return {
    ...state,
    sceneId: target.id,
    combat: null,
    log: [...state.log, entryFor(pack, state, target)],
  };
}

/** Apply an outcome's effects and text, then follow it. */
function followOutcome(pack: Pack, state: GameState, scene: Scene, outcome: Outcome): GameState {
  let next = applyEffects(state, outcome.effects, pack);
  if (outcome.result) {
    next = withLines(next, [
      {
        kind: 'note',
        text: renderTemplate(outcome.result, sceneVars(pack, next.character, scene)),
      },
    ]);
  }
  return goTo(pack, next, outcome.next);
}

/** Take choice `index` in the current scene. Throws if the game is over, a fight is on, or the choice is locked. */
export function choose(pack: Pack, state: GameState, index: number): GameState {
  if (state.status !== 'playing') throw new Error('The adventure is over');
  if (state.combat) throw new Error('Finish the fight first');
  const scene = currentScene(pack, state);
  const choice = scene.choices[index];
  if (!choice) throw new Error(`Scene "${scene.id}" has no choice ${index}`);
  if (choice.when && !evaluate(choice.when, contextOf(state))) {
    throw new Error(`Choice ${index} in "${scene.id}" is locked`);
  }

  const choiceText = renderTemplate(choice.text, sceneVars(pack, state.character, scene));
  let next = withLines(applyEffects(state, choice.effects, pack), [], choiceText);
  if (choice.result) {
    next = withLines(next, [
      { kind: 'note', text: renderTemplate(choice.result, sceneVars(pack, next.character, scene)) },
    ]);
  }
  if (next.character.health <= 0) return { ...next, status: 'defeated' };

  if (choice.check) {
    const rng = fromState(next.rng);
    const { stat, difficulty } = choice.check;
    const result = skillCheck(rng, next.character.stats[stat], difficulty);
    const vars = {
      player: next.character.name,
      stat: resolveTerms(pack).stats[stat].name,
      roll: result.roll,
      modifier: formatModifier(result.modifier),
      total: result.total,
      difficulty,
    };
    const text = say(pack, result.success ? 'check.success' : 'check.failure', vars, rng);
    next = withLines({ ...next, rng: rng.getState() }, [{ kind: 'check', stat, ...result, text }]);
    return followOutcome(
      pack,
      next,
      scene,
      result.success ? choice.check.success : choice.check.failure,
    );
  }

  if (choice.fight) {
    const rng = fromState(next.rng);
    const combat = startCombat(pack, choice.fight, scene.location);
    const location = scene.location ? (findById(pack.locations, scene.location)?.name ?? '') : '';
    const text = say(
      pack,
      'combat.start',
      { player: next.character.name, enemy: combat.enemy.name, location },
      rng,
    );
    return withLines({ ...next, rng: rng.getState(), combat }, [
      { kind: 'combat', by: 'enemy', text },
    ]);
  }

  return goTo(pack, next, choice.next as string);
}

// ---------------------------------------------------------------------------
// Combat
// ---------------------------------------------------------------------------

export interface CombatOption {
  action: CombatAction;
  label: string;
  detail?: string;
  available: boolean;
  reason?: string;
}

/** Everything the player can do this round, including what is unavailable and why. */
export function combatOptions(pack: Pack, state: GameState): CombatOption[] {
  const combat = state.combat;
  if (!combat || state.status !== 'playing') return [];
  const c = state.character;
  const terms = resolveTerms(pack);
  const options: CombatOption[] = [
    { action: { type: 'attack' }, label: 'Attack', available: true },
  ];
  for (const id of c.abilities) {
    const ability = findById(pack.abilities, id);
    if (!ability) continue;
    const can = abilityAvailability(pack, c, combat, ability);
    const cost =
      ability.cost > 0
        ? `${ability.cost} ${terms.power?.short ?? ''}`.trim()
        : `${c.abilityUses[id] ?? 0}/${ability.uses ?? 0} left`;
    options.push({
      action: { type: 'ability', id },
      label: ability.name,
      detail: ability.cooldown > 0 ? `${cost}, cooldown ${ability.cooldown}` : cost,
      available: can.ok,
      ...(can.reason ? { reason: can.reason } : {}),
    });
  }
  for (const item of usableItems(pack, c)) {
    options.push({
      action: { type: 'item', id: item.id },
      label: item.name,
      detail: `×${c.inventory[item.id]}`,
      available: true,
    });
  }
  if (combat.canFlee) options.push({ action: { type: 'flee' }, label: 'Flee', available: true });
  return options;
}

/** Take one combat action. When the fight ends, loot is collected and the story moves on. */
export function combatAction(pack: Pack, state: GameState, action: CombatAction): GameState {
  if (state.status !== 'playing' || !state.combat) throw new Error('There is no fight to act in');
  const rng = fromState(state.rng);
  const round = resolveRound(pack, state.character, state.combat, action, rng);
  let next: GameState = withLines(
    { ...state, character: round.character, combat: round.combat },
    round.lines.map((l) => ({ kind: 'combat' as const, ...l })),
  );
  const scene = currentScene(pack, state);

  if (round.outcome === 'lost')
    return { ...next, rng: rng.getState(), status: 'defeated', combat: null };

  if (round.outcome === 'won') {
    const loot = rollEnemyLoot(pack, round.combat.enemy.enemyId, rng);
    const effects = [
      ...loot.items.map((item) => ({ addItem: item })),
      ...(loot.currency > 0 ? [{ currency: loot.currency }] : []),
    ];
    const lines: LogLine[] = [
      ...loot.items.map((id) => ({
        kind: 'note' as const,
        text: say(
          pack,
          'loot.item',
          { player: state.character.name, item: findById(pack.items, id)?.name ?? id },
          rng,
        ),
      })),
      ...(loot.currency > 0
        ? [
            {
              kind: 'note' as const,
              text: say(
                pack,
                'loot.currency',
                {
                  player: state.character.name,
                  amount: loot.currency,
                  currency: pack.currency.plural,
                },
                rng,
              ),
            },
          ]
        : []),
    ];
    next = withLines(
      applyEffects({ ...next, rng: rng.getState(), combat: null }, effects, pack),
      lines,
    );
    return followOutcome(pack, next, scene, round.combat.win);
  }

  if (round.outcome === 'fled') {
    const flee = round.combat.flee;
    if (!flee) throw new Error('This fight has nowhere to flee to');
    return followOutcome(pack, { ...next, rng: rng.getState(), combat: null }, scene, flee);
  }

  return { ...next, rng: rng.getState() };
}
