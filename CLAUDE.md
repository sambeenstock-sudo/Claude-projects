# CLAUDE.md

Guidance for AI assistants and contributors working in this repository.

## Project overview

A collection of small projects. The first is **Capes & Consequences** (`capes-and-consequences/`), a hero career roguelike built as a static, installable web app (PWA) meant to be played on an iPhone. See `capes-and-consequences/README.md` for the feature list and design.

## Repository structure

```
/
├── CLAUDE.md
├── .github/workflows/pages.yml   manual GitHub Pages deploy of the game
└── capes-and-consequences/
    ├── index.html, sw.js, manifest.webmanifest
    ├── css/style.css             comic-book design tokens and components
    ├── js/                       plain browser scripts sharing a global `HC` namespace
    ├── tests/sim.test.js         node:test simulation tests (pacing, variety, determinism, legacy, sagas, cast, press, portraits, mini-games, city systems)
    └── tools/                    smoke test (Playwright), single-file build, icon renderer
```

## Development setup

- Node 22+. The game has no dependencies and no build step; serve the folder and open `index.html`.
- Playwright (for `smoke` and `icons`) is optional. The tools fall back to a global install.

## Common commands

Run from `capes-and-consequences/`:

- Test: `npm test` (simulates hundreds of careers)
- Browser smoke test: `npm run smoke` (add `-- --shots` to save screenshots to `tools/shots/`)
- Single-file build: `npm run build` → `dist/capes-and-consequences.html`
- Serve locally: `npm run serve`

## Conventions

- **No build step, no frameworks.** Each `js/*.js` file is an IIFE that attaches to `globalThis.HC`, so the same files load in the browser (in `index.html` order) and in Node tests via `require`.
- **Keep the engine DOM-free.** `engine.js`, `games.js`, `events.js`, `press.js`, `obituary.js` and `meta.js` must run in Node. Only `ui.js`, `share.js` and `ai.js` touch the browser; `art.js` and `portraits.js` just build SVG strings.
- **Determinism.** All in-run randomness goes through `HC.makeRng(run)`, which keeps its state in `run.rng`. Never use `Math.random()` in simulation code; seeds and retcons depend on it.
- **Events are data.** General events live in `js/events.js`; power, origin, callback, city, secret, job, crossover and ending events live in `powers.js`, `origins.js`, `stories.js`, `worldevents.js`, `sagas.js`, `sagas2.js`, `cast.js`, `city.js`, `genres.js` and `lives.js`, registered with `HC.events.add`. Effect keys are documented at the top of `events.js` (plus `trait`, `seed`, `arcEnd`, `end`, `perk`, `job`, `hq`). Don't hand-write choice tags; `engine.tagsFor` derives them.
- **Sagas** (`js/sagas.js`) are chains of events with `saga`, `beat` and `beats`. Every choice in a non-final beat queues the next beat with `next(id)` (which sets `noTime`); final beats queue nothing. `npm test` checks every queue target exists. Sagas can also set `omen` (a rumor shown the issue before), `teaser` (the NEXT ISSUE line, on the beat it leads into) and `originSaga` (strongly favored for that origin); a choice can set `castSuspects: true` on a `clues` game to make the suspects people in the hero's life.
- **Origins must stay consistent.** Secrets list the origins they don't fit (`not`), and family roles depend on origin. General event text must not assume a backstory (an accident, living parents, a childhood home).
- **Cast.** `engine.buildAssist` adds a TEAM-UP option from the hero's student, ally, mentor, contact or team. Cast effect keys: `graduate`, `turnVillain`, `revive`, `relOut`, `xp`, `teamMorale`, `addMate`, `mateStatus`, `mateBond`, `makeNemesis`; needs: `nemesis`, `nemesisJailed`, `teammate`, `lostLoved`.
- **Playable issues** (`js/games.js`) are DOM-free and deterministic: `startTurn` attaches a game spec to one risky choice, the UI collects moves, and `engine.choose(run, i, moves)` turns `games.score` into odds. Calling `choose` without moves rolls the dice as before. A choice can force a game with `game: 'fight' | 'triage' | 'clues' | 'chase'`.
- **City effect keys:** `districtSafety`, `local {bodega|cabbie|kid: n}`, `kidGrow`, `gear`, `tracked`, `contract`, `queueCtx`, `alarmSkip`. Needs: `hotDistrict`, `safeDistrict`. Tokens: `{district}`, `{bodega}`, `{cabbie}`, `{kid}`, `{contract}`. Genre events set `genre` (and `silent` for wordless ones).
- **Callbacks need payoffs.** Every `seed: 'x'` planted in a choice needs an event with `seed: 'x'`; `npm test` checks this.
- **Pronouns.** Generated characters (anyone named with `{civ}`, random family, etc.) use they/them in event text.
- **Escape user text.** Hero names are user input. `ui.js` runs all engine text through `esc()`.
- **Design.** Four process inks (red, yellow, cyan, magenta) plus rival purple, black keylines, halftone dots instead of gradients. Bangers for display, Comic Neue for lettering, Barlow Condensed for numbers. Tokens are in `css/style.css`; eras re-ink the page via `body[data-era]`. Character portraits (`portraits.js`) use a different, cel-shaded animated look: flat fills, one hard violet-leaning shadow tone per color, light from the upper left.
- When adding files the app needs offline, also add them to `SHELL` in `sw.js` and bump `VERSION`.
- Run `npm test` and `npm run smoke` before committing gameplay or UI changes.
