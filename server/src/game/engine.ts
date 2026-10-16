import { ACTION_MAX_LENGTH, type CreateGameRequest, type GameState, type UniverseProfile } from "@rpg/shared";
import type { Narrator } from "../ai/types.ts";
import { HttpError, type UniverseService } from "../universes/service.ts";
import type { SessionRepo } from "./sessionRepo.ts";

/** Trims and validates a player action. Throws 400 if empty or too long. */
export function normalizeAction(raw: unknown): string {
  if (typeof raw !== "string") throw new HttpError(400, "Action must be text.");
  const action = raw.trim();
  if (!action) throw new HttpError(400, "Action must not be empty.");
  if (action.length > ACTION_MAX_LENGTH) {
    throw new HttpError(400, `Action must be at most ${ACTION_MAX_LENGTH} characters.`);
  }
  return action;
}

const sameName = (a: string, b: string) => a.trim().toLowerCase() === b.trim().toLowerCase();

/**
 * Picks the role and era for a new game from the profile. Requested values must
 * exist in the profile; otherwise sensible defaults are chosen by the server.
 */
export function resolveRoleAndEra(
  profile: UniverseProfile,
  requested: { role?: string; era?: string },
): { role: string; era: string } {
  const role = requested.role
    ? profile.playableRoles.find((r) => sameName(r.name, requested.role!))
    : profile.playableRoles[0];
  if (!role) throw new HttpError(400, `Unknown role "${requested.role}" for ${profile.name}.`);

  const era = requested.era
    ? profile.eras.find((e) => sameName(e.name, requested.era!))
    : (profile.eras.find((e) => role.suggestedEra && sameName(e.name, role.suggestedEra)) ?? profile.eras[0]);
  if (!era) throw new HttpError(400, `Unknown era "${requested.era}" for ${profile.name}.`);

  return { role: role.name, era: era.name };
}

export function createGameEngine(universes: UniverseService, sessions: SessionRepo, narrate: Narrator) {
  const busy = new Set<number>();

  function state(id: number): GameState {
    const session = sessions.get(id);
    if (!session) throw new HttpError(404, `No game with id ${id}.`);
    return { session, turns: sessions.turns(id) };
  }

  function narrationFailure(result: { reason: "refusal" | "error"; message: string }): HttpError {
    return new HttpError(result.reason === "refusal" ? 422 : 502, result.message);
  }

  async function createGame(req: CreateGameRequest): Promise<GameState> {
    const universe = universes.get(req.universeSlug);
    if (!universe) throw new HttpError(404, `Unknown universe "${req.universeSlug}".`);
    const profile = await universes.getProfile(universe.slug);
    const { role, era } = resolveRoleAndEra(profile, req);

    const result = await narrate({ universe, profile, role, era, history: [], action: null });
    if (!result.ok) throw narrationFailure(result);

    const session = sessions.create(universe.slug, role, era, result.text);
    return state(session.id);
  }

  /** Runs one player turn. The turn counter only advances when narration succeeds. */
  async function takeTurn(id: number, rawAction: unknown): Promise<GameState> {
    const action = normalizeAction(rawAction);
    const session = sessions.get(id);
    if (!session) throw new HttpError(404, `No game with id ${id}.`);
    if (busy.has(id)) throw new HttpError(409, "The game master is still narrating the previous action.");

    busy.add(id);
    try {
      const universe = universes.get(session.universeSlug)!;
      const profile = await universes.getProfile(universe.slug);
      const history = sessions.turns(id);
      const result = await narrate({
        universe, profile, role: session.role, era: session.era, history, action,
      });
      if (!result.ok) throw narrationFailure(result);
      if (!sessions.appendTurn(id, session.turn, action, result.text)) {
        throw new HttpError(409, "The game changed while narrating. Reload and try again.");
      }
      return state(id);
    } finally {
      busy.delete(id);
    }
  }

  return { createGame, takeTurn, state };
}

export type GameEngine = ReturnType<typeof createGameEngine>;
