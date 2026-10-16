import { useCallback, useEffect, useState } from "react";
import type { GameState } from "@rpg/shared";
import { api } from "../api.ts";
import { NarrationLog } from "./NarrationLog.tsx";
import { ActionInput } from "./ActionInput.tsx";
import { ErrorNote } from "./ErrorNote.tsx";

/** Renders server game state; every change comes back from the server, never computed here. */
export function GameScreen({ id }: { id: number }) {
  const [game, setGame] = useState<GameState | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    setError(null);
    api.getGame(id).then(setGame, (e: Error) => setError(e.message));
  }, [id]);
  useEffect(load, [load]);

  async function act(action: string): Promise<boolean> {
    setBusy(true);
    setError(null);
    try {
      setGame(await api.takeAction(id, action));
      return true;
    } catch (err) {
      setError((err as Error).message);
      return false;
    } finally {
      setBusy(false);
    }
  }

  if (!game) return error ? <ErrorNote message={error} onRetry={load} /> : <p className="muted">Loading your game…</p>;

  const { session, turns } = game;
  return (
    <section className="game">
      <header className="game-header">
        <a href={`#/universe/${encodeURIComponent(session.universeSlug)}`} className="back">World details</a>
        <p>
          {session.role}, {session.era}. Turn {session.turn}.
        </p>
      </header>
      <NarrationLog turns={turns} pending={busy} />
      {error && <ErrorNote message={error} />}
      <ActionInput disabled={busy} onSubmit={act} />
    </section>
  );
}
