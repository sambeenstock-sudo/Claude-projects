import { useMemo, useState, type CSSProperties } from 'react';
import {
  createCharacter,
  deriveMaxHealth,
  deriveMaxPower,
  suggestName,
  type Character,
} from '../../engine/character/character';
import {
  baseAllocation,
  canLower,
  canRaise,
  finalStats,
  lower,
  POINT_BUY,
  pointsLeft,
  raise,
  recommendedAllocation,
  type StatBlock,
} from '../../engine/character/pointBuy';
import { factionOptions, findById, roleOptions } from '../../engine/pack/query';
import { STATS, type Pack } from '../../engine/pack/schema';
import { createRng } from '../../engine/rng';
import { formatCurrency, resolveTerms } from '../../engine/terms';
import { abilityCost } from '../game/sheetModel';
import { accentOf, inkFor } from '../library/spineStyle';

interface Props {
  pack: Pack;
  onCancel: () => void;
  onCreate: (character: Character, mode: PlayMode) => void;
}

export type PlayMode = 'story' | 'campaign';

const NO_FACTION = '';
const STANCE_LABEL = { heroic: 'Heroic', neutral: 'Neutral', villainous: 'Villainous' } as const;

export function CharacterCreation({ pack, onCancel, onCreate }: Props) {
  const terms = useMemo(() => resolveTerms(pack), [pack]);
  // Seeded once from the clock; every name suggestion goes through the RNG.
  const [rng] = useState(() => createRng(Date.now()));
  const [era, setEra] = useState(pack.eras[0]?.id ?? '');
  const [faction, setFaction] = useState<string | null | undefined>(undefined);
  const [roleId, setRoleId] = useState<string | undefined>(undefined);
  const [allocation, setAllocation] = useState<StatBlock>(baseAllocation);
  const [name, setName] = useState('');
  const [errors, setErrors] = useState<string[]>([]);

  const factions = factionOptions(pack, era);
  const factionValid = faction !== undefined && factions.some((f) => (f?.id ?? null) === faction);
  const roles = factionValid ? roleOptions(pack, era, faction) : [];
  const role = roles.find((r) => r.id === roleId);

  const chooseEra = (id: string) => {
    setEra(id);
    setErrors([]);
  };
  const chooseFaction = (id: string | null) => {
    setFaction(id);
    setErrors([]);
  };
  const chooseRole = (id: string) => {
    const r = findById(pack.roles, id);
    setRoleId(id);
    setErrors([]);
    if (r) {
      setAllocation(recommendedAllocation(r));
      if (!name) setName(suggestName(pack, r, rng));
    }
  };

  const begin = (mode: PlayMode) => {
    if (!role || !factionValid) return;
    const result = createCharacter(pack, {
      name,
      era,
      faction: faction ?? null,
      role: role.id,
      allocation,
    });
    if (result.ok) onCreate(result.character, mode);
    else setErrors(result.errors);
  };

  const stats = role ? finalStats(allocation, role) : allocation;
  const accent = accentOf(pack);
  const left = pointsLeft(allocation);

  return (
    <div
      className="screen create"
      style={{ '--spine': accent, '--spine-ink': inkFor(accent) } as CSSProperties}
    >
      <header className="screen-head">
        <button type="button" className="text-button" onClick={onCancel}>
          Back to library
        </button>
        <p className="screen-kicker">{pack.name}</p>
        <h1>Who are you?</h1>
      </header>

      <div className="create-body">
        <ol className="create-steps">
          <li>
            <fieldset>
              <legend>When</legend>
              <div className="option-grid">
                {pack.eras.map((e) => (
                  <label key={e.id} className="option">
                    <input
                      type="radio"
                      name="era"
                      checked={era === e.id}
                      onChange={() => chooseEra(e.id)}
                    />
                    <strong>{e.name}</strong>
                    <span>{e.description}</span>
                  </label>
                ))}
              </div>
            </fieldset>
          </li>

          <li>
            <fieldset>
              <legend>Who you serve</legend>
              <div className="option-grid">
                {factions.map((f) => (
                  <label key={f?.id ?? NO_FACTION} className="option">
                    <input
                      type="radio"
                      name="faction"
                      checked={factionValid && faction === (f?.id ?? null)}
                      onChange={() => chooseFaction(f?.id ?? null)}
                    />
                    <strong>{f ? f.name : 'No one'}</strong>
                    <span>
                      {f
                        ? f.description
                        : 'Go your own way. Only some roles can travel without a faction.'}
                    </span>
                    {f && <em className="option-note">{STANCE_LABEL[f.stance]}</em>}
                  </label>
                ))}
              </div>
            </fieldset>
          </li>

          <li>
            <fieldset disabled={!factionValid}>
              <legend>What you do</legend>
              {!factionValid && <p className="muted">Choose who you serve first.</p>}
              <div className="option-grid">
                {roles.map((r) => (
                  <label key={r.id} className="option">
                    <input
                      type="radio"
                      name="role"
                      checked={role?.id === r.id}
                      onChange={() => chooseRole(r.id)}
                    />
                    <strong>{r.name}</strong>
                    <span>{r.description}</span>
                    <em className="option-note">
                      {STATS.filter((s) => r.statBonuses[s])
                        .map((s) => `+${r.statBonuses[s]} ${terms.stats[s].name}`)
                        .join(', ')}
                      {r.usesPower && terms.power ? `. Wields ${terms.power.name}.` : ''}
                    </em>
                  </label>
                ))}
              </div>
            </fieldset>
          </li>

          <li>
            <fieldset disabled={!role}>
              <legend>Your strengths</legend>
              {!role ? (
                <p className="muted">Choose a role first.</p>
              ) : (
                <>
                  <p className="points-left" aria-live="polite">
                    <strong>{left}</strong> of {POINT_BUY.budget} points left.{' '}
                    <span className="muted">Raising a stat above 5 costs 2 points per step.</span>
                  </p>
                  <table className="point-buy">
                    <tbody>
                      {STATS.map((s) => {
                        const bonus = role.statBonuses[s] ?? 0;
                        return (
                          <tr key={s}>
                            <th scope="row">
                              {terms.stats[s].name}
                              <span className="muted">{terms.stats[s].description}</span>
                            </th>
                            <td className="stepper">
                              <button
                                type="button"
                                aria-label={`Lower ${terms.stats[s].name}`}
                                disabled={!canLower(allocation, s)}
                                onClick={() => setAllocation(lower(allocation, s))}
                              >
                                −
                              </button>
                              <output>{allocation[s]}</output>
                              <button
                                type="button"
                                aria-label={`Raise ${terms.stats[s].name}`}
                                disabled={!canRaise(allocation, s)}
                                onClick={() => setAllocation(raise(allocation, s))}
                              >
                                +
                              </button>
                            </td>
                            <td className="bonus">{bonus ? `+${bonus}` : ''}</td>
                            <td className="final" aria-label={`${terms.stats[s].name} total`}>
                              {stats[s]}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                  <button
                    type="button"
                    className="text-button"
                    onClick={() => setAllocation(recommendedAllocation(role))}
                  >
                    Use the recommended spread
                  </button>
                </>
              )}
            </fieldset>
          </li>

          <li>
            <fieldset disabled={!role}>
              <legend>Your name</legend>
              <div className="name-row">
                <input
                  type="text"
                  aria-label="Character name"
                  value={name}
                  maxLength={40}
                  onChange={(e) => setName(e.target.value)}
                />
                <button
                  type="button"
                  className="text-button"
                  onClick={() => role && setName(suggestName(pack, role, rng))}
                >
                  Suggest another
                </button>
              </div>
            </fieldset>
          </li>
        </ol>

        <aside className="create-summary" aria-label="Summary">
          {role ? (
            <>
              <h2>{name.trim() || 'Unnamed'}</h2>
              <p className="muted">
                {role.name}, {faction ? findById(pack.factions, faction)?.name : 'no faction'},{' '}
                {findById(pack.eras, era)?.name}
              </p>
              <dl className="facts">
                <div>
                  <dt>{terms.health}</dt>
                  <dd>{deriveMaxHealth(role, stats)}</dd>
                </div>
                {role.usesPower && terms.power && (
                  <div>
                    <dt>{terms.power.points}</dt>
                    <dd>{deriveMaxPower(role, stats)}</dd>
                  </div>
                )}
                <div>
                  <dt>Purse</dt>
                  <dd>{formatCurrency(terms, role.startingCurrency)}</dd>
                </div>
              </dl>
              <h3>{terms.abilities}</h3>
              <ul className="plain-list">
                {role.abilities.map((id) => {
                  const a = findById(pack.abilities, id);
                  return a ? (
                    <li key={id}>
                      <strong>{a.name}</strong>{' '}
                      <span className="muted">({abilityCost(a, terms)})</span>
                      <span className="small">{a.description}</span>
                    </li>
                  ) : null;
                })}
              </ul>
              <h3>{terms.inventory}</h3>
              <ul className="plain-list">
                {role.startingItems.map((id, i) => (
                  <li key={`${id}-${i}`}>{findById(pack.items, id)?.name ?? id}</li>
                ))}
                {role.startingItems.length === 0 && (
                  <li className="muted">Nothing but the clothes you stand in.</li>
                )}
              </ul>
            </>
          ) : (
            <p className="muted">Your character takes shape here as you choose.</p>
          )}

          {errors.length > 0 && (
            <ul className="form-errors" role="alert">
              {errors.map((e) => (
                <li key={e}>{e[0]?.toUpperCase() + e.slice(1)}.</li>
              ))}
            </ul>
          )}
          <div className="begin-group">
            <button
              type="button"
              className="begin"
              disabled={!role || left < 0}
              onClick={() => begin('campaign')}
            >
              Generate a campaign
            </button>
            <button
              type="button"
              className="text-button"
              disabled={!role || left < 0}
              onClick={() => begin('story')}
            >
              Play the story instead
            </button>
          </div>
        </aside>
      </div>
    </div>
  );
}
