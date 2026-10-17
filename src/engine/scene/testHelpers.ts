/** Shared builders for scene tests. */
import { createCharacter, type Character, type CharacterDraft } from '../character/character';
import { baseAllocation } from '../character/pointBuy';
import { fixturePack } from '../pack/__fixtures__/fixture';
import type { GameState } from './state';

export const pack = fixturePack();

export function makeCharacter(overrides: Partial<CharacterDraft> = {}): Character {
  const result = createCharacter(pack, {
    name: 'Alda',
    era: 'early',
    faction: 'guard',
    role: 'soldier',
    allocation: baseAllocation(),
    ...overrides,
  });
  if (!result.ok) throw new Error(result.errors.join(', '));
  return result.character;
}

export const mage = () => makeCharacter({ era: 'late', faction: null, role: 'mage' });

export function makeState(character: Character = makeCharacter(), flags: string[] = []): GameState {
  return {
    packId: pack.id,
    seed: 1,
    rng: { s: 1 },
    character,
    flags,
    sceneId: 'gate',
    status: 'playing',
    log: [{ sceneId: 'gate', title: 'The Town Gate', paragraphs: [], lines: [] }],
    combat: null,
  };
}
