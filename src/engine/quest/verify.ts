/**
 * Structural guarantees for a generated campaign. Together with the seeded auto-play test
 * these are what "every generated quest is completable" means:
 *
 * - the scenes pass the same checks as hand-written scenes (references, placeholders, an
 *   unlocked choice in every scene, everything reachable);
 * - the scene graph has no cycles and every path reaches the end;
 * - failed skill checks never block progress: both outcomes lead onward;
 * - every quest has 2–3 complications and an inescapable boss fight, and the last quest's
 *   boss is the campaign's final confrontation, drawn from the strongest bosses.
 */
import type { Character } from '../character/character';
import { availableIn, findById } from '../pack/query';
import { END_SCENE, GOAL_TYPES, type Pack } from '../pack/schema';
import { choiceTargets, sceneProblems } from '../scene/verify';
import type { Campaign } from './campaign';

export function verifyCampaign(pack: Pack, campaign: Campaign, character: Character): string[] {
  const problems = sceneProblems(pack, campaign.scenes, 'campaign').map(
    (p) => `${p.path}: ${p.message}`,
  );
  const byId = new Map(campaign.scenes.map((s) => [s.id, s]));

  const openings = campaign.scenes.filter((s) => s.opening);
  if (openings.length !== 1)
    problems.push(`expected exactly one opening scene, found ${openings.length}`);

  // No cycles, and every scene can reach the end.
  const state = new Map<string, 'visiting' | 'done'>();
  const reachesEnd = new Map<string, boolean>();
  const visit = (id: string): boolean => {
    if (id === END_SCENE) return true;
    const mark = state.get(id);
    if (mark === 'visiting') {
      problems.push(`scene "${id}" is part of a loop`);
      return false;
    }
    if (mark === 'done') return reachesEnd.get(id) ?? false;
    state.set(id, 'visiting');
    const scene = byId.get(id);
    let ok = false;
    for (const choice of scene?.choices ?? []) {
      for (const t of choiceTargets(choice, '')) ok = visit(t.next) || ok;
    }
    state.set(id, 'done');
    reachesEnd.set(id, ok);
    if (!ok) problems.push(`scene "${id}" cannot reach the end`);
    return ok;
  };
  for (const s of openings) visit(s.id);

  // Every outcome of every choice in a scene leads to a scene that still reaches the end.
  for (const scene of campaign.scenes) {
    for (const choice of scene.choices) {
      if (choice.check && choice.check.failure.next !== choice.check.success.next) {
        problems.push(`scene "${scene.id}": a failed check must lead onward, like a success`);
      }
      if (choice.fight) {
        const enemy = findById(pack.enemies, choice.fight.enemy);
        if (!enemy) problems.push(`scene "${scene.id}": unknown enemy "${choice.fight.enemy}"`);
        else if (!availableIn(enemy.eras, character.era)) {
          problems.push(
            `scene "${scene.id}": ${enemy.name} does not exist in era "${character.era}"`,
          );
        }
      }
    }
  }

  // Quest structure.
  if (campaign.quests.length === 0) problems.push('a campaign needs at least one quest');
  campaign.quests.forEach((q, i) => {
    const label = `quest ${i + 1}`;
    if (!GOAL_TYPES.includes(q.goal)) problems.push(`${label}: unknown goal "${q.goal}"`);
    if (q.complications.length < 2 || q.complications.length > 3) {
      problems.push(`${label}: needs 2–3 complications, has ${q.complications.length}`);
    }
    if (q.final !== (i === campaign.quests.length - 1))
      problems.push(`${label}: only the last quest is final`);
    const bossScene = q.sceneIds.map((id) => byId.get(id)).find((s) => s?.id.endsWith('-boss'));
    const bossFight = bossScene?.choices.find((c) => c.fight)?.fight;
    if (!bossFight) problems.push(`${label}: has no boss fight`);
    else if (bossFight.canFlee) problems.push(`${label}: the boss fight must not allow fleeing`);
    if (bossFight && !pack.quests.bosses.includes(bossFight.enemy)) {
      problems.push(`${label}: boss "${bossFight.enemy}" is not listed in quests.bosses`);
    }
    if (q.final && bossFight) {
      const tiers = pack.quests.bosses
        .map((id) => findById(pack.enemies, id))
        .filter((e) => e && availableIn(e.eras, character.era))
        .map((e) => e?.tier ?? 0);
      const boss = findById(pack.enemies, bossFight.enemy);
      if (boss && boss.tier < Math.max(...tiers))
        problems.push(`${label}: the final boss must be one of the strongest`);
    }
  });

  return problems;
}
