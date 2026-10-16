import { describe, expect, it } from "vitest";
import { buildFakeProfile } from "../ai/fake.ts";
import { validateProfile } from "./validateProfile.ts";

const good = () => structuredClone(buildFakeProfile("Testverse"));

describe("validateProfile", () => {
  it("accepts a well-formed profile", () => {
    const result = validateProfile(good());
    expect(result.ok).toBe(true);
  });

  it("rejects non-objects and missing fields", () => {
    expect(validateProfile("nope").ok).toBe(false);
    const p: Record<string, unknown> = good();
    delete p.factions;
    const result = validateProfile(p);
    expect(result.ok).toBe(false);
    if (!result.ok) expect(result.errors.join()).toMatch(/factions/);
  });

  it("rejects an invalid canonConfidence", () => {
    expect(validateProfile({ ...good(), canonConfidence: "certain" }).ok).toBe(false);
  });

  it("enforces minimum list sizes", () => {
    const p = good();
    p.factions = p.factions.slice(0, 1);
    const result = validateProfile(p);
    expect(result.ok).toBe(false);
    if (!result.ok) expect(result.errors).toContain("factions: needs at least 3 entries, got 1");
  });

  it("rejects blank and oversized strings", () => {
    const p = good();
    p.locations[0]!.name = "   ";
    p.eras[0]!.summary = "x".repeat(5000);
    const result = validateProfile(p);
    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.errors).toContain("locations.0.name: must not be blank");
      expect(result.errors.some((e) => e.startsWith("eras.0.summary: longer than"))).toBe(true);
    }
  });

  it("rejects duplicate names within a list", () => {
    const p = good();
    p.canonCharacters[1]!.name = p.canonCharacters[0]!.name.toUpperCase();
    const result = validateProfile(p);
    expect(result.ok).toBe(false);
    if (!result.ok) expect(result.errors.join()).toMatch(/duplicate name/);
  });

  it("strips unknown keys such as numeric stats", () => {
    const result = validateProfile({ ...good(), playerHp: 100 });
    expect(result.ok).toBe(true);
    if (result.ok) expect("playerHp" in result.profile).toBe(false);
  });
});
