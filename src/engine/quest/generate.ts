/**
 * The quest generator. Assembles quests from pack pieces — a giver, a goal, a location, 2–3
 * complications, a boss — and chains them into a short campaign that ends in a final
 * confrontation. All prose comes from the pack's templates; the engine only adds short,
 * universe-neutral button labels and titles.
 *
 * The output is ordinary scenes, so the normal scene runner plays it, and the scene verifier
 * and the quest verifier can check it.
 */
import type { Character } from '../character/character';
import { scaledStats, type FoeRank } from '../combat/balance';
import { encounterChance, pickEncounter, rollLocationLoot, route } from '../combat/tables';
import { DIFFICULTY } from '../dice';
import { availableIn, findById } from '../pack/query';
import {
  GOAL_TYPES,
  STATS,
  type Choice,
  type Enemy,
  type Fight,
  type GoalType,
  type Location,
  type Outcome,
  type Pack,
  type Paragraph,
  type QuestGiver,
  type Scene,
  type SceneEffect,
  type Stat,
  type TemplateKey,
} from '../pack/schema';
import { createRng, seedFromString, type Rng } from '../rng';
import { startGame } from '../scene/runner';
import { autoPlay } from './autoplay';
import { LEVEL_UP } from '../scene/effects';
import { resolveTerms } from '../terms';
import { escapeBraces, say } from '../text/say';
import type { TemplateVars } from '../text/template';
import type { Campaign, QuestSummary } from './campaign';

export interface CampaignOptions {
  /** Number of quests, the last being the final confrontation. Default 3. */
  quests?: number;
  /**
   * Prove the campaign can be won before returning it (default true): the reference player
   * plays it on this exact seed, and if it loses, fights are eased and the campaign rebuilt.
   */
  ensureCompletable?: boolean;
  /** Starting enemy strength (1 = fair; above 1 is a harder campaign). Eased if needed. */
  difficulty?: number;
}

export const DEFAULT_QUESTS = 3;
/** Health lost on a failed complication check, as a share of maximum health. */
export const FAILED_CHECK_COST = 0.08;
/** Power spent to overcome a complication outright. */
export const POWER_SHORTCUT_COST = 3;

/** Characters gain a level after each quest; plan each quest for the level they will be. */
function projected(character: Character, questIndex: number): Character {
  const power = character.maxPower > 0 ? LEVEL_UP.power * questIndex : 0;
  return {
    ...character,
    level: character.level + questIndex,
    maxHealth: character.maxHealth + LEVEL_UP.health * questIndex,
    health: character.maxHealth + LEVEL_UP.health * questIndex,
    maxPower: character.maxPower + power,
    power: character.maxPower + power,
  };
}

/** Each retry eases every fight by this factor. */
export const EASE_FACTOR = 0.85;
export const MAX_EASES = 8;

/**
 * Build a campaign for this character. The same `seed` must be passed to `startGame`: the
 * completability proof plays the campaign on exactly that seed.
 */
export function generateCampaign(
  pack: Pack,
  character: Character,
  seed: number,
  options: CampaignOptions = {},
): Campaign {
  let difficulty = options.difficulty ?? 1;
  let campaign = buildCampaign(pack, character, seed, options, difficulty);
  if (options.ensureCompletable === false) return campaign;
  for (let attempt = 0; attempt < MAX_EASES; attempt++) {
    if (isWinnable(pack, character, seed, campaign)) return { ...campaign, proven: true };
    difficulty *= EASE_FACTOR;
    campaign = buildCampaign(pack, character, seed, options, difficulty);
  }
  return { ...campaign, proven: isWinnable(pack, character, seed, campaign) };
}

/** Can the reference player finish this campaign on this seed? */
export function isWinnable(
  pack: Pack,
  character: Character,
  seed: number,
  campaign: Campaign,
): boolean {
  return autoPlay(pack, startGame(pack, character, seed, campaign)).status === 'ended';
}

