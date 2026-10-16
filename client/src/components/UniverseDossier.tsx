import { useCallback, useEffect, useState } from "react";
import type { UniverseProfileResponse } from "@rpg/shared";
import { api } from "../api.ts";
import { ProfileSummary } from "./ProfileSummary.tsx";
import { StartGameForm } from "./StartGameForm.tsx";
import { ErrorNote } from "./ErrorNote.tsx";

/** Loads (generating on first visit) a universe profile and lets the player start a game. */
export function UniverseDossier({ slug, onStarted }: { slug: string; onStarted: (id: number) => void }) {
  const [data, setData] = useState<UniverseProfileResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    setError(null);
    api.getProfile(slug).then(setData, (e: Error) => setError(e.message));
  }, [slug]);

  useEffect(load, [load]);

  if (error) return <ErrorNote message={error} onRetry={load} />;
  if (!data) {
    return (
      <div className="loading-world" aria-live="polite">
        <p>Charting this world…</p>
        <p className="muted">The first visit to a world takes a little while. After that it opens instantly.</p>
      </div>
    );
  }

  return (
    <article className="dossier">
      <a href="#/" className="back">Back to the library</a>
      <ProfileSummary universe={data.universe} profile={data.profile} />
      <StartGameForm profile={data.profile} slug={slug} onStarted={onStarted} />
    </article>
  );
}
