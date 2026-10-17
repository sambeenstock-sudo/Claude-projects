/**
 * Structural checks for a list of scenes, shared by the pack validator (authored scenes) and
 * the campaign verifier (generated scenes). Problems are reported with paths relative to
 * `prefix`, e.g. "scenes[2].choices[0].check.failure.next".
 */
import { placeholdersIn, templateSyntaxErrors } from '../text/template';
import {
  END_SCENE,
  SCENE_PLACEHOLDERS,
  type Choice,
  type Condition,
  type Outcome,
  type Pack,
  type Scene,
  type SceneEffect,
} from '../pack/schema';
import { walkCondition } from './conditions';

export interface SceneProblem {
  path: string;
  message: string;
}

/** Every place a choice can lead, with the path of the field that names it. */
export function choiceTargets(
  choice: Choice,
  path: string,
): { path: string; outcome: Outcome | null; next: string }[] {
  const out: { path: string; outcome: Outcome | null; next: string }[] = [];
  if (choice.next !== undefined)
    out.push({ path: `${path}.next`, outcome: null, next: choice.next });
  if (choice.check) {
    out.push({
      path: `${path}.check.success`,
      outcome: choice.check.success,
      next: choice.check.success.next,
    });
    out.push({
      path: `${path}.check.failure`,
      outcome: choice.check.failure,
      next: choice.check.failure.next,
    });
  }
  if (choice.fight) {
    out.push({ path: `${path}.fight.win`, outcome: choice.fight.win, next: choice.fight.win.next });
    if (choice.fight.flee) {
      out.push({
        path: `${path}.fight.flee`,
        outcome: choice.fight.flee,
        next: choice.fight.flee.next,
      });
    }
  }
  return out;
}

