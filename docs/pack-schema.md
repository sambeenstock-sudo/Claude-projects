# Universe pack schema (v1)

A **universe pack** is one folder in `/content` that describes a fictional universe as data only.
The engine supplies the mechanics. The pack supplies names, places, foes, gear and prose.

- Source of truth: [`src/engine/pack/schema.ts`](../src/engine/pack/schema.ts) (Zod). This page
  documents it; if they disagree, the code wins, and this page needs a fix.
- Validate packs with `npm run validate:packs` (or `npm run validate:packs -- <pack-id>`).
  `npm test` also validates every pack.
- A complete minimal example is the test fixture in
  [`src/engine/pack/__fixtures__/valid-pack`](../src/engine/pack/__fixtures__/valid-pack). Fuller
  examples are `content/star-wars` and `content/lord-of-the-rings`.

## Folder layout

```
content/<pack-id>/
  pack.yaml        manifest: identity, genres, eras, currency, power resource
  factions.yaml    factions:   [...]
  roles.yaml       roles:      [...]   playable character types
  locations.yaml   locations:  [...]   the travel graph
  enemies.yaml     enemies:    [...]
  items.yaml       items:      [...]
  abilities.yaml   abilities:  [...]   what roles can do, using the pack's power
  scenes.yaml      scenes:     [...]   the hand-written adventure: text, choices, checks, fights
  quests.yaml      quests:     {...}   building blocks for generated quests and campaigns
  names.yaml       names:      {...}   name lists for generating characters
  templates.yaml   templates:  {...}   text variants for engine events
```

All eleven files are required, and no other files are allowed. Each content file holds exactly one
top-level key, named after the file. The folder name must equal the pack `id`.

## Conventions

- **Ids** are lowercase kebab-case (`river-guard`, `old-mill`) and unique within their collection.
  Other entries refer to things by id.
- **Unknown fields are errors.** This catches typos such as `atack:`.
- **`eras`** (optional on factions, roles, locations, enemies and items) lists the era ids where the
  entry exists. Leave it out to mean "every era".
- **Text limits:** names ≤ 60 characters, `tagline` ≤ 160, descriptions ≤ 1200, template
  variants ≤ 400.
- How the rules use this data (checks, combat, encounters, the quest generator) is explained in
  [`game-systems.md`](game-systems.md).
- **Original writing only.** All prose must be newly written for the pack. Proper nouns and setting
  facts are fine; quotes, dialogue and paraphrased passages from the source material are not.

## `pack.yaml` — manifest

| Field           | Type                                           | Notes                                                                                                                                                                                                                                                |
| --------------- | ---------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `schemaVersion` | `1`                                            | Bumped when the schema changes incompatibly.                                                                                                                                                                                                         |
| `id`            | id                                             | Must match the folder name.                                                                                                                                                                                                                          |
| `name`          | text                                           | Display name: "The Lord of the Rings".                                                                                                                                                                                                               |
| `tagline`       | text ≤ 160                                     | One line, shown when a spine is hovered or focused, and in the detail view.                                                                                                                                                                          |
| `description`   | text                                           | A paragraph pitching the universe as a place to play.                                                                                                                                                                                                |
| `genres`        | genre[] (1–4)                                  | The first one is the primary genre (shown on the spine). See the list below.                                                                                                                                                                         |
| `tags`          | string[] (≤ 12)                                | Optional extra search terms.                                                                                                                                                                                                                         |
| `theme.accent`  | `"#rrggbb"`                                    | Optional spine and header colour. Text colour is picked automatically for contrast.                                                                                                                                                                  |
| `eras`          | `{id, name, description}[]`                    | At least 1, in chronological order. The player picks one at game start.                                                                                                                                                                              |
| `currency`      | `{name, plural, symbol?}`                      | `{name: credit, plural: credits, symbol: cr}`. `symbol` is up to 4 characters.                                                                                                                                                                       |
| `powerResource` | `{name, points, short, description}` or `null` | The pool spent on powers. `name` is the power itself ("the Force", "magic"); `points` is what the pool is counted in on the character sheet ("Force points", "mana"); `short` is up to 4 characters (`FP`). Use `null` for universes without powers. |
| `terms`         | object?                                        | Universe-specific words for the character sheet (see below).                                                                                                                                                                                         |

