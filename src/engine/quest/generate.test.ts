import { describe, expect, it } from 'vitest';
import type { Character } from '../character/character';
import { factionOptions, roleOptions } from '../pack/query';
import { GOAL_TYPES, type Pack, type Scene } from '../pack/schema';
import { startGame } from '../scene/runner';
import { mage, makeCharacter, pack } from '../scene/testHelpers';
import { autoPlay } from './autoplay';
import type { Campaign } from './campaign';
import { generateCampaign, isWinnable } from './generate';
import { verifyCampaign } from './verify';

const soldier = makeCharacter(); // early era, the Guard
const sceneById = (c: Campaign, id: string) => c.scenes.find((s) => s.id === id) as Scene;
const textOf = (s: Scene) => s.text.map((p) => (typeof p === 'string' ? p : p.text));

/** Every character combination the fixture allows. */
function cast(p: Pack): Character[] {
  return p.eras.flatMap((era) =>
    factionOptions(p, era.id).flatMap((f) =>
      roleOptions(p, era.id, f?.id ?? null).map((r) =>
        makeCharacter({ era: era.id, faction: f?.id ?? null, role: r.id }),
      ),
    ),
  );
}

describe('generateCampaign: structure', () => {
  const campaign = generateCampaign(pack, soldier, 11);

  it('chains three quests into a campaign with a final confrontation', () => {
    expect(campaign.quests).toHaveLength(3);
    expect(campaign.quests.map((q) => q.final)).toEqual([false, false, true]);
    expect(campaign.quests[2]?.goal).toBe('defeat');
    expect(campaign.scenes[0]?.id).toBe('campaign-intro');
    expect(sceneById(campaign, 'q1-reward').choices[0]?.next).toBe('q2-offer');
    expect(sceneById(campaign, 'q2-reward').choices[0]?.next).toBe('q3-offer');
    expect(sceneById(campaign, 'q3-reward').choices[0]?.next).toBe('campaign-victory');
    expect(sceneById(campaign, 'campaign-victory').choices[0]?.next).toBe('end');
  });

  it('gives each quest a giver, a goal, a location, 2–3 complications and a boss', () => {
    for (const q of campaign.quests) {
      expect(GOAL_TYPES).toContain(q.goal);
      expect(q.giver).toBeTruthy();
      expect(pack.locations.map((l) => l.id)).toContain(q.location);
      expect(q.complications.length).toBeGreaterThanOrEqual(2);
      expect(q.complications.length).toBeLessThanOrEqual(3);
      const boss = sceneById(campaign, `q${q.index + 1}-boss`).choices[0]?.fight;
      expect(boss?.canFlee).toBe(false);
      expect(pack.quests.bosses).toContain(boss?.enemy);
    }
  });

  it('makes the strongest available boss the final enemy', () => {
    const finalBoss = sceneById(campaign, 'q3-boss').choices[0]?.fight;
    expect(finalBoss?.enemy).toBe('ogre'); // tier 3, the strongest boss in the early era
    expect(campaign.nemesis).toBe('Ogre');
  });

  it('offers two stat approaches on skill-check complications, plus power for power users', () => {
    const checkScenes = (c: Campaign) =>
      c.scenes.filter((s) => /complication/.test(s.id) && s.choices.some((ch) => ch.check));
    for (const scene of checkScenes(campaign)) {
      const stats = scene.choices.flatMap((ch) => (ch.check ? [ch.check.stat] : []));
      expect(new Set(stats).size).toBe(2);
      expect(scene.choices.some((ch) => ch.when?.power)).toBe(false);
      for (const ch of scene.choices)
        if (ch.check) expect(ch.check.failure.next).toBe(ch.check.success.next);
    }
    const mageCampaign = generateCampaign(pack, mage(), 11);
    for (const scene of checkScenes(mageCampaign)) {
      expect(scene.choices.find((ch) => ch.when?.power)?.text).toBe('Call on Spark');
    }
  });

  it('respects the quest count option', () => {
    const one = generateCampaign(pack, soldier, 3, { quests: 1 });
    expect(one.quests).toHaveLength(1);
    expect(one.quests[0]?.final).toBe(true);
    expect(verifyCampaign(pack, one, soldier)).toEqual([]);
  });
});

describe('generateCampaign: determinism and variety', () => {
  it('is deterministic for a seed', () => {
    expect(generateCampaign(pack, soldier, 5)).toEqual(generateCampaign(pack, soldier, 5));
  });

  it('varies with the seed', () => {
    const titles = new Set(
      Array.from({ length: 20 }, (_, i) =>
        generateCampaign(pack, mage(), i)
          .quests.map((q) => q.title)
          .join('|'),
      ),
    );
    expect(titles.size).toBeGreaterThan(5);
    const goals = new Set(
      Array.from({ length: 30 }, (_, i) => generateCampaign(pack, mage(), i).quests[0]?.goal),
    );
    expect(goals).toEqual(new Set(['rescue', 'retrieve', 'escort', 'investigate']));
  });
});