export function sceneProblems(
  pack: Pack,
  scenes: readonly Scene[],
  prefix = 'scenes',
): SceneProblem[] {
  const problems: SceneProblem[] = [];
  const err = (path: string, message: string) => problems.push({ path, message });

  const ids = {
    item: new Set(pack.items.map((i) => i.id)),
    role: new Set(pack.roles.map((r) => r.id)),
    faction: new Set(pack.factions.map((f) => f.id)),
    era: new Set(pack.eras.map((e) => e.id)),
    location: new Set(pack.locations.map((l) => l.id)),
    enemy: new Set(pack.enemies.map((e) => e.id)),
    scene: new Set(scenes.map((s) => s.id)),
  };
  const hasPower = pack.powerResource !== null;

  // Flags set anywhere, including in check and fight outcomes.
  const setFlags = new Set<string>();
  for (const scene of scenes) {
    for (const [j, choice] of scene.choices.entries()) {
      const all = [
        choice.effects,
        ...choiceTargets(choice, `${j}`).map((t) => t.outcome?.effects ?? []),
      ];
      for (const list of all) for (const fx of list) if (fx.setFlag) setFlags.add(fx.setFlag);
    }
  }

  const checkCondition = (cond: Condition, path: string) => {
    for (const { key, value, path: sub } of walkCondition(cond)) {
      const at = `${path}${sub}`;
      const list =
        typeof value === 'string' ? [value] : Array.isArray(value) ? (value as string[]) : [];
      if (key === 'item' || key === 'role' || key === 'faction' || key === 'era') {
        for (const id of list) if (!ids[key].has(id)) err(at, `unknown ${key} "${id}"`);
      }
      if (key === 'flag' && typeof value === 'string' && !setFlags.has(value)) {
        err(at, `flag "${value}" is checked but no choice ever sets it`);
      }
      if (key === 'power' && !hasPower) err(at, 'the pack has no powerResource');
    }
  };

  const checkText = (text: string, path: string, hasLocation: boolean) => {
    for (const problem of templateSyntaxErrors(text)) err(path, problem);
    for (const name of placeholdersIn(text)) {
      if (!(SCENE_PLACEHOLDERS as readonly string[]).includes(name)) {
        err(
          path,
          `unknown placeholder "{${name}}"; allowed: ${SCENE_PLACEHOLDERS.map((a) => `{${a}}`).join(' ')}`,
        );
      } else if (name === 'location' && !hasLocation) {
        err(path, '{location} needs the scene to have a location');
      } else if (name === 'power' && !hasPower) {
        err(path, '{power} needs the pack to define a powerResource');
      }
    }
  };

  const checkEffects = (effects: readonly SceneEffect[], path: string) => {
    effects.forEach((fx, k) => {
      const id = fx.addItem ?? fx.removeItem;
      if (id !== undefined && !ids.item.has(id)) err(`${path}[${k}]`, `unknown item "${id}"`);
      if (fx.clearFlag !== undefined && !setFlags.has(fx.clearFlag)) {
        err(`${path}[${k}]`, `flag "${fx.clearFlag}" is cleared but no choice ever sets it`);
      }
      if (fx.power !== undefined && !hasPower)
        err(`${path}[${k}]`, 'the pack has no powerResource');
    });
  };

  if (!scenes.some((s) => s.opening)) err(prefix, 'at least one scene needs opening: true');
  if (ids.scene.has(END_SCENE)) err(prefix, `"${END_SCENE}" is reserved and cannot be a scene id`);

  const seen = new Map<string, number>();
  scenes.forEach((scene, i) => {
    const p = `${prefix}[${i}]`;
    const first = seen.get(scene.id);
    if (first !== undefined)
      err(`${p}.id`, `duplicate id "${scene.id}" (first used at ${prefix}[${first}])`);
    else seen.set(scene.id, i);

    const hasLocation = scene.location !== undefined;
    if (scene.location !== undefined && !ids.location.has(scene.location)) {
      err(`${p}.location`, `unknown location "${scene.location}"`);
    }
    if (scene.when) {
      if (!scene.opening) err(`${p}.when`, 'only opening scenes can have "when"');
      checkCondition(scene.when, `${p}.when`);
      for (const { key, path: sub } of walkCondition(scene.when)) {
        if (!['era', 'role', 'faction'].includes(key)) {
          err(`${p}.when${sub}`, 'opening conditions may only use era, role and faction');
        }
      }
    }
    scene.text.forEach((para, j) => {
      if (typeof para === 'string') checkText(para, `${p}.text[${j}]`, hasLocation);
      else {
        checkText(para.text, `${p}.text[${j}].text`, hasLocation);
        checkCondition(para.when, `${p}.text[${j}].when`);
      }
    });
    if (scene.choices.every((c) => c.when !== undefined)) {
      err(
        `${p}.choices`,
        'needs at least one choice without "when", so players can never get stuck',
      );
    }

    scene.choices.forEach((choice, j) => {
      const c = `${p}.choices[${j}]`;
      checkText(choice.text, `${c}.text`, hasLocation);
      if (choice.result) checkText(choice.result, `${c}.result`, hasLocation);
      if (choice.when) checkCondition(choice.when, `${c}.when`);
      checkEffects(choice.effects, `${c}.effects`);

      const kinds = [choice.next, choice.check, choice.fight].filter((x) => x !== undefined).length;
      if (kinds !== 1) err(c, 'a choice needs exactly one of "next", "check" or "fight"');

      if (choice.fight) {
        const f = choice.fight;
        if (!ids.enemy.has(f.enemy)) err(`${c}.fight.enemy`, `unknown enemy "${f.enemy}"`);
        if (f.canFlee && !f.flee)
          err(`${c}.fight`, 'canFlee is true, so "flee" (where fleeing leads) is required');
        if (!f.canFlee && f.flee) err(`${c}.fight.flee`, 'not allowed when canFlee is false');
      }

      for (const target of choiceTargets(choice, c)) {
        if (target.next !== END_SCENE && !ids.scene.has(target.next)) {
          const at = target.outcome ? `${target.path}.next` : target.path;
          err(at, `unknown scene "${target.next}" (use "${END_SCENE}" to finish)`);
        }
        if (target.outcome) {
          checkEffects(target.outcome.effects, `${target.path}.effects`);
          if (target.outcome.result)
            checkText(target.outcome.result, `${target.path}.result`, hasLocation);
        }
      }
    });
  });

  // Reachability from the opening scenes, through every kind of outcome.
  const byId = new Map(scenes.map((s) => [s.id, s]));
  const reached = new Set(scenes.filter((s) => s.opening).map((s) => s.id));
  const queue = [...reached];
  while (queue.length > 0) {
    const scene = byId.get(queue.shift() as string);
    for (const choice of scene?.choices ?? []) {
      for (const { next } of choiceTargets(choice, '')) {
        if (byId.has(next) && !reached.has(next)) {
          reached.add(next);
          queue.push(next);
        }
      }
    }
  }
  scenes.forEach((scene, i) => {
    if (!reached.has(scene.id))
      err(`${prefix}[${i}]`, `"${scene.id}" cannot be reached from any opening scene`);
  });

  return problems;
}
