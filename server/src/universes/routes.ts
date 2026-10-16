import { Router } from "express";
import type { UniverseProfileResponse } from "@rpg/shared";
import { asyncRoute } from "../http.ts";
import { HttpError, type UniverseService } from "./service.ts";
import { normalizeCustomName } from "./slug.ts";

export function universeRoutes(universes: UniverseService): Router {
  const router = Router();

  router.get("/", (_req, res) => {
    res.json(universes.list());
  });

  router.post("/custom", (req, res) => {
    const name = normalizeCustomName(req.body?.name);
    if (!name) throw new HttpError(400, "Enter a universe name between 2 and 80 characters.");
    res.status(201).json(universes.addCustom(name));
  });

  router.get(
    "/:slug/profile",
    asyncRoute(async (req, res) => {
      const slug = String(req.params.slug);
      const profile = await universes.getProfile(slug);
      const body: UniverseProfileResponse = { universe: universes.get(slug)!, profile };
      res.json(body);
    }),
  );

  return router;
}
