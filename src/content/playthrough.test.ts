/**
 * End-to-end checks on every real pack, for every era/faction/role a player can create:
 *
 * - the pack's own adventure always reaches an ending (seeded random choices, the reference
 *   player's tactics in fights);
 * - generated campaigns pass the structural verifier and are won by the reference player on
 *   the seed they were generated for — i.e. every generated quest is completable;
 * - the balance is honest: campaigns rarely need easing to be winnable.
 */
import { describe, expect, it } from 'vitest';
import { fileURLToPath } from 'node:url';
import { createCharacter, type Character } from '../engine/character/character';
import { baseAllocation, recommendedAllocation } from '../engine/character/pointBuy';
import { factionOptions, roleOptions } from '../engine/pack/query';
import type { Pack } from '../engine/pack/schema';
import { loadPack } from '../engine/pack/validate';
import { autoPlay } from '../engine/quest/autoplay';
import { generateCampaign } from '../engine/quest/generate';
import { verifyCampaign } from '../engine/quest/verify';
import { createRng } from '../engine/rng';
import { startGame } from '../engine/scene/runner';
import { readAllPacks } from './node/readPacks';

const contentDir = fileURLToPath(new URL('../../content', import.meta.url));
const SEEDS = 20;

function characters(pack: Pack): [string, Character][] {
  return pack.eras.flatMap((era) =>
    factionOptions(pack, era.id).flatMap((faction) =>
      roleOptions(pack, era.id, faction?.id ?? null).flatMap((role) =>
        (['recommended', 'flat'] as const).map((build) => {
          const created = createCharacter(pack, {
            name: 'Tester',
            era: era.id,
            faction: faction?.id ?? null,
            role: role.id,
            allocation: build === 'recommended' ? recommendedAllocation(role) : baseAllocation(),
          });
          if (!created.ok) throw new Error(created.errors.join(', '));
          const label = `${era.id} / ${faction?.id ?? 'no faction'} / ${role.id} / ${build}`;
          return [label, created.character] as [string, Character];
        }),
      ),
    ),
  );
}

for (const [folder, files] of readAllPacks(contentDir)) {
  const result = loadPack(files, folder);
  if (!result.ok) continue; // reported by packs.test.ts
  const pack = result.value;
  const cast = characters(pack);

  describe(`${folder}: the pack's own adventure`, () => {
    it.each(cast)('%s reaches an ending', (_label, character) => {
      for (let seed = 1; seed <= 5; seed++) {
        const end = autoPlay(pack, startGame(pack, character, seed), { explore: createRng(seed) });
        expect(end.status).not.toBe('playing');
        for (const entry of end.log) expect(entry.paragraphs.length).toBeGreaterThan(0);
      }
    });
  });

  describe(`${folder}: generated campaigns`, () => {
    it.each(cast)('%s: every campaign verifies and can be won', (_label, character) => {
      for (let seed = 1; seed <= SEEDS; seed++) {
        const campaign = generateCampaign(pack, character, seed);
        expect(verifyCampaign(pack, campaign, character)).toEqual([]);
        const end = autoPlay(pack, startGame(pack, character, seed, campaign));
        expect(end.status, `seed ${seed} ended at ${end.sceneId}`).toBe('ended');
      }
    });

    it('rarely needs to ease fights to stay winnable', () => {
      let eased = 0;
      let total = 0;
      for (const [, character] of cast) {
        for (let seed = 1; seed <= SEEDS; seed++) {
          total++;
          if (generateCampaign(pack, character, seed).difficulty < 1) eased++;
        }
      }
      expect(eased / total).toBeLessThan(0.02);
    });
  });
}
