import type { CSSProperties } from 'react';
import { GENRE_LABELS, type Manifest } from '../../engine/pack/schema';
import { accentOf, inkFor, spineHeight } from './spineStyle';

interface Props {
  pack: Manifest;
  selected: boolean;
  onOpen: (id: string) => void;
  onPeek: (id: string | null) => void;
}

export function PackSpine({ pack, selected, onOpen, onPeek }: Props) {
  const accent = accentOf(pack);
  const style = {
    '--spine': accent,
    '--spine-ink': inkFor(accent),
    '--spine-height': `${spineHeight(pack)}%`,
  } as CSSProperties;
  const primary = pack.genres[0];

  return (
    <li className="spine-slot">
      <button
        type="button"
        className="spine"
        style={style}
        aria-pressed={selected}
        aria-label={`${pack.name}, ${pack.genres.map((g) => GENRE_LABELS[g]).join(', ')}, ${pack.eras.length} eras`}
        aria-description={pack.tagline}
        onClick={() => onOpen(pack.id)}
        onMouseEnter={() => onPeek(pack.id)}
        onMouseLeave={() => onPeek(null)}
        onFocus={() => onPeek(pack.id)}
        onBlur={() => onPeek(null)}
      >
        <span className="spine-title">{pack.name}</span>
        <span className="spine-genre">{primary ? GENRE_LABELS[primary] : ''}</span>
        <span className="spine-eras" aria-hidden="true">
          {pack.eras.map((era) => (
            <span key={era.id} className="spine-era-band" />
          ))}
        </span>
      </button>
    </li>
  );
}
