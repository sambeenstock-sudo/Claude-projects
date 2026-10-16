import { describe, expect, it } from "vitest";
import request from "supertest";
import { createApp } from "./app.ts";
import { openDb } from "./db/index.ts";
import { createFakeServices } from "./ai/fake.ts";

const app = () => createApp(openDb(":memory:"), createFakeServices());

describe("HTTP API", () => {
  it("lists the seeded catalog", async () => {
    const res = await request(app()).get("/api/universes");
    expect(res.status).toBe(200);
    expect(res.body.length).toBeGreaterThanOrEqual(28);
  });

  it("runs the full loop: custom universe -> profile -> game -> action", async () => {
    const a = app();
    const custom = await request(a).post("/api/universes/custom").send({ name: "Stargate" });
    expect(custom.status).toBe(201);

    const profile = await request(a).get(`/api/universes/${custom.body.slug}/profile`);
    expect(profile.status).toBe(200);
    expect(profile.body.profile.name).toBe("Stargate");

    const game = await request(a).post("/api/games").send({ universeSlug: custom.body.slug });
    expect(game.status).toBe(201);

    const turn = await request(a).post(`/api/games/${game.body.session.id}/actions`).send({ action: "dial the gate" });
    expect(turn.status).toBe(200);
    expect(turn.body.session.turn).toBe(1);

    const state = await request(a).get(`/api/games/${game.body.session.id}`);
    expect(state.body.turns).toHaveLength(2);
  });

  it("returns JSON errors for bad input", async () => {
    const a = app();
    expect((await request(a).post("/api/universes/custom").send({ name: "x" })).status).toBe(400);
    expect((await request(a).post("/api/games").send({})).status).toBe(400);
    expect((await request(a).get("/api/games/abc")).status).toBe(400);
    expect((await request(a).get("/api/universes/nope/profile")).status).toBe(404);
    const bad = await request(a).post("/api/games").set("Content-Type", "application/json").send("{oops");
    expect(bad.status).toBe(400);
    expect(bad.body.error).toMatch(/Malformed/);
  });
});
