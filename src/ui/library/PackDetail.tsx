import { useEffect, useRef, useState, type CSSProperties } from 'react';
import { GENRE_LABELS, STATS, type Manifest, type Pack } from '../../engine/pack/schema';
import { resolveTerms } from '../../engine/terms';
import { formatPackError } from '../../engine/pack/validate';
import { loadFullPack } from '../../content/loadPacks';
import { accentOf, inkFor } from './spineStyle';

interface Props {
  manifest: Manifest;
  onClose: () => void;
  onBegin: (pack: Pack) => void;
}

type State =
  | { status: 'loading' }
  | { status: 'ready'; pack: Pack }
  | { status: 'invalid'; messages: string[] };

const STANCE_LABEL = { heroic: 'Heroic', neutral: 'Neutral', villainous: 'Villainous' } as const;

export function PackDetail({ manifest, onClose, onBegin }: Props) {
  const [state, setState] = useState<State>({ status: 'loading' });
  const closeRef = useRef<HTMLButtonElement>(null);
  const accent = accentOf(manifest);

  useEffect(() => {
    // The parent keys this component by pack id, so state starts fresh for each pack.
    let cancelled = false;
    loadFullPack(manifest.id).then((result) => {
      if (cancelled) return;
      setState(
        result.ok
          ? { status: 'ready', pack: result.value }
          : { status: 'invalid', messages: result.errors.map(formatPackError) },
      );
    });
    return () => {
      cancelled = true;
    };
  }, [manifest.id]);

  useEffect(() => {
    closeRef.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [manifest.id, onClose]);

  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <aside
        className="drawer"
        role="dialog"
        aria-modal="true"
        aria-labelledby="detail-title"
        onClick={(e) => e.stopPropagation()}
        style={{ '--spine': accent, '--spine-ink': inkFor(accent) } as CSSProperties}
      >
        <header className="drawer-head">
          <button ref={closeRef} type="button" className="drawer-close" onClick={onClose}>
            Back to shelf
          </button>
          <h2 id="detail-title">{manifest.name}</h2>
          <p className="drawer-genres">
            {manifest.genres.map((g) => (
              <span key={g} className="genre-tag">
                {GENRE_LABELS[g]}
              </span>
            ))}
          </p>
          <p className="drawer-tagline">{manifest.tagline}</p>
        </header>

        <div className="drawer-body">
          <p>{manifest.description}</p>

          <dl className="facts">
            <div>
              <dt>Money</dt>
              <dd>
                {manifest.currency.plural}
                {manifest.currency.symbol ? ` (${manifest.currency.symbol})` : ''}
              </dd>
            </div>
            <div>
              <dt>Powers</dt>
              <dd>
                {manifest.powerResource
                  ? `${manifest.powerResource.name} (${manifest.powerResource.short})`
                  : 'None. Steel and wits only.'}
              </dd>
            </div>
          </dl>

          <section>
            <h3>Eras</h3>
            <ol className="era-list">
              {manifest.eras.map((era) => (
                <li key={era.id}>
                  <strong>{era.name}</strong>
                  <span>{era.description}</span>
                </li>
              ))}
            </ol>
          </section>

          {state.status === 'loading' && <p className="muted">Opening the book…</p>}

          {state.status === 'invalid' && (
            <section className="pack-errors" role="alert">
              <h3>This pack has problems</h3>
              <p>Fix these in the pack's YAML files, then run npm run validate:packs.</p>
              <ul>
                {state.messages.map((m) => (
                  <li key={m}>{m}</li>
                ))}
              </ul>
            </section>
          )}

          {state.status === 'ready' && <PackContents pack={state.pack} />}
        </div>

        <footer className="drawer-foot">
          <button
            type="button"
            className="begin"
            disabled={state.status !== 'ready'}
            onClick={() => state.status === 'ready' && onBegin(state.pack)}
          >
            Create a character
          </button>
        </footer>
      </aside>
    </div>
  );
}

function PackContents({ pack }: { pack: Pack }) {
  const factions = new Map(pack.factions.map((f) => [f.id, f.name]));
  const eras = new Map(pack.eras.map((e) => [e.id, e.name]));
  const terms = resolveTerms(pack);
  return (
    <>
      <section>
        <h3>Who you can play</h3>
        <ul className="role-list">
          {pack.roles.map((role) => (
            <li key={role.id}>
              <div className="role-head">
                <strong>{role.name}</strong>
                {role.usesPower && pack.powerResource && (
                  <span className="role-power">Uses {pack.powerResource.name}</span>
                )}
              </div>
              <p>{role.description}</p>
              <p className="role-meta">
                {role.factions
                  ? `${role.factions.map((f) => factions.get(f)).join(' or ')}. `
                  : 'Any faction, or none. '}
                {role.eras
                  ? `Only in ${role.eras.map((e) => eras.get(e)).join(' and ')}.`
                  : 'Every era.'}
              </p>
              <p className="stat-row">
                {STATS.filter((s) => role.statBonuses[s]).map((s) => (
                  <span key={s}>
                    +{role.statBonuses[s]} {terms.stats[s].name}
                  </span>
                ))}
              </p>
            </li>
          ))}
        </ul>
      </section>

      {pack.factions.length > 0 && (
        <section>
          <h3>Powers that be</h3>
          <ul className="faction-list">
            {pack.factions.map((f) => (
              <li key={f.id} data-stance={f.stance}>
                <strong>{f.name}</strong>
                <span className="stance">{STANCE_LABEL[f.stance]}</span>
                <p>{f.description}</p>
              </li>
            ))}
          </ul>
        </section>
      )}

      <p className="muted">
        {pack.locations.length} places to visit, {pack.enemies.length} kinds of foe and{' '}
        {pack.items.length} items to find.
      </p>
    </>
  );
}
