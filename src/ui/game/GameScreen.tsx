import { useEffect, useRef, type CSSProperties } from 'react';
import type { Pack } from '../../engine/pack/schema';
import { choiceViews, choose } from '../../engine/scene/runner';
import type { GameState } from '../../engine/scene/state';
import { accentOf, inkFor } from '../library/spineStyle';
import { CharacterSheet } from './CharacterSheet';

interface Props {
  pack: Pack;
  state: GameState;
  onChange: (state: GameState) => void;
  onNewCharacter: () => void;
  onLibrary: () => void;
}

export function GameScreen({ pack, state, onChange, onNewCharacter, onLibrary }: Props) {
  const latest = useRef<HTMLHeadingElement>(null);
  const choices = choiceViews(pack, state);
  const accent = accentOf(pack);

  // Move focus to the newest scene so keyboard and screen-reader users follow the story.
  useEffect(() => {
    latest.current?.focus({ preventScroll: true });
    latest.current?.scrollIntoView?.({ block: 'start', behavior: 'smooth' });
  }, [state.log.length, state.status]);

  return (
    <div
      className="screen game"
      style={{ '--spine': accent, '--spine-ink': inkFor(accent) } as CSSProperties}
    >
      <header className="game-bar">
        <span className="game-title">{pack.name}</span>
        <button type="button" className="text-button" onClick={onLibrary}>
          Leave adventure
        </button>
      </header>

      <div className="game-body">
        <article className="story" aria-live="polite">
          {state.log.map((entry, i) => {
            const isCurrent = i === state.log.length - 1;
            return (
              <section key={i} className={isCurrent ? 'scene current' : 'scene past'}>
                <h2 ref={isCurrent ? latest : undefined} tabIndex={-1}>
                  {entry.title}
                </h2>
                {entry.paragraphs.map((p, j) => (
                  <p key={j}>{p}</p>
                ))}
                {entry.choice && <p className="chosen">{entry.choice}</p>}
                {entry.result && <p className="result">{entry.result}</p>}
              </section>
            );
          })}

          {state.status === 'playing' && (
            <ul className="choices" aria-label="Choices">
              {choices.map((c) => (
                <li key={c.index}>
                  <button
                    type="button"
                    disabled={!c.available}
                    aria-describedby={c.available ? undefined : `why-${c.index}`}
                    onClick={() => onChange(choose(pack, state, c.index))}
                  >
                    {c.text}
                  </button>
                  {!c.available && (
                    <span id={`why-${c.index}`} className="locked-reason">
                      {c.reasons.join('. ')}
                    </span>
                  )}
                </li>
              ))}
            </ul>
          )}

          {state.status !== 'playing' && (
            <section className="ending" role="status">
              <h2>{state.status === 'defeated' ? 'Your story ends here' : 'The end'}</h2>
              <p>
                {state.status === 'defeated'
                  ? `${state.character.name} has fallen. Every legend has a few of these.`
                  : `${state.character.name}'s tale is told, for now.`}
              </p>
              <div className="ending-actions">
                <button type="button" className="begin" onClick={onNewCharacter}>
                  Play again
                </button>
                <button type="button" className="text-button" onClick={onLibrary}>
                  Choose another universe
                </button>
              </div>
            </section>
          )}
        </article>

        <aside className="sheet-wrap">
          <CharacterSheet pack={pack} character={state.character} />
        </aside>
      </div>
    </div>
  );
}
