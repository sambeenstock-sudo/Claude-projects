import { useEffect, useMemo, useState } from "react";
import { GENRES, type Universe } from "@rpg/shared";
import { api } from "../api.ts";
import { GenreShelf } from "./GenreShelf.tsx";
import { CustomUniverseForm } from "./CustomUniverseForm.tsx";
import { ErrorNote } from "./ErrorNote.tsx";

const SHELF_TITLES: Record<(typeof GENRES)[number], string> = {
  "sci-fi": "Science fiction",
  fantasy: "Fantasy",
  superhero: "Superheroes",
  game: "Video games",
  custom: "Your worlds",
};

export function UniverseLibrary({ onOpen }: { onOpen: (slug: string) => void }) {
  const [universes, setUniverses] = useState<Universe[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");

  useEffect(() => {
    api.listUniverses().then(setUniverses, (e: Error) => setError(e.message));
  }, []);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (universes ?? []).filter(
      (u) => !q || u.name.toLowerCase().includes(q) || u.description.toLowerCase().includes(q),
    );
  }, [universes, query]);

  return (
    <section className="library">
      <div className="library-intro">
        <h1>Choose a world to step into</h1>
        <label className="search">
          <span className="visually-hidden">Search worlds</span>
          <input type="search" placeholder="Search worlds" value={query} onChange={(e) => setQuery(e.target.value)} />
        </label>
      </div>
      {error && <ErrorNote message={error} />}
      {!universes && !error && <p className="muted">Loading the library…</p>}
      {GENRES.map((genre) => (
        <GenreShelf
          key={genre}
          title={SHELF_TITLES[genre]}
          genre={genre}
          universes={filtered.filter((u) => u.genre === genre)}
          onOpen={onOpen}
        />
      ))}
      {universes && filtered.length === 0 && <p className="muted">No world matches “{query}”. Add it below.</p>}
      <CustomUniverseForm onAdded={onOpen} />
    </section>
  );
}
