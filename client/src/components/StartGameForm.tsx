import { useState, type FormEvent } from "react";
import type { UniverseProfile } from "@rpg/shared";
import { api } from "../api.ts";
import { ErrorNote } from "./ErrorNote.tsx";

interface Props {
  profile: UniverseProfile;
  slug: string;
  onStarted: (id: number) => void;
}

export function StartGameForm({ profile, slug, onStarted }: Props) {
  const [role, setRole] = useState(profile.playableRoles[0]?.name ?? "");
  const [era, setEra] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const roleInfo = profile.playableRoles.find((r) => r.name === role);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const game = await api.createGame({ universeSlug: slug, role, era: era || undefined });
      onStarted(game.session.id);
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  }

  return (
    <form className="start-form" onSubmit={submit}>
      <h2>Who are you here?</h2>
      <label>
        Role
        <select value={role} onChange={(e) => setRole(e.target.value)}>
          {profile.playableRoles.map((r) => (
            <option key={r.name}>{r.name}</option>
          ))}
        </select>
      </label>
      {roleInfo && <p className="muted">{roleInfo.description}</p>}
      <label>
        Era
        <select value={era} onChange={(e) => setEra(e.target.value)}>
          <option value="">{roleInfo?.suggestedEra ? `Suggested: ${roleInfo.suggestedEra}` : "Let the game master choose"}</option>
          {profile.eras.map((e) => (
            <option key={e.name} value={e.name}>
              {e.name} ({e.period})
            </option>
          ))}
        </select>
      </label>
      <button type="submit" className="primary" disabled={busy}>
        {busy ? "Setting the scene…" : "Begin adventure"}
      </button>
      {error && <ErrorNote message={error} />}
    </form>
  );
}
