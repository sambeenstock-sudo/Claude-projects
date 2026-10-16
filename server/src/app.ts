import express from "express";
import type { Db } from "./db/index.ts";
import type { AiServices } from "./ai/types.ts";
import { createUniverseService } from "./universes/service.ts";
import { universeRoutes } from "./universes/routes.ts";
import { createSessionRepo } from "./game/sessionRepo.ts";
import { createGameEngine } from "./game/engine.ts";
import { gameRoutes } from "./game/routes.ts";
import { errorHandler } from "./http.ts";

/** Builds the Express app from its dependencies so tests can inject a fake AI and in-memory DB. */
export function createApp(db: Db, ai: AiServices) {
  const universes = createUniverseService(db, ai.generateProfile);
  universes.seedCatalog();
  const engine = createGameEngine(universes, createSessionRepo(db), ai.narrate);

  const app = express();
  app.use(express.json({ limit: "16kb" }));
  app.get("/api/health", (_req, res) => {
    res.json({ ok: true });
  });
  app.use("/api/universes", universeRoutes(universes));
  app.use("/api/games", gameRoutes(engine));
  app.use("/api", (_req, res) => {
    res.status(404).json({ error: "Not found." });
  });
  app.use(errorHandler);
  return app;
}
