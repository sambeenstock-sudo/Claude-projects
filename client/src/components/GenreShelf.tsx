import type { Genre, Universe } from "@rpg/shared";
import { UniverseSpine } from "./UniverseSpine.tsx";

interface Props {
  title: string;
  genre: Genre;
  universes: Universe[];
  onOpen: (slug: string) => void;
}

export function GenreShelf({ title, genre, universes, onOpen }: Props) {
  if (universes.length === 0) return null;
  return (
    <section className="shelf" data-genre={genre} aria-labelledby={`shelf-${genre}`}>
      <h2 id={`shelf-${genre}`}>{title}</h2>
      <ul className="spines">
        {universes.map((u) => (
          <li key={u.slug}>
            <UniverseSpine universe={u} onOpen={onOpen} />
          </li>
        ))}
      </ul>
    </section>
  );
}
