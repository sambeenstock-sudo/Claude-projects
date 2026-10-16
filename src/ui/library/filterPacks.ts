import type { Genre, Manifest } from '../../engine/pack/schema';
import { GENRE_LABELS } from '../../engine/pack/schema';
import type { Rng } from '../../engine/rng';

export interface LibraryFilter {
  /** Selected genres; a pack matches if it has any of them. Empty = all genres. */
  genres: ReadonlySet<Genre>;
  /** Free-text search over name, tagline, description, tags and genre names. */
  query: string;
}

function haystack(pack: Manifest): string {
  return [
    pack.name,
    pack.tagline,
    pack.description,
    ...pack.tags,
    ...pack.genres.map((g) => GENRE_LABELS[g]),
    ...pack.eras.map((e) => e.name),
  ]
    .join(' ')
    .toLowerCase();
}

function normalise(text: string): string {
  return text.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
}

export function filterPacks(packs: readonly Manifest[], filter: LibraryFilter): Manifest[] {
  const words = normalise(filter.query).split(/\s+/).filter(Boolean);
  return packs.filter((pack) => {
    if (filter.genres.size > 0 && !pack.genres.some((g) => filter.genres.has(g))) return false;
    const text = normalise(haystack(pack));
    return words.every((w) => text.includes(w));
  });
}

/** Genres that appear in at least one pack, with counts, in schema order. */
export function genreCounts(packs: readonly Manifest[]): { genre: Genre; count: number }[] {
  const counts = new Map<Genre, number>();
  for (const pack of packs) for (const g of pack.genres) counts.set(g, (counts.get(g) ?? 0) + 1);
  return (Object.keys(GENRE_LABELS) as Genre[])
    .filter((g) => counts.has(g))
    .map((genre) => ({ genre, count: counts.get(genre) ?? 0 }));
}

/** Pick a random pack, avoiding `exclude` when there is any other choice. */
export function pickSurprise(
  packs: readonly Manifest[],
  rng: Rng,
  exclude?: string,
): Manifest | undefined {
  if (packs.length === 0) return undefined;
  const pool = packs.length > 1 ? packs.filter((p) => p.id !== exclude) : packs;
  return rng.pick(pool);
}
