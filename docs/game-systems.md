# Game systems

How the engine turns pack data into play. Everything random goes through the seeded RNG stored in
the game state, so a run is fully reproducible from its seed and the player's choices.

Code: `src/engine/dice.ts`, `src/engine/combat/`, `src/engine/quest/`, `src/engine/scene/runner.ts`.

## Skill checks

`d20 + modifier ≥ difficulty`, where the modifier is `stat − 3` (stats start at 3, so −2 … +7).
A natural 20 always succeeds; a natural 1 always fails. The log shows the die, the sum and the
result, followed by the pack's `check.success` / `check.failure` narration. Choice buttons show
the stat, the difficulty and the chance of success before the player commits.

| Difficulty | Meaning  | With +2 |
| ---------- | -------- | ------- |
| 8          | easy     | 75%     |
| 12         | moderate | 55%     |
| 15         | hard     | 40%     |
| 18         | heroic   | 25%     |

## Combat

Turn-based. Each round the player acts, then the enemy (if still standing) attacks, then buffs and
cooldowns tick down.

| Roll          | Hits when                                                     | Damage                               |
| ------------- | ------------------------------------------------------------- | ------------------------------------ |
| Player attack | d20 + Agility modifier ≥ 10 + enemy defence                   | best weapon + ½ Might modifier + 0–2 |
| Enemy attack  | d20 + enemy hit bonus ≥ 10 + best armour + ½ Agility modifier | enemy attack −1 … +1 (min 1)         |

Natural 20s hit and natural 1s miss. Unarmed characters hit for 2 (`terms.unarmed` names it).

Player actions:

- **Attack** with the best weapon carried.
- **Ability**: costs power points (`cost`) or a use (`uses` per rest), and may have a `cooldown`
  in rounds. `damage` always lands; `heal`, `restorePower` and `buff` affect the user. Buffs add to
  a stat for their `turns`, which changes attack, damage and defence while they last.
- **Item**: use a consumable (one is used up).
- **Flee** (when allowed): Agility check against 11. On a failure the enemy still gets its attack.

Winning rolls the enemy's own `loot` chances and `currency` range. Losing ends the adventure.

## Random encounters and loot

- Travelling passes through each location on the shortest route (two-way connections, places
  that exist in the era). Each place has a `danger × 12%` chance of an encounter, picked by
  weight from its `encounters` table.
- Location `loot` tables are rolled by weight: an item, or money in a range.

## The quest generator

`generateCampaign(pack, character, seed)` builds a short campaign of three quests (configurable).
Each quest is assembled from pack pieces:

1. **Offer**: a quest giver (the player's own faction is favoured; villainous factions only
   for their own members) and a **goal**: rescue, retrieve, escort, investigate or defeat. Goals
   don't repeat until they must. Retrieve needs a quest item; the final quest is always defeat.
2. **Travel** from the giver's location to the quest location, with random encounters along the
   route (minion fights you can flee).
3. **2–3 complications** at the location: a skill check offering two different stats, plus
   "call on the power" for power users (spend 3 points to succeed outright), or an ambush (an
   elite fight, at most one per quest). A failed check costs 8% of maximum health but always
   leads onward. Successes sometimes turn up loot from the location's table.
4. **Camp**: a full rest before the boss.
5. **Boss**: an enemy from `quests.bosses`, fought without escape.
6. **Reward**: money, a roll on the location's loot table, a level, and a full rest.

The campaign opens with `campaign.intro` (the character starts rested), names its **nemesis** up
front, and ends with the final quest's boss — the strongest boss in the era — in
`campaign.finale`, then `campaign.victory`.

All prose comes from the pack's templates, so each universe sounds like itself. The engine only
adds short, neutral labels ("Accept", "Rely on your Lore", "Face Malek the Sith Lord").

The result is ordinary scenes, played by the same runner as a pack's own adventure, so the scene
verifier and the save format work the same way for both.

## Balance

Generated fights keep the pack enemy's name, description and loot, but their numbers are fitted
to the character (`combat/balance.ts`): in expectation, a fight lasts a set number of rounds and
costs a set share of maximum health.

| Rank   | Where                | Rounds | Health cost |
| ------ | -------------------- | ------ | ----------- |
| Minion | travel encounters    | 2      | 12%         |
| Elite  | ambush complications | 3      | 20%         |
| Boss   | end of each quest    | 4      | 30%         |

To keep fights fair rather than swingy, the player's hit chance is kept at 70% or better (when
their Agility allows) and the enemy's at about 60%. Because the cost is fixed by rank, armour
does not change how much a generated fight hurts; it matters in hand-written fights, which use the
pack's own numbers. Later quests add 10% enemy health per level.

## Every generated quest is completable

Two guarantees, both tested:

1. **Structure** (`quest/verify.ts`): the scenes pass the same checks as hand-written ones, the
   scene graph has no loops and every path reaches the end, failed checks lead onward, every quest
   has 2–3 complications and an inescapable boss, and the final boss is among the strongest.
2. **A winning line exists**: before returning a campaign, the generator plays it with the
   reference player (`quest/autoplay.ts`) on the exact seed the game will use. If that player
   loses, every fight is eased by 15% and the campaign rebuilt, until it wins. The campaign
   records its `difficulty` and that it was `proven`.

The tests generate, verify and win campaigns for every era/faction/role combination of every pack
across many seeds, and also check that easing is rare (under 2%; in practice about 0.1%, by one
step), so the balance itself stays honest.