### `terms` — the universe's own words

Every key is optional; anything left out falls back to the engine default.

```yaml
terms:
  health: Endurance # default "Health"
  level: Renown # default "Level"
  inventory: Pack # default "Inventory"
  abilities: Deeds # default "Abilities"
  stats:
    wits:
      name: Lore # default "Wits"
      description: Knowledge of old tales and wild places. # optional
```

Currency and power names come from `currency` and `powerResource`, so they are not repeated here.

### Genres

`space-opera`, `science-fiction`, `high-fantasy`, `dark-fantasy`, `urban-fantasy`, `superhero`,
`horror`, `post-apocalyptic`, `cyberpunk`, `steampunk`, `mystery`, `historical`, `western`,
`military`.

The list is closed so that the library filters stay consistent. To add a genre, change `GENRES`
and `GENRE_LABELS` in the schema, then update this list.

## `factions.yaml`

```yaml
factions:
  - id: river-guard
    name: The River Guard
    description: ...
    stance: heroic # heroic | neutral | villainous
    playable: true # can players join it? default false
    eras: [late-age] # optional
```

## `roles.yaml` — playable roles

| Field                       | Type      | Notes                                                                                                     |
| --------------------------- | --------- | --------------------------------------------------------------------------------------------------------- |
| `id`, `name`, `description` |           |                                                                                                           |
| `factions`                  | id[]?     | Playable factions this role can belong to. Leave it out to allow any faction, or none.                    |
| `eras`                      | id[]?     | Eras where this role is playable.                                                                         |
| `nameList`                  | id        | A key in `names.yaml`, used to suggest character names.                                                   |
| `statBonuses`               | object    | +1 or +2 to up to four stats, at most +3 in total, added after point-buy. E.g. `{ agility: 2, wits: 1 }`. |
| `abilities`                 | id[2–3]   | Ability ids from `abilities.yaml`. Power-costing abilities need `usesPower: true`.                        |
| `health`                    | int 1–500 | Starting maximum health.                                                                                  |
| `usesPower`                 | bool      | Whether the role can use the pack's `powerResource`.                                                      |
| `power`                     | int 1–500 | Starting maximum power. Required when `usesPower` is true; not allowed when it is false.                  |
| `startingLocation`          | id        | Must exist in every era where the role is playable.                                                       |
| `startingItems`             | id[]      | Item ids. Defaults to `[]`.                                                                               |
| `startingCurrency`          | int ≥ 0   |                                                                                                           |

### Stats and character creation

The four stats (`might`, `agility`, `wits`, `presence`) are engine-defined and identical in every
universe, so the rules work the same everywhere. Packs rename them through `terms`, never add new
ones.

Players create a character by picking, in order:

1. an **era**;
2. a **faction**: any `playable` faction that exists in that era and that some role can join, or
   "no faction" if some role allows it;
3. a **role** available in that era and faction;
4. their **stats**, by point-buy.

Point-buy rules: every stat starts at 3, and there are 6 points to spend. Raising a stat costs 1
point per step up to 5, and 2 points per step above that, to a maximum of 7. Lowering a stat
below 3 (minimum 1) refunds 1 point per step. Role `statBonuses` are added afterwards, capped
at 10.

Derived values:

- maximum health = role `health` + 2 × (might − 3)
- maximum power = role `power` + 2 × (wits − 3), for roles that use power

## `locations.yaml` — the travel graph

| Field                       | Type                                                   | Notes                                                                              |
| --------------------------- | ------------------------------------------------------ | ---------------------------------------------------------------------------------- |
| `id`, `name`, `description` |                                                        |                                                                                    |
| `region`                    | text?                                                  | A grouping label: "Tatooine", "The Shire".                                         |
| `eras`                      | id[]?                                                  |                                                                                    |
| `danger`                    | 0–5                                                    | Chance of a random encounter when travelling through: 12% per level. 0 is safe.    |
| `connections`               | id[]                                                   | **Two-way**: list each link on either side. A location cannot link to itself.      |
| `encounters`                | `{enemy, weight}[]`                                    | Enemies that can appear here, picked by weight (only those that exist in the era). |
| `loot`                      | `({item, weight} \| {currency: [min, max], weight})[]` | What can be found here, picked by weight. Used for quest rewards and lucky finds.  |
| `shop`                      | id[]                                                   | Item ids for sale here. Any shop makes the `shop.greeting` template required.      |

