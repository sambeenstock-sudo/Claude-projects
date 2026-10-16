import type { Universe, UniverseProfile } from "@rpg/shared";

function NamedList({ title, items }: { title: string; items: { name: string; description: string }[] }) {
  return (
    <section>
      <h3>{title}</h3>
      <dl className="named-list">
        {items.map((i) => (
          <div key={i.name}>
            <dt>{i.name}</dt>
            <dd>{i.description}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

export function ProfileSummary({ universe, profile }: { universe: Universe; profile: UniverseProfile }) {
  return (
    <div className="profile" data-genre={universe.genre}>
      <h1>{profile.name}</h1>
      <p className="tone">{profile.tone.summary}</p>
      {profile.canonConfidence === "low" && (
        <p className="caution">The game master knows little canon for this world and will improvise more than usual.</p>
      )}
      <section className="power">
        <h3>{profile.powerSystem.name}</h3>
        <p>{profile.powerSystem.description}</p>
      </section>
      <div className="profile-columns">
        <NamedList title="Factions" items={profile.factions} />
        <NamedList title="Places" items={profile.locations} />
        <NamedList
          title="People you may meet"
          items={profile.canonCharacters.map((c) => ({ name: c.name, description: `${c.role}. ${c.description}` }))}
        />
      </div>
    </div>
  );
}
