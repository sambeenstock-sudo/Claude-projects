import { describe, expect, it } from "vitest";
import { normalizeCustomName, slugify } from "./slug.ts";

describe("slugify", () => {
  it("lower-cases and hyphenates", () => {
    expect(slugify("The Lord of the Rings!")).toBe("the-lord-of-the-rings");
  });
  it("strips accents and handles ampersands", () => {
    expect(slugify("Pokémon: Red & Blue")).toBe("pokemon-red-and-blue");
  });
  it("trims leading/trailing separators", () => {
    expect(slugify("  --Star   Wars--  ")).toBe("star-wars");
  });
});

describe("normalizeCustomName", () => {
  it("collapses whitespace", () => {
    expect(normalizeCustomName("  The   Stormlight  Archive ")).toBe("The Stormlight Archive");
  });
  it("rejects non-strings, too short, too long, and symbol-only names", () => {
    expect(normalizeCustomName(42)).toBeNull();
    expect(normalizeCustomName("x")).toBeNull();
    expect(normalizeCustomName("a".repeat(81))).toBeNull();
    expect(normalizeCustomName("!!!")).toBeNull();
  });
});