Every location must be reachable from the first role's starting location.

```yaml
- id: dune-sea
  danger: 4
  encounters:
    - { enemy: womp-rat, weight: 5 } # common
    - { enemy: tusken-raider, weight: 4 }
    - { enemy: krayt-dragon, weight: 1 } # rare
  loot:
    - { item: krayt-pearl, weight: 1 }
    - { currency: [5, 25], weight: 2 }
```

## `enemies.yaml`

| Field                       | Type               | Notes                                                                                                                                                 |
| --------------------------- | ------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| `id`, `name`, `description` |                    |                                                                                                                                                       |
| `faction`                   | id?                |                                                                                                                                                       |
| `eras`                      | id[]?              |                                                                                                                                                       |
| `tier`                      | 1–5                | Rough difficulty: 1 is a nuisance, 5 is a legendary threat. Also the enemy's to-hit bonus in hand-written fights, and how the generator ranks bosses. |
| `health`                    | int 1–2000         |                                                                                                                                                       |
| `attack`                    | int 0–100          |                                                                                                                                                       |
| `defense`                   | int 0–100          |                                                                                                                                                       |
| `nameList`                  | id?                | Gives individual enemies personal names.                                                                                                              |
| `loot`                      | `{item, chance}[]` | `chance` is greater than 0 and at most 1.                                                                                                             |
| `currency`                  | `[min, max]`?      | Money dropped on defeat. `min` must not exceed `max`.                                                                                                 |

## `items.yaml`

| Field                       | Type    | Notes                                               |
| --------------------------- | ------- | --------------------------------------------------- |
| `id`, `name`, `description` |         |                                                     |
| `type`                      | enum    | `weapon`, `armor`, `consumable`, `quest`, `trinket` |
| `value`                     | int ≥ 0 | Base price in the pack's currency.                  |
| `eras`                      | id[]?   |                                                     |
| `attack`                    | 1–100   | Required for weapons; not allowed on other types.   |
| `defense`                   | 1–100   | Required for armor; not allowed on other types.     |
| `effect`                    | object  | Required for consumables (see below).               |

`effect`: `{ kind, amount, stat?, turns? }`

- `heal`: restores `amount` health.
- `restorePower`: restores `amount` power. Only valid if the pack has a `powerResource`.
- `damage`: deals `amount` damage to the current enemy.
- `buff`: adds `amount` to `stat` for `turns` turns. `stat` and `turns` are required for buffs
  and not allowed on other effect kinds.

## `abilities.yaml`

```yaml
abilities:
  - id: force-push
    name: Force Push
    description: ...
    cost: 4 # in power points; 0 = free
    effect: { kind: damage, amount: 8 }
  - id: quick-draw
    name: Quick Draw
    description: ...
    cost: 0
    uses: 2 # times per rest; required when cost is 0
    cooldown: 1 # optional: rounds to wait before using it again (0–5)
    effect: { kind: damage, amount: 6 }
```

`effect` uses the same rules as item effects. `damage` hits the enemy; the other kinds affect the
user. An ability can only cost power if the pack has a `powerResource`, and a role with
`usesPower: false` may only have free abilities.

## `scenes.yaml` — the adventure

A scene is a block of text plus the choices the player can make. Choices can require
**conditions** and cause **effects**. Each choice then does exactly one of three things: go to
the `next` scene, make a skill `check`, or start a `fight`.

