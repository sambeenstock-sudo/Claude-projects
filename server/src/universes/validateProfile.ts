import { UniverseProfileSchema, type UniverseProfile } from "@rpg/shared";

export type ValidationResult =
  | { ok: true; profile: UniverseProfile }
  | { ok: false; errors: string[] };

/** Minimum entries per list; the structured-output schema can't enforce these. */
export const MIN_COUNTS = {
  eras: 2,
  factions: 3,
  locations: 3,
  playableRoles: 3,
  canonCharacters: 3,
  "tone.keywords": 2,
  "powerSystem.rules": 1,
} as const;

const MAX_SHORT = 120; // names, types, periods
const MAX_LONG = 1200; // descriptions and summaries
const MAX_LIST = 25;

/**
 * Validates AI-generated profile data: schema shape first, then semantic rules
 * (minimum counts, length caps, no blank strings, unique names). Never trusts the
 * model's output just because it parsed as JSON.
 */
export function validateProfile(data: unknown): ValidationResult {
  const parsed = UniverseProfileSchema.safeParse(data);
  if (!parsed.success) {
    return {
      ok: false,
      errors: parsed.error.issues.map((i) => `${i.path.join(".") || "(root)"}: ${i.message}`),
    };
  }
  const p = parsed.data;
  const errors: string[] = [];

  const lists: Record<keyof typeof MIN_COUNTS, unknown[]> = {
    eras: p.eras,
    factions: p.factions,
    locations: p.locations,
    playableRoles: p.playableRoles,
    canonCharacters: p.canonCharacters,
    "tone.keywords": p.tone.keywords,
    "powerSystem.rules": p.powerSystem.rules,
  };
  for (const [path, list] of Object.entries(lists) as [keyof typeof MIN_COUNTS, unknown[]][]) {
    if (list.length < MIN_COUNTS[path]) errors.push(`${path}: needs at least ${MIN_COUNTS[path]} entries, got ${list.length}`);
    if (list.length > MAX_LIST) errors.push(`${path}: at most ${MAX_LIST} entries, got ${list.length}`);
  }

  checkStrings(p, "", errors);

  for (const key of ["eras", "factions", "locations", "playableRoles", "canonCharacters"] as const) {
    const seen = new Set<string>();
    for (const item of p[key]) {
      const n = item.name.trim().toLowerCase();
      if (seen.has(n)) errors.push(`${key}: duplicate name "${item.name}"`);
      seen.add(n);
    }
  }

  return errors.length ? { ok: false, errors } : { ok: true, profile: p };
}

const LONG_FIELDS = new Set(["summary", "description"]);

function checkStrings(value: unknown, path: string, errors: string[]): void {
  if (typeof value === "string") {
    const field = path.split(".").pop() ?? "";
    // Free-text fields and list items (rules, keywords...) get the long cap.
    const max = LONG_FIELDS.has(field) || /^\d+$/.test(field) ? MAX_LONG : MAX_SHORT;
    if (value.trim().length === 0) errors.push(`${path}: must not be blank`);
    else if (value.length > max) errors.push(`${path}: longer than ${max} characters`);
    return;
  }
  if (Array.isArray(value)) {
    value.forEach((v, i) => checkStrings(v, `${path}.${i}`, errors));
    return;
  }
  if (value && typeof value === "object") {
    for (const [k, v] of Object.entries(value)) checkStrings(v, path ? `${path}.${k}` : k, errors);
  }
}
