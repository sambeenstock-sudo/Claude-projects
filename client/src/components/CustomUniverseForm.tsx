import { useState, type FormEvent } from "react";
import { CUSTOM_NAME_MAX_LENGTH } from "@rpg/shared";
import { api } from "../api.ts";
import { ErrorNote } from "./ErrorNote.tsx";

export function CustomUniverseForm({ onAdded }: { onAdded: (slug: string) => void }) {
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const universe = await api.addCustomUniverse(name);
      onAdded(universe.slug);
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  }

  return (
    <form className="custom-form" onSubmit={submit}>
      <label htmlFor="custom-name">Not on the shelves? Name any fictional universe.</label>
      <div className="row">
        <input
          id="custom-name"
          value={name}
          maxLength={CUSTOM_NAME_MAX_LENGTH}
          placeholder="e.g. The Hunger Games, Stargate, Hollow Knight"
          onChange={(e) => setName(e.target.value)}
        />
        <button type="submit" className="primary" disabled={busy || name.trim().length < 2}>
          {busy ? "Adding…" : "Add world"}
        </button>
      </div>
      {error && <ErrorNote message={error} />}
    </form>
  );
}