```yaml
scenes:
  - id: docking-bay
    title: Docking Bay 86
    location: mos-eisley # optional; enables {location}
    opening: true # adventures start in an opening scene
    when: { role: [smuggler, bounty-hunter] } # openings only: who starts here
    text:
      - 'A customs droid rolls up to {player} and demands twenty {currency}.'
      - when: { faction: hutt-cartels } # shown only when the condition holds
        text: It spots your cartel tattoo and lowers its voice.
    choices:
      - text: Pay the fee (20)
        when: { currency: 20 }
        effects:
          - currency: -20
        next: cantina
      - text: Wave a hand and suggest there is no fee
        when: { all: [{ role: jedi-knight }, { power: 3 }] }
        hideWhenLocked: true # hidden rather than shown as locked
        effects:
          - power: -3
        result: '"There is no fee," the droid agrees.' # shown after choosing
        next: cantina
      - text: Slip past while it scans another ship
        check: # d20 + Agility modifier against 12
          stat: agility
          difficulty: 12
          success: { result: You are three streets away before it looks up., next: cantina }
          failure: { effects: [{ health: -2 }], next: cantina }
      - text: Kick it over
        fight:
          enemy: tusken-raider # stats default to the enemy's own
          name: Tusken war leader # optional display name
          canFlee: true # default true; then "flee" is required
          win: { result: The rest scatter., next: cantina }
          flee: { effects: [{ health: -4 }], next: cantina }
      - text: Walk away
        next: end # finishes the adventure
```

An **outcome** (`success`, `failure`, `win`, `flee`) is `{ effects?, result?, next }`.

- **Checks** roll d20 + (stat − 3) against `difficulty` (2–30). A natural 20 always succeeds and a
  natural 1 always fails. The log shows the numbers and the pack's `check.success` /
  `check.failure` text. As a guide: 8 easy, 12 moderate, 15 hard, 18 heroic.
- **Fights** are turn-based (see [`game-systems.md`](game-systems.md)). `health`, `attack`,
  `defense` and `hitBonus` can override the enemy's numbers. Losing a fight ends the adventure;
  winning collects the enemy's loot and follows `win`.

### Conditions

A condition is an object with **exactly one** key:

| Condition                        | True when                                       |
| -------------------------------- | ----------------------------------------------- |
| `item: <id>`                     | the character carries at least one of that item |
| `flag: <id>`                     | the flag is set                                 |
| `stat: { might: 6, wits: 4 }`    | every listed stat is at least that value        |
| `role: <id>` or `[<id>, ...]`    | the character has (one of) the role(s)          |
| `faction: <id>` or `[<id>, ...]` | the character is in (one of) the faction(s)     |
| `era: <id>` or `[<id>, ...]`     | the adventure is set in (one of) the era(s)     |
| `currency: <n>`                  | the character has at least n money              |
| `power: <n>`                     | the character has at least n power points       |
| `all: [<cond>, ...]`             | every condition holds                           |
| `any: [<cond>, ...]`             | at least one condition holds                    |
| `not: <cond>`                    | the condition does not hold                     |

Locked choices are shown disabled, with a reason in the universe's own words ("Requires Lightsaber",
"Requires Nerve 6", "Jedi Knight only"), unless `hideWhenLocked: true`. Use `hideWhenLocked` for
choices that would spoil a surprise or make no sense for other characters, such as role-only or
flag-gated options.

### Effects

An effect is an object with **exactly one** key. Effects run in order.

| Effect             | Does                                           |
| ------------------ | ---------------------------------------------- |
| `health: <±n>`     | changes health, kept between 0 and the maximum |
| `power: <±n>`      | changes power, kept between 0 and the maximum  |
| `currency: <±n>`   | changes money, never below 0                   |
| `addItem: <id>`    | adds one of the item                           |
| `removeItem: <id>` | removes one of the item (if carried)           |
| `setFlag: <id>`    | sets a flag                                    |
| `clearFlag: <id>`  | clears a flag                                  |
| `rest: true`       | restores health, power and ability uses        |
| `levelUp: true`    | +1 level, +5 max health, +3 max power if any   |

Health reaching 0 ends the adventure in defeat. `next: end` ends it normally.

### Scene text placeholders

Scene text, choice text and `result` can use `{player}`, `{role}`, `{faction}` ("no faction" when
unaligned), `{era}`, `{currency}` (plural), `{power}` (only if the pack has a `powerResource`) and
`{location}` (only if the scene has a `location`).

