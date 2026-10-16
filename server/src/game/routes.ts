import { Router } from "express";
import { asyncRoute } from "../http.ts";
import { HttpError } from "../universes/service.ts";
import type { GameEngine } from "./engine.ts";

function parseId(raw: string): number {
  const id = Number(raw);
  if (!Number.isInteger(id) || id <= 0) throw new HttpError(400, "Invalid game id.");
  return id;
}

const optionalString = (v: unknown) => (typeof v === "string" && v.trim() ? v.trim() : undefined);

export function gameRoutes(engine: GameEngine): Router {
  const router = Router();

  router.post(
    "/",
    asyncRoute(async (req, res) => {
      const universeSlug = optionalString(req.body?.universeSlug);
      if (!universeSlug) throw new HttpError(400, "universeSlug is required.");
      const game = await engine.createGame({
        universeSlug,
        role: optionalString(req.body?.role),
        era: optionalString(req.body?.era),
      });
      res.status(201).json(game);
    }),
  );

  router.get("/:id", (req, res) => {
    res.json(engine.state(parseId(req.params.id)));
  });

  router.post(
    "/:id/actions",
    asyncRoute(async (req, res) => {
      res.json(await engine.takeTurn(parseId(String(req.params.id)), req.body?.action));
    }),
  );

  return router;
}