describe('generateCampaign: text comes from the pack', () => {
  /** A regex for each template variant, with placeholders as wildcards. */
  const patterns = Object.values(pack.templates)
    .flat()
    .map(
      (t) => new RegExp(`^${t.replace(/[.*+?^$()|[\]\\]/g, '\\$&').replace(/\{\w+\}/g, '.+?')}$`),
    );
  const descriptions = new Set(pack.locations.map((l) => l.description));

  it('builds every paragraph and result from templates (or a location description)', () => {
    // A paragraph is one template; a result may be several in a row.
    const any = `(?:${patterns.map((p) => p.source.slice(1, -1)).join('|')})`;
    const oneOrMore = new RegExp(`^${any}(?: ${any})*$`);
    for (let seed = 1; seed <= 20; seed++) {
      const c = generateCampaign(pack, mage(), seed);
      for (const scene of c.scenes) {
        for (const text of textOf(scene)) {
          if (descriptions.has(text)) continue;
          expect(
            patterns.some((p) => p.test(text)),
            `"${text}" in ${scene.id}`,
          ).toBe(true);
        }
        const results = scene.choices.flatMap(
          (ch) => [ch.result, ch.fight?.win.result].filter(Boolean) as string[],
        );
        for (const text of results)
          expect(oneOrMore.test(text), `"${text}" in ${scene.id}`).toBe(true);
      }
    }
  });

  it('fills in names from the pack: givers, people, bosses and places', () => {
    const c = generateCampaign(pack, soldier, 2);
    const all = c.scenes.flatMap(textOf).join(' ');
    expect(all).toMatch(/The Mayor|The Sage/);
    expect(all).toContain(c.nemesis);
    expect(all).not.toMatch(/\{\w+\}/); // no unrendered placeholders
  });
});

describe('every generated campaign is completable', () => {
  it.each(cast(pack).map((c) => [`${c.era}/${c.faction ?? '-'}/${c.role}`, c] as const))(
    '%s: verifies and is won on its seed, for 60 seeds',
    (_label, character) => {
      for (let seed = 1; seed <= 60; seed++) {
        const campaign = generateCampaign(pack, character, seed);
        expect(verifyCampaign(pack, campaign, character)).toEqual([]);
        const end = autoPlay(pack, startGame(pack, character, seed, campaign));
        expect(end.status, `seed ${seed}: stopped at ${end.sceneId}`).toBe('ended');
      }
    },
  );

  it('eases fights only when needed, until a winning line exists', () => {
    const fair = generateCampaign(pack, soldier, 1);
    expect(fair).toMatchObject({ difficulty: 1, proven: true });

    // Start at triple strength: unwinnable as built, so the generator eases it.
    const brutal = generateCampaign(pack, soldier, 1, { difficulty: 3, ensureCompletable: false });
    expect(isWinnable(pack, soldier, 1, brutal)).toBe(false);
    const eased = generateCampaign(pack, soldier, 1, { difficulty: 3 });
    expect(eased.difficulty).toBeLessThan(3);
    expect(eased.proven).toBe(true);
    expect(isWinnable(pack, soldier, 1, eased)).toBe(true);
  });

  it('starts every campaign rested', () => {
    const wounded = { ...soldier, health: 1 };
    const campaign = generateCampaign(pack, wounded, 2);
    expect(campaign.proven).toBe(true);
    expect(sceneById(campaign, 'campaign-intro').choices[0]?.effects).toEqual([{ rest: true }]);
  });
});

describe('verifyCampaign', () => {
  const good = () => structuredClone(generateCampaign(pack, soldier, 4));

  it('accepts a generated campaign', () => {
    expect(verifyCampaign(pack, good(), soldier)).toEqual([]);
  });

  it('catches loops, dead ends and broken links', () => {
    const looped = good();
    sceneById(looped, 'q1-camp').choices[0]!.next = 'q1-offer';
    expect(verifyCampaign(pack, looped, soldier).join('\n')).toMatch(/loop/);

    const broken = good();
    sceneById(broken, 'q2-travel').choices[0]!.next = 'nowhere';
    expect(verifyCampaign(pack, broken, soldier).join('\n')).toMatch(/unknown scene "nowhere"/);
  });

  it('catches checks whose failure goes somewhere else, and escapable bosses', () => {
    const c = good();
    const check = c.scenes.flatMap((s) => s.choices).find((ch) => ch.check)!.check!;
    check.failure.next = 'campaign-victory';
    sceneById(c, 'q1-boss').choices[0]!.fight!.canFlee = true;
    const problems = verifyCampaign(pack, c, soldier).join('\n');
    expect(problems).toMatch(/failed check must lead onward/);
    expect(problems).toMatch(/boss fight must not allow fleeing/);
  });

  it('catches quests with the wrong number of complications', () => {
    const c = good();
    c.quests[0]!.complications = ['might'];
    expect(verifyCampaign(pack, c, soldier).join('\n')).toMatch(/2–3 complications/);
  });
});