function buildCampaign(
  pack: Pack,
  character: Character,
  seed: number,
  options: CampaignOptions,
  difficulty: number,
): Campaign {
  // A separate stream from the game's own RNG, so generation and play don't interfere.
  const rng = createRng(seedFromString(`campaign:${seed}`));
  const era = character.era;
  const terms = resolveTerms(pack);
  const count = Math.max(1, options.quests ?? DEFAULT_QUESTS);

  const places = pack.locations.filter((l) => availableIn(l.eras, era));
  const bosses = pack.quests.bosses
    .map((id) => findById(pack.enemies, id))
    .filter((e): e is Enemy => e !== undefined && availableIn(e.eras, era))
    .sort((a, b) => a.tier - b.tier);
  if (bosses.length === 0 || places.length < 2)
    throw new Error(`Pack "${pack.id}" cannot build quests in era "${era}"`);

  const topTier = (bosses.at(-1) as Enemy).tier;
  const nemesisEnemy = rng.pick(bosses.filter((b) => b.tier === topTier));
  const nemesis = personalName(pack, nemesisEnemy, rng);
  const otherBosses = bosses.filter((b) => b.id !== nemesisEnemy.id);

  const questItems = pack.items.filter((i) => i.type === 'quest' && availableIn(i.eras, era));
  const goalPool = GOAL_TYPES.filter(
    (g) => g !== 'defeat' && (g !== 'retrieve' || questItems.length > 0),
  );

  const role = findById(pack.roles, character.role);
  let here =
    role && places.some((p) => p.id === role.startingLocation)
      ? role.startingLocation
      : (places[0] as Location).id;

  const scenes: Scene[] = [];
  const quests: QuestSummary[] = [];
  const usedLocations = new Set<string>();
  const usedGivers = new Set<string>();
  const usedGoals = new Set<GoalType>();

  const playerVars = { player: character.name };
  const text = (key: TemplateKey, vars: TemplateVars) => escapeBraces(say(pack, key, vars, rng));

  // --- campaign intro --------------------------------------------------------
  const roleName = role?.name ?? character.role;
  const eraName = findById(pack.eras, era)?.name ?? era;
  scenes.push({
    id: 'campaign-intro',
    title: eraName,
    opening: true,
    text: [text('campaign.intro', { ...playerVars, role: roleName, era: eraName, enemy: nemesis })],
    // Campaigns always start rested, whatever state the character arrives in.
    choices: [choice('Begin', { effects: [{ rest: true }], next: 'q1-offer' })],
  });

  for (let qi = 0; qi < count; qi++) {
    const final = qi === count - 1;
    const n = qi + 1;
    const me = projected(character, qi);
    const ids: string[] = [];
    const add = (scene: Omit<Scene, 'opening'>) => {
      scenes.push({ opening: false, ...scene });
      ids.push(scene.id);
    };

    // --- pieces ------------------------------------------------------------
    const giver = pickGiver(pack, character, rng, usedGivers);
    usedGivers.add(giver.id);
    const giverPlace = findById(pack.locations, giver.location) as Location;

    const destination = pickLocation(places, giver.location, usedLocations, rng);
    usedLocations.add(destination.id);

    const goal: GoalType = final ? 'defeat' : pickGoal(goalPool, usedGoals, rng);
    usedGoals.add(goal);

    const bossEnemy = final
      ? nemesisEnemy
      : otherBosses.length > 0
        ? rng.pick(otherBosses)
        : nemesisEnemy;
    const bossName = final ? nemesis : personalName(pack, bossEnemy, rng);

    const target = `${personalNameFromList(pack, pack.quests.people.nameList, rng)}, ${rng.pick(pack.quests.people.descriptions)}`;
    const item = goal === 'retrieve' ? rng.pick(questItems) : undefined;
    const mystery = rng.pick(pack.quests.mysteries);

    const goalVars = {
      ...playerVars,
      giver: giver.name,
      location: destination.name,
      target,
      item: item?.name ?? '',
      mystery,
      enemy: bossName,
    };
    const title = questTitle(goal, goalVars);
    const next = (suffix: string) => `q${n}-${suffix}`;

    // --- offer -------------------------------------------------------------
    add({
      id: next('offer'),
      title: giver.name,
      location: giver.location,
      text: [
        ...(here !== giver.location
          ? [text('travel.arrive', { ...playerVars, location: giverPlace.name })]
          : []),
        text('quest.offer', {
          ...playerVars,
          giver: giver.name,
          description: giver.description,
          location: giverPlace.name,
        }),
        text(`quest.goal.${goal}`, goalVars),
      ],
      choices: [choice('Accept', { next: next('travel') })],
    });
    here = giver.location;

    // --- travel, with random encounters along the route ------------------------
    const path = route(pack, here, destination.id, era);
    const encounters: { at: Location; enemy: Enemy }[] = [];
    for (const stop of path.slice(1)) {
      const loc = findById(pack.locations, stop) as Location;
      if (encounters.length === 0 && rng.chance(encounterChance(loc))) {
        const enemy = pickEncounter(pack, loc, era, rng, (e) => !pack.quests.bosses.includes(e.id));
        if (enemy) encounters.push({ at: loc, enemy });
      }
    }

    const sceneAfterTravel = encounters.length > 0 ? next('encounter-1') : next('complication-1');
    add({
      id: next('travel'),
      title: destination.name,
      location: here,
      text: [text('travel.depart', { ...playerVars, from: giverPlace.name, to: destination.name })],
      choices: [choice(`Set out for ${destination.name}`, { next: sceneAfterTravel })],
    });

    encounters.forEach((e, k) => {
      const name = personalName(pack, e.enemy, rng);
      const after = k + 1 < encounters.length ? next(`encounter-${k + 2}`) : next('complication-1');
      add({
        id: next(`encounter-${k + 1}`),
        title: e.at.name,
        location: e.at.id,
        text: [escapeBraces(e.at.description)],
        choices: [
          choice(`Fight ${name}`, {
            fight: fightFor(pack, me, e.enemy, name, 'minion', difficulty, {
              canFlee: true,
              win: { effects: [], next: after },
              flee: { effects: [], next: after },
            }),
          }),
        ],
      });
    });

    // --- complications ----------------------------------------------------------
    const complicationCount = rng.int(2, 3);
    const kinds: QuestSummary['complications'] = [];
    const hasFoes =
      pickEncounter(
        pack,
        destination,
        era,
        createRng(0),
        (e) => !pack.quests.bosses.includes(e.id),
      ) !== undefined;
    for (let ci = 1; ci <= complicationCount; ci++) {
      const id = next(`complication-${ci}`);
      const after = ci < complicationCount ? next(`complication-${ci + 1}`) : next('camp');
      const arrival: Paragraph[] =
        ci === 1 ? [text('travel.arrive', { ...playerVars, location: destination.name })] : [];
      const ambush = hasFoes && !kinds.includes('ambush') && rng.chance(0.35);

      if (ambush) {
        const enemy = pickEncounter(
          pack,
          destination,
          era,
          rng,
          (e) => !pack.quests.bosses.includes(e.id),
        ) as Enemy;
        const name = personalName(pack, enemy, rng);
        kinds.push('ambush');
        add({
          id,
          title: name,
          location: destination.id,
          text: [
            ...arrival,
            text('complication.ambush', { ...playerVars, enemy: name, location: destination.name }),
          ],
          choices: [
            choice(`Fight ${name}`, {
              fight: fightFor(pack, me, enemy, name, 'elite', difficulty, {
                canFlee: false,
                win: { effects: [], next: after },
              }),
            }),
          ],
        });
        continue;
      }

      const [primary, secondary] = rng.shuffle(STATS) as [Stat, Stat, ...Stat[]];
      kinds.push(primary);
      const dc = Math.min(DIFFICULTY.hard, DIFFICULTY.moderate - 2 + qi * 2 + rng.int(0, 1));
      const success = (): Outcome => ({
        ...rewardFind(pack, destination, era, rng, character.name, 0.3),
        next: after,
      });
      const failure: Outcome = {
        effects: [{ health: -Math.max(1, Math.round(me.maxHealth * FAILED_CHECK_COST)) }],
        next: after,
      };
      const choices: Choice[] = [primary, secondary].map((stat) =>
        choice(`Rely on your ${terms.stats[stat].name}`, {
          check: { stat, difficulty: dc, success: success(), failure },
        }),
      );
      if (character.maxPower > 0 && terms.power) {
        choices.push(
          choice(`Call on ${terms.power.name}`, {
            when: { power: POWER_SHORTCUT_COST },
            hideWhenLocked: false,
            effects: [{ power: -POWER_SHORTCUT_COST }],
            result: text('power.use', {
              ...playerVars,
              power: terms.power.name,
              amount: POWER_SHORTCUT_COST,
              target: destination.name,
            }),
            next: after,
          }),
        );
      }
      add({
        id,
        title: destination.name,
        location: destination.id,
        text: [
          ...arrival,
          text(`complication.${primary}`, { ...playerVars, location: destination.name }),
        ],
        choices,
      });
    }

    // --- camp, boss, reward -------------------------------------------------------
    add({
      id: next('camp'),
      title: destination.name,
      location: destination.id,
      text: [text('rest', { ...playerVars, location: destination.name })],
      choices: [choice('Rest', { effects: [{ rest: true }], next: next('boss') })],
    });

    const winEffects: SceneEffect[] = item ? [{ addItem: item.id }] : [];
    const winResult = item ? text('loot.item', { ...playerVars, item: item.name }) : undefined;
    add({
      id: next('boss'),
      title: bossName,
      location: destination.id,
      text: [
        final
          ? text('campaign.finale', { ...playerVars, enemy: bossName, location: destination.name })
          : text('quest.boss', { ...playerVars, enemy: bossName, location: destination.name }),
      ],
      choices: [
        choice(`Face ${bossName}`, {
          fight: fightFor(pack, me, bossEnemy, bossName, 'boss', difficulty, {
            canFlee: false,
            win: {
              effects: winEffects,
              ...(winResult ? { result: winResult } : {}),
              next: next('reward'),
            },
          }),
        }),
      ],
    });

    const reward = 15 * n + rng.int(0, 10);
    const find = rewardFind(pack, destination, era, rng, character.name, 1);
    const rewardEffects: SceneEffect[] = [
      ...(item ? [{ removeItem: item.id }] : []),
      { currency: reward },
      ...find.effects,
      { levelUp: true },
      // Every quest starts fresh, so damage never snowballs from one quest into the next.
      { rest: true },
    ];
    const rewardText = [
      text('loot.currency', { ...playerVars, amount: reward, currency: pack.currency.plural }),
      ...(find.result ? [find.result] : []),
      text('level.up', { ...playerVars, level: me.level + 1 }),
    ].join(' ');
    const doneVars = {
      ...playerVars,
      giver: giver.name,
      target,
      item: item?.name ?? '',
      mystery,
      enemy: bossName,
      location: destination.name,
    };
    add({
      id: next('reward'),
      title: giver.name,
      location: destination.id,
      text: [text(`quest.done.${goal}`, doneVars)],
      choices: [
        choice('Collect your reward', {
          effects: rewardEffects,
          result: rewardText,
          next: final ? 'campaign-victory' : `q${n + 1}-offer`,
        }),
      ],
    });

    quests.push({
      index: qi,
      goal,
      title,
      giver: giver.name,
      location: destination.id,
      boss: bossName,
      complications: kinds,
      final,
      sceneIds: ids,
    });
    here = destination.id;
  }

  scenes.push({
    id: 'campaign-victory',
    opening: false,
    title: nemesis,
    text: [text('campaign.victory', { ...playerVars, enemy: nemesis })],
    choices: [choice('Finish', { next: 'end' })],
  });

  return { seed, quests, nemesis, scenes, difficulty, proven: false };
}

