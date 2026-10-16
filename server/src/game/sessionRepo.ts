import type { GameSession, Turn } from "@rpg/shared";
import type { Db } from "../db/index.ts";

interface SessionRow {
  id: number;
  universe_slug: string;
  role: string;
  era: string;
  turn: number;
}

interface TurnRow {
  turn_number: number;
  player_action: string | null;
  narration: string;
}

const toSession = (r: SessionRow): GameSession => ({
  id: r.id,
  universeSlug: r.universe_slug,
  role: r.role,
  era: r.era,
  turn: r.turn,
});

export function createSessionRepo(db: Db) {
  return {
    /** Creates a session together with its opening scene (turn 0). */
    create(universeSlug: string, role: string, era: string, openingNarration: string): GameSession {
      return db.transaction(() => {
        const { lastInsertRowid } = db
          .prepare("INSERT INTO game_sessions (universe_slug, role, era, turn) VALUES (?, ?, ?, 0)")
          .run(universeSlug, role, era);
        const id = Number(lastInsertRowid);
        db.prepare("INSERT INTO turns (session_id, turn_number, player_action, narration) VALUES (?, 0, NULL, ?)")
          .run(id, openingNarration);
        return this.get(id)!;
      })();
    },

    get(id: number): GameSession | null {
      const row = db.prepare<[number], SessionRow>("SELECT * FROM game_sessions WHERE id = ?").get(id);
      return row ? toSession(row) : null;
    },

    turns(sessionId: number): Turn[] {
      return db
        .prepare<[number], TurnRow>(
          "SELECT turn_number, player_action, narration FROM turns WHERE session_id = ? ORDER BY turn_number",
        )
        .all(sessionId)
        .map((r) => ({ turnNumber: r.turn_number, playerAction: r.player_action, narration: r.narration }));
    },

    /**
     * Records a completed turn and advances the counter atomically. `expectedTurn`
     * guards against a stale write; returns false if the session moved on.
     */
    appendTurn(sessionId: number, expectedTurn: number, action: string, narration: string): boolean {
      return db.transaction(() => {
        const next = expectedTurn + 1;
        const { changes } = db
          .prepare("UPDATE game_sessions SET turn = ? WHERE id = ? AND turn = ?")
          .run(next, sessionId, expectedTurn);
        if (changes === 0) return false;
        db.prepare("INSERT INTO turns (session_id, turn_number, player_action, narration) VALUES (?, ?, ?, ?)")
          .run(sessionId, next, action, narration);
        return true;
      })();
    },
  };
}

export type SessionRepo = ReturnType<typeof createSessionRepo>;
