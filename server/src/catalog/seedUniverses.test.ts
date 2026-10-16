import { describe, expect, it } from "vitest";
import { SEED_UNIVERSES } from "./seedUniverses.ts";
import { slugify } from "../universes/slug.ts";

describe("seed catalog", () => {
  it("has about 30 universes", () => {
    expect(SEED_UNIVERSES.length).toBeGreaterThanOrEqual(28);
    expect(SEED_UNIVERSES.length).toBeLessThanOrEqual(35);
  });

  it("covers every catalog genre", () => {
    const genres = new Set(SEED_UNIVERSES.map((u) => u.genre));
    expect([...genres].sort()).toEqual(["fantasy", "game", "sci-fi", "superhero"]);
  });

  it("has unique, well-formed slugs and non-empty descriptions", () => {
    const slugs = SEED_UNIVERSES.map((u) => u.slug);
    expect(new Set(slugs).size).toBe(slugs.length);
    for (const u of SEED_UNIVERSES) {
      expect(slugify(u.slug)).toBe(u.slug);
      expect(u.description.length).toBeGreaterThan(20);
    }
  });
});