// ---------------------------------------------------------------------------

function choice(label: string, rest: Partial<Choice>): Choice {
  return { text: escapeBraces(label), hideWhenLocked: false, effects: [], ...rest };
}

function fightFor(
  pack: Pack,
  character: Character,
  enemy: Enemy,
  name: string,
  rank: FoeRank,
  difficulty: number,
  rest: Pick<Fight, 'canFlee' | 'win'> & Partial<Pick<Fight, 'flee'>>,
): Fight {
  return {
    enemy: enemy.id,
    name,
    ...scaledStats(pack, character, enemy, rank, character.level, difficulty),
    ...rest,
  };
}

/** "Ugbash the Uruk-hai" when the enemy has a name list, otherwise its plain name. */
function personalName(pack: Pack, enemy: Enemy, rng: Rng): string {
  if (!enemy.nameList || !pack.names[enemy.nameList]) return enemy.name;
  return `${personalNameFromList(pack, enemy.nameList, rng)} the ${enemy.name}`;
}

function personalNameFromList(pack: Pack, listId: string, rng: Rng): string {
  const list = pack.names[listId];
  if (!list) return '';
  const given = rng.pick(list.given);
  return list.family ? `${given} ${rng.pick(list.family)}` : given;
}

function pickGiver(pack: Pack, character: Character, rng: Rng, used: Set<string>): QuestGiver {
  const factionStance = (id: string | undefined) => pack.factions.find((f) => f.id === id)?.stance;
  const candidates = pack.quests.givers.filter(
    (g) =>
      availableIn(g.eras, character.era) &&
      pack.locations.some((l) => l.id === g.location && availableIn(l.eras, character.era)) &&
      (g.faction === undefined ||
        g.faction === character.faction ||
        factionStance(g.faction) !== 'villainous'),
  );
  const pool = candidates.filter((g) => !used.has(g.id));
  const list = pool.length > 0 ? pool : candidates;
  if (list.length === 0)
    throw new Error(`Pack "${pack.id}" has no quest giver for era "${character.era}"`);
  return rng.weighted(list, (g) =>
    g.faction !== undefined && g.faction === character.faction ? 3 : 1,
  );
}

