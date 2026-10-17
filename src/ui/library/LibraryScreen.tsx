import { useCallback, useMemo, useState } from 'react';
import { GENRE_LABELS, type Genre, type Manifest, type Pack } from '../../engine/pack/schema';
import { createRng } from '../../engine/rng';
import type { PackProblem } from '../../content/loadPacks';
import { filterPacks, genreCounts, pickSurprise } from './filterPacks';
import { PackDetail } from './PackDetail';
import { PackSpine } from './PackSpine';

interface Props {
  packs: Manifest[];
  problems: PackProblem[];
  onBegin: (pack: Pack) => void;
}

export function LibraryScreen({ packs, problems, onBegin }: Props) {
  const [query, setQuery] = useState('');
  const [genres, setGenres] = useState<ReadonlySet<Genre>>(new Set());
  const [openId, setOpenId] = useState<string | null>(null);
  const [peekId, setPeekId] = useState<string | null>(null);
  // One RNG per session. The clock only provides the seed; every pick goes through the RNG.
  const [rng] = useState(() => createRng(Date.now()));

  const visible = useMemo(() => filterPacks(packs, { genres, query }), [packs, genres, query]);
  const counts = useMemo(() => genreCounts(packs), [packs]);
  const open = packs.find((p) => p.id === openId);
  const peek = packs.find((p) => p.id === peekId);

  const toggleGenre = (g: Genre) =>
    setGenres((prev) => {
      const next = new Set(prev);
      if (next.has(g)) next.delete(g);
      else next.add(g);
      return next;
    });

  const surprise = () => {
    const pick = pickSurprise(visible, rng, openId ?? undefined);
    if (pick) setOpenId(pick.id);
  };

  const close = useCallback(() => setOpenId(null), []);
  const clearFilters = () => {
    setQuery('');
    setGenres(new Set());
  };

  return (
    <div className="library">
      <header className="library-head">
        <h1>Many Worlds</h1>
        <p className="library-intro">Pick a universe and step inside.</p>
        <div className="library-tools">
          <label className="search">
            <span className="visually-hidden">Search universes</span>
            <input
              type="search"
              placeholder="Search universes"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </label>
          <button
            type="button"
            className="surprise"
            onClick={surprise}
            disabled={visible.length === 0}
          >
            Surprise me
          </button>
        </div>
      </header>

      <nav className="genres" aria-label="Filter by genre">
        <button
          type="button"
          className="genre-chip"
          aria-pressed={genres.size === 0}
          onClick={() => setGenres(new Set())}
        >
          All <span className="count">{packs.length}</span>
        </button>
        {counts.map(({ genre, count }) => (
          <button
            key={genre}
            type="button"
            className="genre-chip"
            aria-pressed={genres.has(genre)}
            onClick={() => toggleGenre(genre)}
          >
            {GENRE_LABELS[genre]} <span className="count">{count}</span>
          </button>
        ))}
      </nav>

      <main>
        {visible.length > 0 ? (
          <>
            <ul className="shelf" aria-label="Universes">
              {visible.map((pack) => (
                <PackSpine
                  key={pack.id}
                  pack={pack}
                  selected={pack.id === openId}
                  onOpen={setOpenId}
                  onPeek={setPeekId}
                />
              ))}
            </ul>
            <p className="peek" aria-live="polite">
              {peek ? (
                <>
                  <strong>{peek.name}.</strong> {peek.tagline}
                </>
              ) : (
                `${visible.length} of ${packs.length} universes shown. Pick a spine to read more.`
              )}
            </p>
          </>
        ) : (
          <div className="empty">
            <p>No universes match {query ? `"${query}"` : 'these genres'}.</p>
            <button type="button" onClick={clearFilters}>
              Clear search and filters
            </button>
          </div>
        )}

        {import.meta.env.DEV && problems.length > 0 && (
          <section className="dev-problems" role="alert">
            <h2>Packs left off the shelf</h2>
            {problems.map((p) => (
              <div key={p.folder}>
                <strong>content/{p.folder}</strong>
                <ul>
                  {p.messages.map((m) => (
                    <li key={m}>{m}</li>
                  ))}
                </ul>
              </div>
            ))}
          </section>
        )}
      </main>

      {open && <PackDetail key={open.id} manifest={open} onClose={close} onBegin={onBegin} />}
    </div>
  );
}
