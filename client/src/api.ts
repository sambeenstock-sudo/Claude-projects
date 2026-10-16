import type {
  CreateGameRequest,
  GameState,
  Universe,
  UniverseProfileResponse,
} from "@rpg/shared";

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  const body = await res.json().catch(() => null);
  if (!res.ok) throw new Error(body?.error ?? `Request failed (${res.status}).`);
  return body as T;
}

const post = <T>(path: string, data: unknown) => call<T>(path, { method: "POST", body: JSON.stringify(data) });

export const api = {
  listUniverses: () => call<Universe[]>("/universes"),
  addCustomUniverse: (name: string) => post<Universe>("/universes/custom", { name }),
  getProfile: (slug: string) => call<UniverseProfileResponse>(`/universes/${encodeURIComponent(slug)}/profile`),
  createGame: (req: CreateGameRequest) => post<GameState>("/games", req),
  getGame: (id: number) => call<GameState>(`/games/${id}`),
  takeAction: (id: number, action: string) => post<GameState>(`/games/${id}/actions`, { action }),
};
