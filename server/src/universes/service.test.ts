import { beforeEach, describe, expect, it, vi } from "vitest";
import { openDb, type Db } from "../db/index.ts";
import { buildFakeProfile } from "../ai/fake.ts";
import type { ProfileGenerator } from "../ai/types.ts";
import { createUniverseService, HttpError } from "./service.ts";

let db: Db;
beforeEach(() => {
  db = openDb(":memory:");
});

function setup(generator: ProfileGenerator) {
  const gen = vi.fn(generator);
  const service = createUniverseService(db, gen);
  service.seedCatalog();
  return { service, gen };
}

const okGenerator: ProfileGenerator = async (u) => ({ ok: true, data: buildFakeProfile(u.name), model: "test" });

describe("universe catalog", () => {
  it("seeds idempotently", () => {
    const { service } = setup(okGenerator);
    const count = service.list().length;
    service.seedCatalog();
    expect(service.list().length).toBe(count);
    expect(service.get("star-wars")?.name).toBe("Star Wars");
  });

  it("adds a custom universe once and reuses it", () => {
    const { service } = setup(okGenerator);
    const a = service.addCustom("Stargate SG-1");
    const b = service.addCustom("stargate   sg 1");
    expect(a).toMatchObject({ slug: "stargate-sg-1", genre: "custom", isCustom: true });
    expect(b.slug).toBe(a.slug);
  });

  it("maps a typed name onto an existing catalog entry", () => {
    const { service } = setup(okGenerator);
    expect(service.addCustom("Lord of the Rings").slug).toBe("lord-of-the-rings");
    expect(service.addCustom("The Witcher").slug).toBe("the-witcher");
    expect(service.addCustom("Witcher").slug).toBe("the-witcher");
  });
});

describe("getProfile", () => {
  it("generates on a miss and serves from cache afterwards", async () => {
    const { service, gen } = setup(okGenerator);
    const first = await service.getProfile("dune");
    const second = await service.getProfile("dune");
    expect(first.name).toBe("Dune");
    expect(second).toEqual(first);
    expect(gen).toHaveBeenCalledTimes(1);
  });

  it("survives a restart: cache lives in SQLite, not memory", async () => {
    const { service } = setup(okGenerator);
    await service.getProfile("dune");
    const { service: fresh, gen } = setup(okGenerator);
    await fresh.getProfile("dune");
    expect(gen).not.toHaveBeenCalled();
  });

  it("dedupes concurrent generation for the same universe", async () => {
    const { service, gen } = setup(async (u) => {
      await new Promise((r) => setTimeout(r, 10));
      return { ok: true, data: buildFakeProfile(u.name), model: "test" };
    });
    const [a, b] = await Promise.all([service.getProfile("halo"), service.getProfile("halo")]);
    expect(a).toEqual(b);
    expect(gen).toHaveBeenCalledTimes(1);
  });

  it("retries once with validation feedback, then caches the valid result", async () => {
    const { service, gen } = setup(async (u, feedback) =>
      feedback
        ? { ok: true, data: buildFakeProfile(u.name), model: "test" }
        : { ok: true, data: { ...buildFakeProfile(u.name), factions: [] }, model: "test" },
    );
    await service.getProfile("fallout");
    expect(gen).toHaveBeenCalledTimes(2);
    expect(gen.mock.calls[1]![1]).toEqual(expect.arrayContaining([expect.stringMatching(/^factions:/)]));
  });

  it("does not cache invalid output", async () => {
    const { service, gen } = setup(async () => ({ ok: true, data: { name: "junk" }, model: "test" }));
    await expect(service.getProfile("zelda")).rejects.toMatchObject({ status: 502 });
    expect(gen).toHaveBeenCalledTimes(2);
    const rows = db.prepare("SELECT COUNT(*) AS n FROM universe_profiles").get() as { n: number };
    expect(rows.n).toBe(0);
  });

  it("surfaces generator failures as 502 without caching", async () => {
    const { service } = setup(async () => ({ ok: false, reason: "declined" }));
    await expect(service.getProfile("zelda")).rejects.toThrow("declined");
    const { service: again, gen } = setup(okGenerator);
    await again.getProfile("zelda");
    expect(gen).toHaveBeenCalledTimes(1);
  });

  it("404s for unknown universes", async () => {
    const { service } = setup(okGenerator);
    await expect(service.getProfile("nope")).rejects.toBeInstanceOf(HttpError);
  });
});
