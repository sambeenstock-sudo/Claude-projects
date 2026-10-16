import { PROFILE_SCHEMA_VERSION, type Genre, type Universe, type UniverseProfile } from "@rpg/shared";
import type { Db } from "../db/index.ts";
import type { ProfileGenerator } from "../ai/types.ts";
import { SEED_UNIVERSES } from "../catalog/seedUniverses.ts";
import { slugify } from "./slug.ts";
import { validateProfile } from "./validateProfile.ts";

export class HttpError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

interface UniverseRow {
  slug: string;
  name: string;
  genre: Genre;
  description: string;
  is_custom: number;
}

const toUniverse = (r: UniverseRow): Universe => ({
  slug: r.slug,
  name: r.name,
  genre: r.genre,
  description: r.description,
  isCustom: r.is_custom === 1,
});

/** Generation attempts per profile: the first, plus one retry with validation feedback. */
export const MAX_GENERATION_ATTEMPTS = 2;

export function createUniverseService(db: Db, generateProfile: ProfileGenerator) {
  const inFlight = new Map<string, Promise<UniverseProfile>>();

  const selectOne = db.prepare<[string], UniverseRow>("SELECT * FROM universes WHERE slug = ?");

  function seedCatalog(): void {
    const upsert = db.prepare(
      `INSERT INTO universes (slug, name, genre, description, is_custom) VALUES (?, ?, ?, ?, 0)
       ON CONFLICT(slug) DO UPDATE SET name = excluded.name, genre = excluded.genre, description = excluded.description`,
    );
    db.transaction(() => {
      for (const u of SEED_UNIVERSES) upsert.run(u.slug, u.name, u.genre, u.description);
    })();
  }

  function list(): Universe[] {
    return db
      .prepare<[], UniverseRow>("SELECT * FROM universes ORDER BY is_custom, genre, name")
      .all()
      .map(toUniverse);
  }

  function get(slug: string): Universe | null {
    const row = selectOne.get(slug);
    return row ? toUniverse(row) : null;
  }

  /** Finds an existing universe by slug, ignoring a leading "the". */
  function findBySlug(slug: string): Universe | null {
    const bare = slug.replace(/^the-/, "");
    return get(slug) ?? get(bare) ?? get(`the-${bare}`);
  }

  /** Adds a user-typed universe, or returns the existing entry if it's already known. */
  function addCustom(name: string): Universe {
    const slug = slugify(name);
    const existing = findBySlug(slug);
    if (existing) return existing;
    db.prepare(
      "INSERT INTO universes (slug, name, genre, description, is_custom) VALUES (?, ?, 'custom', ?, 1)",
    ).run(slug, name, `A custom universe: ${name}.`);
    return get(slug)!;
  }

  function cachedProfile(slug: string): UniverseProfile | null {
    const row = db
      .prepare<[string, number], { profile_json: string }>(
        "SELECT profile_json FROM universe_profiles WHERE slug = ? AND schema_version = ?",
      )
      .get(slug, PROFILE_SCHEMA_VERSION);
    if (!row) return null;
    const result = validateProfile(JSON.parse(row.profile_json));
    return result.ok ? result.profile : null;
  }

  async function generateAndStore(universe: Universe): Promise<UniverseProfile> {
    let feedback: string[] | undefined;
    for (let attempt = 1; attempt <= MAX_GENERATION_ATTEMPTS; attempt++) {
      const result = await generateProfile(universe, feedback);
      if (!result.ok) throw new HttpError(502, result.reason);

      const validation = validateProfile(result.data);
      if (validation.ok) {
        db.prepare(
          `INSERT INTO universe_profiles (slug, profile_json, schema_version, model) VALUES (?, ?, ?, ?)
           ON CONFLICT(slug) DO UPDATE SET profile_json = excluded.profile_json,
             schema_version = excluded.schema_version, model = excluded.model, created_at = datetime('now')`,
        ).run(universe.slug, JSON.stringify(validation.profile), PROFILE_SCHEMA_VERSION, result.model);
        return validation.profile;
      }
      feedback = validation.errors.slice(0, 20);
    }
    throw new HttpError(502, "The generated universe profile failed validation. Please try again.");
  }

  /** Returns the cached profile, generating it (once, even under concurrent requests) if missing. */
  async function getProfile(slug: string): Promise<UniverseProfile> {
    const universe = get(slug);
    if (!universe) throw new HttpError(404, `Unknown universe "${slug}".`);

    const cached = cachedProfile(slug);
    if (cached) return cached;

    const pending = inFlight.get(slug);
    if (pending) return pending;

    const promise = generateAndStore(universe).finally(() => inFlight.delete(slug));
    inFlight.set(slug, promise);
    return promise;
  }

  return { seedCatalog, list, get, addCustom, getProfile };
}

export type UniverseService = ReturnType<typeof createUniverseService>;
