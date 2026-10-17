# CLAUDE.md

Guidance for AI assistants and contributors working in this repository.

## Project overview

**Many Worlds** is a browser-based text RPG. The player picks a fictional universe (Star Wars, Lord
of the Rings, Mass Effect, …) from a library and plays a generated adventure inside it.

- TypeScript, React + Vite. No backend, and **no AI at runtime**: all text comes from pack content
  and engine templates.
- Each universe is a data-only **universe pack**: one folder of YAML files in `/content`.
- Current status: library, character creation, the scene system, skill checks, turn-based combat,
  weighted encounters and loot, and a quest/campaign generator are built. Saving, shops and
  free-roaming travel are next. How the rules work: `docs/game-systems.md`.

## The rules

These are non-negotiable. Check every change against them.

1. **Engine and content stay separate.** `src/engine` holds generic rules and data handling;
   `/content` holds universes. Content is YAML only: no code in packs.
2. **The engine never contains universe-specific code.** No pack ids, names, places or special
   cases in `src/engine`. If a universe needs new behaviour, add a generic, data-driven mechanic to
   the schema. `src/engine/guard.test.ts` enforces this for pack ids and names, and ESLint stops
   the engine from importing React, UI or content modules.
3. **All randomness uses the seedable RNG** (`src/engine/rng.ts`: `createRng(seed)`). Never call
   `Math.random()`; ESLint bans it. Pass an `Rng` into anything that needs randomness, so a run can
   be reproduced from its seed. Only the UI edge may read the clock, and only to pick a seed (the
   library's "Surprise me", name suggestions, and the run seed). Rolls made during play use the
   RNG state stored in `GameState`; the campaign generator uses its own stream derived from the
   seed, and the same seed must be passed to `generateCampaign` and `startGame`.
4. **Game logic has tests.** Every engine module, and every pure function in UI code (such as
   `filterPacks`), gets Vitest tests next to it (`*.test.ts`). Use fixed seeds in tests.
5. **Pack text is original writing, never copied from source material.** Proper nouns and setting
   facts (planet names, factions, species) are fine. Quotes, dialogue, and paraphrased or closely
   imitated passages from books, films, games or wikis are not. Write every description and
   template line from scratch.

## Repository structure

```
/
├── content/                 # universe packs, one folder each (YAML only)
│   ├── star-wars/
│   └── lord-of-the-rings/
├── docs/
│   ├── pack-schema.md       # the pack format, kept in sync with schema.ts
│   └── game-systems.md      # checks, combat, encounters, the quest generator, balance
├── scripts/validate-packs.ts# CLI validator (npm run validate:packs)
└── src/
    ├── engine/              # universe-agnostic, framework-free, pure TS
    │   ├── rng.ts           # seedable RNG (mulberry32)
    │   ├── dice.ts          # d20 skill checks and odds
    │   ├── terms.ts         # the universe's own words (defaults + pack overrides)
    │   ├── text/            # {placeholder} templates; say() renders a pack template
    │   ├── character/       # point-buy and character creation
    │   ├── combat/          # turn-based combat, encounter/loot tables, routes, balance
    │   ├── scene/           # conditions, effects, the scene runner, GameState, scene verifier
    │   ├── quest/           # campaign generator, campaign verifier, reference auto-player
    │   └── pack/
    │       ├── schema.ts    # Zod schema + engine vocabulary: the single source of truth
    │       ├── assemble.ts  # YAML files → one raw object (no I/O)
    │       ├── validate.ts  # shape + semantic validation, readable errors
    │       ├── query.ts     # era/faction/role availability helpers
    │       └── __fixtures__/valid-pack/  # neutral test pack
    ├── content/             # app-side pack loading
    │   ├── loadPacks.ts     # Vite import.meta.glob loader (manifests eager, rest lazy)
    │   ├── node/readPacks.ts# fs reader for the CLI and tests
    │   └── playthrough.test.ts # every character × every pack: story + generated campaigns
    └── ui/                  # React components
        ├── library/         # library screen (shelf, filters, search, surprise, detail drawer)
        ├── create/          # character creation screen
        └── game/            # story log, combat panel, quest journal, character sheet
```

## Common commands

- Install: `npm install` (Node 22+)
- Dev server: `npm run dev`
- Build: `npm run build`
- Test: `npm test` (this also validates every pack in `/content`)
- Lint / format: `npm run lint`, `npm run format`
- Typecheck: `npm run typecheck`
- Validate packs: `npm run validate:packs` or `npm run validate:packs -- <pack-id>`
- Everything before committing: `npm run check`

## Working with universe packs

- The schema is in `src/engine/pack/schema.ts`; the docs are in `docs/pack-schema.md`. **Change
  both together.**
- To add a universe, create `content/<id>/` with all eleven files, then run
  `npm run validate:packs -- <id>`. No code changes are needed; the library picks it up
  automatically.
- When a schema change affects existing packs, update every pack in the same change and keep
  `npm run validate:packs` green.
- The engine defines the mechanics vocabulary (genres, the four stats, item types, effect kinds,
  condition and scene-effect keys, template keys with their placeholders). Packs only supply
  flavour within that vocabulary, and rename things for players through `terms`.
- Never show engine words to players where a pack term exists: use `resolveTerms(pack)` for labels.
- Generated quests must stay completable. Changes to combat, balance, the generator or the
  reference player must keep `src/content/playthrough.test.ts` and `src/engine/quest/*.test.ts`
  green, including the "easing is rare" check. Don't fix a failing completability test by
  weakening the verifier or the test; fix the balance or the generator.

## Conventions

- TypeScript strict mode with `noUncheckedIndexedAccess`. Prettier: single quotes, 100 columns.
- Ids are lowercase kebab-case.
- The engine stays pure: no DOM, no React, no file or network I/O. Callers pass in data and an
  `Rng`. Game state is immutable, plain JSON (`GameState`); engine functions return new state.
- Tests sit next to the code as `*.test.ts`. Use the fixture pack (`__fixtures__/fixture.ts`) in
  engine tests; validator tests mutate a clone of it.
- UI: plain CSS in `src/ui/styles.css` with custom properties. Fonts are bundled via `@fontsource`
  (no external requests at runtime).
