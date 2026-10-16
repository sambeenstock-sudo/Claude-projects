# CLAUDE.md

Guidance for AI assistants and contributors working in this repository.

## Project overview

**Multiverse RPG** is a personal, browser-based text RPG where Claude is the game master. The player picks a
real fictional universe (Star Wars, MCU, Lord of the Rings, Mass Effect, Dune, …) or types any other one,
and plays by typing actions. Claude narrates the results.

How it works:
1. The **universe library** is a seed catalog of about 30 universes, plus any universe the player types in.
2. The first time a universe is opened, the server asks Claude for a **structured universe profile** (tone,
   eras, factions, locations, power system, playable roles, canon characters). It validates the profile
   and caches it in SQLite, so each universe is generated only once.
3. The **play loop** works like this: the player starts a game (role and era come from the profile) and
   types an action. The server calls Claude for narration grounded in the profile, then stores the turn.

## Stack

- **Client:** React 18 + Vite 8 + TypeScript (`client/`). Talks only to `/api/*`; Vite proxies that to
  Express in dev.
- **Server:** Node 22 + Express 4 + TypeScript, run with `tsx` (`server/`).
- **Database:** SQLite through `better-sqlite3` (synchronous). The file defaults to `server/data/rpg.db`
  and is gitignored.
- **AI:** Anthropic API through `@anthropic-ai/sdk`, model `claude-sonnet-5-5`, called **only from the
  server**.
- **Validation:** Zod 4. Schemas shared by client and server live in `shared/`.
- **Tests:** Vitest (+ supertest for HTTP).
- npm workspaces: `shared`, `server`, `client`.

## Repository structure

```
/
├── shared/src/              # Code shared by client and server (no runtime deps beyond zod)
│   ├── universeProfile.ts   # Zod schema for the AI-generated profile + PROFILE_SCHEMA_VERSION
│   └── api.ts               # API request/response types, genre list, input limits
├── server/
│   ├── .env.example         # copy to server/.env
│   └── src/
│       ├── index.ts         # entrypoint: env, DB, AI selection, listen
│       ├── app.ts           # createApp(db, ai) — wires services + routes (used by tests)
│       ├── http.ts          # asyncRoute wrapper, JSON error handler
│       ├── db/index.ts      # openDb() + schema (universes, universe_profiles, game_sessions, turns)
│       ├── catalog/         # SEED_UNIVERSES (~30 entries)
│       ├── universes/       # slug helpers, validateProfile, service (cache/dedupe/retry), routes
│       ├── ai/              # anthropic.ts (only Anthropic client), prompts.ts, fake.ts, types.ts
│       └── game/            # engine.ts (turn logic), sessionRepo.ts (SQL), routes.ts
└── client/src/
    ├── App.tsx, useRoute.ts # hash routing: #/, #/universe/:slug, #/game/:id
    ├── api.ts               # typed fetch wrapper for /api
    ├── styles.css
    └── components/          # small, single-purpose components
```

## Development setup

```bash
npm install
cp server/.env.example server/.env   # then set ANTHROPIC_API_KEY
npm run dev                          # Express on :3001 + Vite on :5173 → open http://localhost:5173
```

To work without an API key, set `AI_FAKE=1` in `server/.env` (or run
`AI_FAKE=1 npm run dev -w server`). The fake returns canned profiles and narration from `server/src/ai/fake.ts`.

## Common commands

- Dev (server + client): `npm run dev`
- Test: `npm test` (watch mode: `npm run test:watch`)
- Typecheck all workspaces: `npm run typecheck`
- Build client: `npm run build`

Run `npm run typecheck && npm test` before committing.

## Rules

1. **The server is the source of truth for game state.** The client only renders what the API returns.
   It never computes or caches game state it couldn't re-fetch: after an action it replaces its state with
   the server's response, and on reload it resumes from `GET /api/games/:id`. Turn counters, role, era, and
   history are all owned by the server.
2. **The AI narrates; it never sets numbers.** Claude produces prose (narration) and descriptive JSON
   (profiles) only. No code may parse AI output into stats, counters, inventory, or other state. Every
   numeric or state change (the turn counter today; HP, credits, and so on in future) is computed by
   server game logic in `server/src/game/`. The narrator prompt tells Claude never to state or change
   numbers, and `engine.test.ts` checks that narration text can't move state. The profile schema has no
   numeric stats, on purpose.
3. **The API key stays on the server.** `server/src/ai/anthropic.ts` is the only place an Anthropic client
   is constructed. Never import `@anthropic-ai/sdk` or read `ANTHROPIC_API_KEY` in `client/` or `shared/`,
   and never return prompts, raw model responses, or keys from the API.
4. **Keep components small.** Each component has one job and stays under roughly 100 lines. Put data
   fetching in `api.ts` and hooks, and split a component before it grows several responsibilities.
5. **Test game logic.** Every module in `server/src/game/`, `server/src/universes/`, and validation code
   gets Vitest coverage. Tests inject fakes (`createFakeServices`, `vi.fn` generators/narrators) and an
   in-memory DB (`openDb(":memory:")`), so they never hit the network and need no API key.
6. **Validate all AI output.** Profiles go through `validateProfile()` (Zod shape + semantic rules: minimum
   counts, length caps, no blanks, unique names) before they are cached or used. Invalid output is
   retried once with the errors as feedback and is never cached.

## Conventions

- TypeScript strict mode with `noUncheckedIndexedAccess`. ESM everywhere, with explicit `.ts` import
  extensions.
- Server modules use factory functions (`createUniverseService(db, generator)`,
  `createGameEngine(...)`) for dependency injection, not singletons.
- Services throw `HttpError(status, message)`. The error middleware turns it into `{ error }` JSON.
  Messages are user-facing: plain and specific.
- Async Express handlers are wrapped in `asyncRoute` (Express 4 does not catch rejections).
- If you change the profile shape, bump `PROFILE_SCHEMA_VERSION` in `shared/src/universeProfile.ts`.
  Cached profiles with an old version are regenerated on demand.
- Keep the profile Zod schema free of `.min()`/`.max()`-style constraints, because it's converted to a
  structured-output JSON schema. Put those rules in `validateProfile.ts`.
- Claude API usage: `client.beta.messages.create` with `output_config.format` (structured output) for
  profiles, and `output_config.effort` (`medium` for profiles, `low` for narration). Server-side refusal
  fallback is on (`fallbacks: "default"`, beta `server-side-fallback-2026-07-01`). Always check
  `stop_reason` (`refusal`, `max_tokens`) before using content. A refused or failed narration doesn't
  advance the turn.
- Commit messages: imperative mood, summary line under ~72 characters.

## Notes for AI assistants

- Ask before adding new dependencies or changing the stack.
- Keep this file up to date as the code takes shape.