### Scene rules

- At least one scene has `opening: true`. Every era/faction/role combination a player can create
  must match at least one opening; when several match, one is picked with the seeded RNG.
- Opening `when` conditions may only use `era`, `role` and `faction` (with `all`/`any`/`not`).
- Every scene needs at least one choice without `when`, so the player can never get stuck.
- Every scene is reachable from an opening, and every `next` (including in outcomes) is a scene id
  or `end`.
- A fight with `canFlee: true` needs a `flee` outcome; one with `canFlee: false` must not have one.
- Every flag that is checked or cleared is set by some choice (this catches typos).

## `quests.yaml` — pieces for generated quests

The quest generator assembles quests from these pieces plus the rest of the pack (locations,
encounters, loot tables, quest items and templates). See [`game-systems.md`](game-systems.md).

```yaml
quests:
  givers: # who hands out quests
    - id: trell
      name: Trell
      description: a nervous Bothan information broker # used as "{giver}, {description}, ..."
      location: mos-eisley
      faction: hutt-cartels # optional; givers of the player's faction are favoured
      eras: [galactic-civil-war] # optional
  people: # rescue and escort targets: "Mira Valen, a stranded freighter pilot"
    nameList: galactic
    descriptions: [a stranded freighter pilot, a village healer] # at least 2
  mysteries: # things to investigate, as noun phrases
    - lights moving in the old ruins at night # at least 2
  bosses: [sith-acolyte, wampa, sith-lord] # enemies that can lead a quest
```

- The **final boss** of a campaign is the highest-tier boss that exists in the player's era, so
  give each era a strong one (tier 4–5).
- **Retrieve** quests need at least one `quest`-type item in `items.yaml` for the era.
- Every era needs at least one giver, one boss and two locations. Givers from villainous factions
  are only used for players of that faction.

## `names.yaml`

```yaml
names:
  common: # list id, referenced by roles[].nameList / enemies[].nameList
    given: [Alda, Bren, Cora] # at least 3
    family: [Mill, Stone] # optional
    epithets: [the Bold] # optional ("Alda the Bold")
```

## `templates.yaml` — text templates

Templates are the pack's voice for engine events. Each key maps to a list of variants, and the
engine picks one with the seeded RNG.

```yaml
templates:
  combat.playerHit:
    - "{player}'s {weapon} finds its mark. {enemy} takes {damage} damage."
    - 'A clean hit with the {weapon}. {enemy} reels from {damage} damage.'
```

Placeholders are written `{name}`. Write `{{` or `}}` for a literal brace. Each key only gets the
placeholders listed below; any other placeholder is an error.

