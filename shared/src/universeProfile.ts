import { z } from "zod";

/**
 * Shape Claude must return for a universe profile. Kept free of length/count
 * constraints so it converts cleanly to a structured-output JSON schema; the
 * semantic rules (minimum counts, length caps, uniqueness) live in
 * server/src/universes/validateProfile.ts.
 *
 * Purely descriptive: no numeric stats. The AI never sets game numbers.
 */
export const UniverseProfileSchema = z.object({
  name: z.string().describe("Canonical name of the universe"),
  canonConfidence: z
    .enum(["high", "medium", "low"])
    .describe("How well-established and familiar this universe's canon is"),
  tone: z.object({
    summary: z.string(),
    keywords: z.array(z.string()),
  }),
  eras: z.array(
    z.object({
      name: z.string(),
      period: z.string().describe("In-universe dating, e.g. '19 BBY - 0 BBY'"),
      summary: z.string(),
    }),
  ),
  factions: z.array(
    z.object({
      name: z.string(),
      alignment: z.string().describe("e.g. heroic, villainous, neutral, ambiguous"),
      description: z.string(),
    }),
  ),
  locations: z.array(
    z.object({
      name: z.string(),
      type: z.string().describe("e.g. planet, city, school, starship"),
      description: z.string(),
    }),
  ),
  powerSystem: z.object({
    name: z.string().describe("e.g. 'The Force', 'Magic', 'Superpowers', 'Technology'"),
    description: z.string(),
    rules: z.array(z.string()),
    limitations: z.array(z.string()),
  }),
  playableRoles: z.array(
    z.object({
      name: z.string(),
      description: z.string(),
      suggestedEra: z.string().nullable(),
    }),
  ),
  canonCharacters: z.array(
    z.object({
      name: z.string(),
      role: z.string(),
      era: z.string().nullable(),
      description: z.string(),
    }),
  ),
});

export type UniverseProfile = z.infer<typeof UniverseProfileSchema>;

/** Bump when the profile shape changes so stale cached profiles get regenerated. */
export const PROFILE_SCHEMA_VERSION = 1;
