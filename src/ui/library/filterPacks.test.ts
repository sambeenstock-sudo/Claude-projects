import { describe, expect, it } from 'vitest';
import type { Genre, Manifest } from '../../engine/pack/schema';
import { createRng } from '../../engine/rng';
import { filterPacks, genreCounts, pickSurprise } from './filterPacks';

function manifest(
  id: string,
  name: string,
  genres: Genre[],
  extra: Partial<Manifest> = {},
): Manifest {
  return {
    schemaVersion: 1,
    id,
    name,
    tagline: `${name} tagline`,
    description: `${name} description`,
    genres,
    tags: [],
    eras: [{ id: 'one', name: 'First Era', description: 'x' }],
    currency: { name: 'coin', plural: 'coins' },
    powerResource: null,
    ...extra,
  };
}

const packs = [
  manifest('alpha', 'Alpha Station', ['space-opera', 'science-fiction'], { tags: ['robots'] }),
  manifest('beta', 'Beta Forest', ['high-fantasy']),
  manifest('gamma', 'Gamma City', ['superhero', 'science-fiction'], {
    description: 'Capes over Lumière.',
  }),
];
const none = new Set<Genre>();

describe('filterPacks', () => {
  it('returns everything with an empty filter', () => {
    expect(filterPacks(packs, { genres: none, query: '' })).toHaveLength(3);
  });

  it('ORs selected genres', () => {
    const result = filterPacks(packs, {
      genres: new Set(['high-fantasy', 'superhero']),
      query: '',
    });
    expect(result.map((p) => p.id)).toEqual(['beta', 'gamma']);
  });

  it('searches name, tags and genre labels case-insensitively', () => {
    expect(filterPacks(packs, { genres: none, query: 'FOREST' }).map((p) => p.id)).toEqual([
      'beta',
    ]);
    expect(filterPacks(packs, { genres: none, query: 'robots' }).map((p) => p.id)).toEqual([
      'alpha',
    ]);
    expect(filterPacks(packs, { genres: none, query: 'science fiction' }).map((p) => p.id)).toEqual(
      ['alpha', 'gamma'],
    );
  });

  it('requires every search word and ignores accents', () => {
    expect(filterPacks(packs, { genres: none, query: 'lumiere capes' }).map((p) => p.id)).toEqual([
      'gamma',
    ]);
    expect(filterPacks(packs, { genres: none, query: 'alpha forest' })).toEqual([]);
  });

  it('combines genres and search', () => {
    const r = filterPacks(packs, { genres: new Set(['science-fiction']), query: 'city' });
    expect(r.map((p) => p.id)).toEqual(['gamma']);
  });
});

describe('genreCounts', () => {
  it('counts only genres that are present', () => {
    expect(genreCounts(packs)).toEqual([
      { genre: 'space-opera', count: 1 },
      { genre: 'science-fiction', count: 2 },
      { genre: 'high-fantasy', count: 1 },
      { genre: 'superhero', count: 1 },
    ]);
  });
});

describe('pickSurprise', () => {
  it('is deterministic for a seed and stays within the list', () => {
    const a = pickSurprise(packs, createRng(4));
    const b = pickSurprise(packs, createRng(4));
    expect(a).toBe(b);
    expect(packs).toContain(a);
  });

  it('avoids the excluded pack when possible', () => {
    for (let seed = 0; seed < 30; seed++) {
      expect(pickSurprise(packs, createRng(seed), 'alpha')?.id).not.toBe('alpha');
    }
    expect(pickSurprise([packs[0]!], createRng(1), 'alpha')?.id).toBe('alpha');
  });

  it('returns undefined for an empty list', () => {
    expect(pickSurprise([], createRng(1))).toBeUndefined();
  });
});