| Key                                                       | Required           | Placeholders                                           |
| --------------------------------------------------------- | ------------------ | ------------------------------------------------------ |
| `intro`                                                   | yes                | `player` `role` `location` `era`                       |
| `travel.depart`                                           | yes                | `player` `from` `to`                                   |
| `travel.arrive`                                           | yes                | `player` `location`                                    |
| `combat.start`                                            | yes                | `player` `enemy` `location`                            |
| `combat.playerHit`                                        | yes                | `player` `enemy` `damage` `weapon`                     |
| `combat.playerMiss`                                       | yes                | `player` `enemy` `weapon`                              |
| `combat.enemyHit`                                         | yes                | `player` `enemy` `damage`                              |
| `combat.enemyMiss`                                        | yes                | `player` `enemy`                                       |
| `combat.victory`                                          | yes                | `player` `enemy`                                       |
| `combat.defeat`                                           | yes                | `player` `enemy`                                       |
| `combat.flee`                                             | yes                | `player` `enemy`                                       |
| `power.use`                                               | if `powerResource` | `player` `power` `amount` `target`                     |
| `power.insufficient`                                      | if `powerResource` | `player` `power`                                       |
| `loot.item`                                               | yes                | `player` `item`                                        |
| `loot.currency`                                           | yes                | `player` `amount` `currency`                           |
| `rest`                                                    | yes                | `player` `location`                                    |
| `level.up`                                                | yes                | `player` `level`                                       |
| `shop.greeting`                                           | if any shop        | `player` `location` `currency`                         |
| `check.success`                                           | yes                | `player` `stat` `roll` `modifier` `total` `difficulty` |
| `check.failure`                                           | yes                | `player` `stat` `roll` `modifier` `total` `difficulty` |
| `combat.fleeFail`                                         | yes                | `player` `enemy`                                       |
| `ability.use`                                             | yes                | `player` `ability` `target`                            |
| `item.use`                                                | yes                | `player` `item`                                        |
| `quest.offer`                                             | yes                | `player` `giver` `description` `location`              |
| `quest.goal.rescue`                                       | yes                | `player` `giver` `target` `location`                   |
| `quest.goal.retrieve`                                     | yes                | `player` `giver` `item` `location`                     |
| `quest.goal.escort`                                       | yes                | `player` `giver` `target` `location`                   |
| `quest.goal.investigate`                                  | yes                | `player` `giver` `mystery` `location`                  |
| `quest.goal.defeat`                                       | yes                | `player` `giver` `enemy` `location`                    |
| `complication.might` / `.agility` / `.wits` / `.presence` | yes                | `player` `location`                                    |
| `complication.ambush`                                     | yes                | `player` `enemy` `location`                            |
| `quest.boss`                                              | yes                | `player` `enemy` `location`                            |
| `quest.done.rescue`                                       | yes                | `player` `giver` `target`                              |
| `quest.done.retrieve`                                     | yes                | `player` `giver` `item`                                |
| `quest.done.escort`                                       | yes                | `player` `giver` `target` `location`                   |
| `quest.done.investigate`                                  | yes                | `player` `giver` `mystery`                             |
| `quest.done.defeat`                                       | yes                | `player` `giver` `enemy`                               |
| `campaign.intro`                                          | yes                | `player` `role` `era` `enemy`                          |
| `campaign.finale`                                         | yes                | `player` `enemy` `location`                            |
| `campaign.victory`                                        | yes                | `player` `enemy`                                       |

Generated quests are written entirely from these templates (plus location descriptions), which is
what makes them sound like the universe; the engine adds only short button labels such as
"Accept" or "Rely on your Lore". The UI shows a check's numbers itself, so `check.*` templates
read best as narration ("{player} pulls it off."), though the numbers are available.

`power.*` templates are not allowed in packs without a `powerResource`. Aim for 2–4 variants per key
so that repeated events don't read the same every time.

## Validator errors

Every error names the file, a path inside the assembled pack, and a message:

```
✘ star-wars  — 2 error(s)
    roles.yaml › roles[2].startingLocation: unknown location "yavin-iv"
    templates.yaml › templates["combat.victory"][0]: unknown placeholder "{foe}"; allowed: {player} {enemy}
```

What gets checked:

1. **Files**: all eleven are present, there are no extra files, the YAML parses, and each file
   holds only its own key.
2. **Shape**: required fields, types, ranges, id format and unknown fields (Zod).
3. **Semantics**:
   - ids are unique in each collection, and every reference resolves (eras, factions, locations,
     enemies, items, abilities, scenes, name lists), including inside conditions and effects
   - role factions are playable and exist in the role's eras; abilities fit the role's power use
   - the scene rules above (including checks, fights and outcomes) and opening coverage for every
     playable character
   - encounter and loot tables, and `quests.yaml` references and per-era coverage
   - every location is reachable
   - starting locations exist in the role's eras
   - power fields agree with `powerResource`
   - item type rules and effect rules hold
   - required template keys are present, with no unknown keys, unknown placeholders or bad braces
   - the folder name equals the pack `id`

## Adding a new universe

1. Copy the fixture or a sample pack folder to `content/<new-id>/` and set `id: <new-id>`.
2. Write original content.
3. Run `npm run validate:packs -- <new-id>` until it passes.
4. Run `npm test`. Among other things, it plays every era/faction/role combination through the
   pack's own scenes, and generates, verifies and wins campaigns for each of them.
5. Run `npm run dev`. The pack appears on the library shelf automatically, with no code changes.
