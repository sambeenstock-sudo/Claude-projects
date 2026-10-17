/**
 * Plays every era/faction/role combination of every real pack to an ending, taking seeded
 * random available choices, to catch dead ends, crashes and loops in pack scenes.
 */
import { describe, expect, it } from 'vitest';
import { fileURLToPath } from 'node:url';
import { createCharacter } from '../engine/character/character';
import { recommendedAllocation } from '../engine/character/pointBuy';
import { factionOptions, roleOptions } from '../engine/pack/query';
import type { Pack } from '../engine/pack/schema';
import { loadPack } from '../engine/pack/validate';
import { createRng } from '../engine/rng';
import { choiceViews, choose, startGame } from '../engine/scene/runner';
import { readAllPacks } from './node/readPacks';

const contentDir = fileURLToPath(new URL('../../content', import.meta.url));
const MAX_STEPS = 200;

function combos(pack: Pack) {
  return pack.eras.flatMap((era) =>
    factionOptions(pack, era.id).flatMap((faction) =>
      roleOptions(pack, era.id, faction?.id ?? null).map((role) => ({
        era: era.id,
        faction: faction?.id ?? null,
        role,
      })),
    ),
  );
}

for (const [folder, files] of readAllPacks(contentDir)) {
  const result = loadPack(files, folder);
  if (!result.ok) continue; // reported by packs.test.ts
  const pack = result.value;

  describe(`${folder} playthroughs`, () => {
    it.each(
      combos(pack).map(
        (c) => [`${c.era} / ${c.faction ?? 'no faction'} / ${c.role.id}`, c] as const,
      ),
    )('%s reaches an ending', (_label, c) => {
      for (let seed = 1; seed <= 5; seed++) {
        const created = createCharacter(pack, {
          name: 'Tester',
          era: c.era,
          faction: c.faction,
          role: c.role.id,
          allocation: recommendedAllocation(c.role),
        });
        if (!created.ok) throw new Error(created.errors.join(', '));
        const rng = createRng(seed);
        let state = startGame(pack, created.character, seed);
        let steps = 0;
        while (state.status === 'playing' && steps++ < MAX_STEPS) {
          const options = choiceViews(pack, state).filter((v) => v.available);
          expect(options.length).toBeGreaterThan(0);
          state = choose(pack, state, rng.pick(options).index);
        }
        expect(state.status).not.toBe('playing');
        for (const entry of state.log) expect(entry.paragraphs.length).toBeGreaterThan(0);
      }
    });
  });
}
