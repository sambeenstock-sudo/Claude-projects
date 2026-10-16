import type { Universe, UniverseProfile } from "@rpg/shared";

export type GenerationResult =
  | { ok: true; data: unknown; model: string }
  | { ok: false; reason: string };

/** Asks the model for a raw universe profile. Output is untrusted until validated. */
export type ProfileGenerator = (universe: Universe, feedback?: string[]) => Promise<GenerationResult>;

export interface NarrationTurn {
  playerAction: string | null;
  narration: string;
}

export interface NarrationInput {
  universe: Universe;
  profile: UniverseProfile;
  role: string;
  era: string;
  history: NarrationTurn[];
  /** null for the opening scene. */
  action: string | null;
}

export type NarrationResult =
  | { ok: true; text: string }
  | { ok: false; reason: "refusal" | "error"; message: string };

/** Produces prose only. Narration never changes game state or numbers. */
export type Narrator = (input: NarrationInput) => Promise<NarrationResult>;

export interface AiServices {
  generateProfile: ProfileGenerator;
  narrate: Narrator;
}
