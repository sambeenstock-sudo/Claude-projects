import { useEffect, useRef, type CSSProperties } from 'react';
import { formatModifier } from '../../engine/dice';
import type { Pack } from '../../engine/pack/schema';
import { choiceViews, choose, combatAction, combatOptions } from '../../engine/scene/runner';
import type { GameState, LogLine } from '../../engine/scene/state';
import { resolveTerms } from '../../engine/terms';
import { accentOf, inkFor } from '../library/spineStyle';
import { CharacterSheet } from './CharacterSheet';
import { journal } from './journal';

interface Props {
  pack: Pack;
  state: GameState;
  onChange: (state: GameState) => void;
  onNewCharacter: () => void;
  onLibrary: () => void;
}

export function GameScreen({ pack, state, onChange, onNewCharacter, onLibrary }: Props) {
  const latest = useRef<HTMLHeadingElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const choices = choiceViews(pack, state);
  const accent = accentOf(pack);
  const lineCount = state.log.at(-1)?.lines.length ?? 0;

  // Move focus to the newest scene so keyboard and screen-reader users follow the story.
  useEffect(() => {
    latest.current?.focus({ preventScroll: true });
    latest.current?.scrollIntoView?.({ block: 'start', behavior: 'smooth' });
  }, [state.log.length, state.status]);

  // During a fight, keep the action panel in view as the log grows.
  useEffect(() => {
    if (state.combat) panel.current?.scrollIntoView?.({ block: 'nearest', behavior: 'smooth' });
  }, [lineCount, state.combat]);

  return (
    <div
      className="screen game"
      style={{ '--spine': accent, '--spine-ink': inkFor(accent) } as CSSProperties}
    >
      <header className="game-bar">
        <span className="game-title">{pack.name}</span>
        <span
          className="game-seed"
          title="Runs with the same seed and choices play out the same way"
        >
          Seed {state.seed}
        </span>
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
                {entry.lines.map((line, j) => (
                  <Line key={j} pack={pack} line={line} />
                ))}
              </section>
            );
          })}

          {state.status === 'playing' && state.combat && (
            <CombatPanel ref={panel} pack={pack} state={state} onChange={onChange} />
          )}

          {state.status === 'playing' && !state.combat && (
            <ul className="choices" aria-label="Choices">
              {choices.map((c) => (
                <li key={c.index}>
                  <button
                    type="button"
                    disabled={!c.available}
                    aria-describedby={c.available ? undefined : `why-${c.index}`}
                    onClick={() => onChange(choose(pack, state, c.index))}
                  >
                    <span>{c.text}</span>
                    {c.check && (
                      <span className="choice-tag">
                        {c.check.statName} against {c.check.difficulty},{' '}
                        {Math.round(c.check.chance * 100)}%
                      </span>
                    )}
                    {c.fight && <span className="choice-tag">Fight</span>}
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
          {state.campaign && (
            <section className="journal" aria-label="Quests">
              <h2>Quests</h2>
              <ol>
                {journal(state.campaign, state).map((q, i) => (
                  <li key={i} data-status={q.status}>
                    <strong>{q.title}</strong>
                    <span className="small">
                      {q.final ? `Final confrontation with ${q.boss}` : `Led by ${q.boss}`}
                    </span>
                  </li>
                ))}
              </ol>
            </section>
          )}
          <CharacterSheet pack={pack} character={state.character} />
        </aside>
      </div>
    </div>
  );
}

function Line({ pack, line }: { pack: Pack; line: LogLine }) {
  if (line.kind === 'check') {
    const stat = resolveTerms(pack).stats[line.stat].name;
    return (
      <div className={`log-check ${line.success ? 'success' : 'failure'}`}>
        <p className="dice">
          <span className="dice-roll" aria-hidden="true">
            {line.roll}
          </span>
          <span>
            {stat}: rolled {line.roll} {formatModifier(line.modifier)} ={' '}
            <strong>{line.total}</strong> against {line.difficulty}.{' '}
            <strong>{line.success ? 'Success' : 'Failure'}</strong>
          </span>
        </p>
        <p className="result">{line.text}</p>
      </div>
    );
  }
  if (line.kind === 'combat') {
    return (
      <p className={`log-combat by-${line.by}`}>
        {line.text}
        {line.enemyHealth !== undefined && <span className="delta enemy">{line.enemyHealth}</span>}
        {line.playerHealth !== undefined && (
          <span className={`delta ${line.playerHealth < 0 ? 'hurt' : 'heal'}`}>
            {line.playerHealth > 0 ? `+${line.playerHealth}` : line.playerHealth}
          </span>
        )}
      </p>
    );
  }
  return <p className="result">{line.text}</p>;
}

interface PanelProps {
  pack: Pack;
  state: GameState;
  onChange: (state: GameState) => void;
  ref: React.Ref<HTMLDivElement>;
}

function CombatPanel({ pack, state, onChange, ref }: PanelProps) {
  const combat = state.combat;
  if (!combat) return null;
  const { enemy } = combat;
  const options = combatOptions(pack, state);
  return (
    <div className="combat" ref={ref} role="group" aria-label={`Fighting ${enemy.name}`}>
      <div className="combat-head">
        <strong>{enemy.name}</strong>
        <span className="muted">Round {combat.round}</span>
      </div>
      <div
        className="meter-track enemy-track"
        role="meter"
        aria-label={`${enemy.name} health`}
        aria-valuemin={0}
        aria-valuemax={enemy.maxHealth}
        aria-valuenow={enemy.health}
      >
        <div
          className="meter-fill"
          style={{ width: `${(enemy.health / enemy.maxHealth) * 100}%` }}
        />
      </div>
      <ul className="combat-actions">
        {options.map((o, i) => (
          <li key={i}>
            <button
              type="button"
              disabled={!o.available}
              title={o.reason}
              onClick={() => onChange(combatAction(pack, state, o.action))}
            >
              <span>{o.label}</span>
              {(o.reason ?? o.detail) && <span className="choice-tag">{o.reason ?? o.detail}</span>}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
