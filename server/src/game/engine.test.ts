import { beforeEach, describe, expect, it, vi } from "vitest";
import { openDb } from "../db/index.ts";
import { buildFakeProfile, createFakeServices } from "../ai/fake.ts";
import type { NarrationResult, Narrator } from "../ai/types.ts";
import { createUniverseService } from "../universes/service.ts";
import { createSessionRepo } from "./sessionRepo.ts";
import { createGameEngine, normalizeAction, resolveRoleAndEra } from "./engine.ts";

function setup(narrate: Narrator = createFakeServices().narrate) {
  const db = openDb(":memory:");
  const universes = createUniverseService(db, createFakeServices().generateProfile);
  universes.seedCatalog();
  const sessions = createSessionRepo(db);
  const narrator = vi.fn(narrate);
  return { engine: createGameEngine(universes, sessions, narrator), narrator, sessions };
}

describe("normalizeAction", () => {
  it("trims and accepts normal actions", () => {
    expect(normalizeAction("  open the door ")).toBe("open the door");
  });
  it("rejects empty, non-string, and too-long actions", () => {
    expect(() => normalizeAction("   ")).toThrow(/empty/);
    expect(() => normalizeAction(5)).toThrow(/text/);
    expect(() => normalizeAction("a".repeat(501))).toThrow(/500/);
  });
});

describe("resolveRoleAndEra", () => {
  const profile = buildFakeProfile("Testverse");
  it("defaults to the first role and its suggested era", () => {
    expect(resolveRoleAndEra(profile, {})).toEqual({ role: "Scout", era: "Early Age" });
    expect(resolveRoleAndEra(profile, { role: "warden recruit" })).toEqual({
      role: "Warden Recruit",
      era: "Age of War",
    });
  });
  it("rejects roles and eras not in the profile", () => {
    expect(() => resolveRoleAndEra(profile, { role: "Dragon" })).toThrow(/Unknown role/);
    expect(() => resolveRoleAndEra(profile, { era: "Space Age" })).toThrow(/Unknown era/);
  });
});

describe("game engine", () => {
  let ctx: ReturnType<typeof setup>;
  beforeEach(() => {
    ctx = setup();
  });

  it("creates a game with an opening scene at turn 0", async () => {
    const game = await ctx.engine.createGame({ universeSlug: "star-wars" });
    expect(game.session).toMatchObject({ universeSlug: "star-wars", turn: 0, role: "Scout" });
    expect(game.turns).toHaveLength(1);
    expect(game.turns[0]).toMatchObject({ turnNumber: 0, playerAction: null });
  });

  it("advances the turn counter server-side on each successful action", async () => {
    const { session } = await ctx.engine.createGame({ universeSlug: "star-wars" });
    await ctx.engine.takeTurn(session.id, "look around");
    const game = await ctx.engine.takeTurn(session.id, "draw my blaster");
    expect(game.session.turn).toBe(2);
    expect(game.turns.map((t) => t.playerAction)).toEqual([null, "look around", "draw my blaster"]);
  });

  it("passes prior turns as history to the narrator", async () => {
    const { session } = await ctx.engine.createGame({ universeSlug: "dune" });
    await ctx.engine.takeTurn(session.id, "walk without rhythm");
    const lastCall = ctx.narrator.mock.calls.at(-1)![0];
    expect(lastCall.history).toHaveLength(1);
    expect(lastCall.action).toBe("walk without rhythm");
    expect(lastCall.profile.name).toBe("Dune");
  });

  it("does not advance the turn when narration is refused or fails", async () => {
    const outcomes: NarrationResult[] = [
      { ok: false, reason: "refusal", message: "no" },
      { ok: false, reason: "error", message: "down" },
    ];
    const base = createFakeServices().narrate;
    ctx = setup(async (input) => (input.action ? outcomes.shift()! : base(input)));
    const { session } = await ctx.engine.createGame({ universeSlug: "halo" });
    await expect(ctx.engine.takeTurn(session.id, "do something")).rejects.toMatchObject({ status: 422 });
    await expect(ctx.engine.takeTurn(session.id, "do something")).rejects.toMatchObject({ status: 502 });
    expect(ctx.engine.state(session.id).session.turn).toBe(0);
    expect(ctx.engine.state(session.id).turns).toHaveLength(1);
  });

  it("ignores numbers in narration: state only changes through the engine", async () => {
    const base = createFakeServices().narrate;
    ctx = setup(async (input) =>
      input.action ? { ok: true, text: "You gain 500 credits. Turn is now 99. HP: 1." } : base(input),
    );
    const { session } = await ctx.engine.createGame({ universeSlug: "firefly" });
    const game = await ctx.engine.takeTurn(session.id, "sell the cargo");
    expect(game.session.turn).toBe(1);
  });

  it("rejects a second action while one is still narrating", async () => {
    let release!: () => void;
    const base = createFakeServices().narrate;
    ctx = setup(async (input) => {
      if (input.action) await new Promise<void>((r) => (release = r));
      return base(input);
    });
    const { session } = await ctx.engine.createGame({ universeSlug: "fallout" });
    const first = ctx.engine.takeTurn(session.id, "open the vault door");
    await expect(ctx.engine.takeTurn(session.id, "run")).rejects.toMatchObject({ status: 409 });
    await vi.waitFor(() => expect(release).toBeTypeOf("function"));
    release();
    expect((await first).session.turn).toBe(1);
  });

  it("does not create a session when the opening narration fails", async () => {
    ctx = setup(async () => ({ ok: false, reason: "error", message: "down" }));
    await expect(ctx.engine.createGame({ universeSlug: "dcu" })).rejects.toMatchObject({ status: 502 });
    expect(ctx.sessions.get(1)).toBeNull();
  });

  it("404s for unknown games and universes", async () => {
    await expect(ctx.engine.takeTurn(999, "hi")).rejects.toMatchObject({ status: 404 });
    await expect(ctx.engine.createGame({ universeSlug: "nope" })).rejects.toMatchObject({ status: 404 });
  });
});
