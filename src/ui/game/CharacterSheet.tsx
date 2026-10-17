import type { Character } from '../../engine/character/character';
import type { Pack } from '../../engine/pack/schema';
import { sheetModel } from './sheetModel';

function Meter({
  label,
  value,
  max,
  short,
}: {
  label: string;
  value: number;
  max: number;
  short?: string;
}) {
  return (
    <div className="meter">
      <div className="meter-label">
        <span>{label}</span>
        <span className="meter-value">
          {value} / {max}
          {short ? ` ${short}` : ''}
        </span>
      </div>
      <div
        className="meter-track"
        role="meter"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={max}
        aria-valuenow={value}
      >
        <div className="meter-fill" style={{ width: `${max > 0 ? (value / max) * 100 : 0}%` }} />
      </div>
    </div>
  );
}

export function CharacterSheet({ pack, character }: { pack: Pack; character: Character }) {
  const m = sheetModel(pack, character);
  return (
    <section className="sheet" aria-label="Character sheet">
      <h2>{m.name}</h2>
      <p className="muted sheet-sub">
        {m.role}, {m.level}. {m.faction}. {m.era}.
      </p>

      <Meter label={m.health.label} value={m.health.value} max={m.health.max} />
      {m.power && (
        <Meter
          label={m.power.label}
          value={m.power.value}
          max={m.power.max}
          short={m.power.short}
        />
      )}
      <p className="sheet-money">{m.money}</p>

      <dl className="sheet-stats">
        {m.stats.map((s) => (
          <div key={s.id} title={s.description}>
            <dt>{s.name}</dt>
            <dd>{s.value}</dd>
          </div>
        ))}
      </dl>

      <h3>{m.terms.abilities}</h3>
      <ul className="plain-list">
        {m.abilities.map((a) => (
          <li key={a.id}>
            <strong>{a.name}</strong> <span className="muted">({a.cost})</span>
            <span className="small">{a.description}</span>
          </li>
        ))}
      </ul>

      <h3>{m.terms.inventory}</h3>
      <ul className="plain-list">
        {m.inventory.map((i) => (
          <li key={i.id} title={i.description}>
            {i.name}
            {i.count > 1 && <span className="muted"> ×{i.count}</span>}
          </li>
        ))}
        {m.inventory.length === 0 && <li className="muted">Empty.</li>}
      </ul>
    </section>
  );
}
