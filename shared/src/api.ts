import type { UniverseProfile } from "./universeProfile.ts";

export const GENRES = ["sci-fi", "fantasy", "superhero", "game", "custom"] as const;
export type Genre = (typeof GENRES)[number];

export interface Universe {
  slug: string;
  name: string;
  genre: Genre;
  description: string;
  isCustom: boolean;
}

export interface UniverseProfileResponse {
  universe: Universe;
  profile: UniverseProfile;
}

export interface Turn {
  turnNumber: number;
  playerAction: string | null;
  narration: string;
}

export interface GameSession {
  id: number;
  universeSlug: string;
  role: string;
  era: string;
  turn: number;
}

export interface GameState {
  session: GameSession;
  turns: Turn[];
}

export interface CreateGameRequest {
  universeSlug: string;
  role?: string;
  era?: string;
}

export interface ActionRequest {
  action: string;
}

export interface ApiError {
  error: string;
}

export const ACTION_MAX_LENGTH = 500;
export const CUSTOM_NAME_MIN_LENGTH = 2;
export const CUSTOM_NAME_MAX_LENGTH = 80;