function pickLocation(places: Location[], avoid: string, used: Set<string>, rng: Rng): Location {
  const options = places.filter((p) => p.id !== avoid);
  const fresh = options.filter((p) => !used.has(p.id));
  const pool = fresh.length > 0 ? fresh : options;
  return rng.weighted(pool, (p) => 1 + p.danger + (p.encounters.length > 0 ? 2 : 0));
}

function pickGoal(pool: readonly GoalType[], used: Set<GoalType>, rng: Rng): GoalType {
  const fresh = pool.filter((g) => !used.has(g));
  return rng.pick(fresh.length > 0 ? fresh : pool);
}

function questTitle(
  goal: GoalType,
  v: { target: string; item: string; mystery: string; enemy: string; location: string },
) {
  const who = v.target.split(',')[0];
  switch (goal) {
    case 'rescue':
      return `Rescue ${who}`;
    case 'retrieve':
      return `Recover the ${v.item}`;
    case 'escort':
      return `Escort ${who} to ${v.location}`;
    case 'investigate':
      return `Investigate ${v.mystery}`;
    case 'defeat':
      return `Defeat ${v.enemy}`;
  }
}

/** With probability `chance`, something found at the location: effects plus loot text. */
function rewardFind(
  pack: Pack,
  location: Location,
  era: string,
  rng: Rng,
  player: string,
  chance: number,
): { effects: SceneEffect[]; result?: string } {
  if (!rng.chance(chance)) return { effects: [] };
  const drop = rollLocationLoot(pack, location, era, rng);
  if (!drop) return { effects: [] };
  if ('item' in drop) {
    const item = findById(pack.items, drop.item);
    return {
      effects: [{ addItem: drop.item }],
      result: escapeBraces(say(pack, 'loot.item', { player, item: item?.name ?? drop.item }, rng)),
    };
  }
  return {
    effects: [{ currency: drop.currency }],
    result: escapeBraces(
      say(
        pack,
        'loot.currency',
        { player, amount: drop.currency, currency: pack.currency.plural },
        rng,
      ),
    ),
  };
}
