import type { Universe } from "@rpg/shared";

export function UniverseSpine({ universe, onOpen }: { universe: Universe; onOpen: (slug: string) => void }) {
  return (
    <button type="button" className="spine" onClick={() => onOpen(universe.slug)} title={universe.description}>
      <span className="spine-title">{universe.name}</span>
      <span className="spine-blurb">{universe.description}</span>
    </button>
  );
}
