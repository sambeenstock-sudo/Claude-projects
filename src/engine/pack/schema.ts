/**
 * Universe pack schema — the single source of truth for pack shape.
 *
 * Everything in here is universe-agnostic: the engine defines the *mechanics vocabulary*
 * (genres, stats, item types, template keys) and packs supply the flavour.
 * Human-readable docs live in docs/pack-schema.md — keep the two in sync.
 */
import { z } from 'zod';

export const SCHEMA_VERSION = 1;

// ---------------------------------------------------------------------------
// Engine vocabulary
// ---------------------------------------------------------------------------

export const GENRES = [
  'space-opera',
  'science-fiction',
  'high-fantasy',
  'dark-fantasy',
  'urban-fantasy',
  'superhero',
  'horror',
  'post-apocalyptic',
  'cyberpunk',
  'steampunk',
  'mystery',
  'historical',
  'western',
  'military',
] as const;
export type Genre = (typeof GENRES)[number];

export const GENRE_LABELS: Record<Genre, string> = {
  'space-opera': 'Space Opera',
  'science-fiction': 'Science Fiction',
  'high-fantasy': 'High Fantasy',
  'dark-fantasy': 'Dark Fantasy',
  'urban-fantasy': 'Urban Fantasy',
  superhero: 'Superhero',
  horror: 'Horror',
  'post-apocalyptic': 'Post-Apocalyptic',
  cyberpunk: 'Cyberpunk',
  steampunk: 'Steampunk',
  mystery: 'Mystery',
  historical: 'Historical',
  western: 'Western',
  military: 'Military',
};

export const STATS = ['might', 'agility', 'wits', 'presence'] as const;
export type Stat = (typeof STATS)[number];

/** Default player-facing words. Packs can override any of them via `terms` in pack.yaml. */
export const DEFAULT_TERMS = {
  health: 'Health',
  level: 'Level',
  inventory: 'Inventory',
  abilities: 'Abilities',
  unarmed: 'bare hands',
  stats: {
    might: { name: 'Might', description: 'Strength and toughness. Raises your maximum health.' },
    agility: { name: 'Agility', description: 'Speed, balance and aim.' },
    wits: {
      name: 'Wits',
      description: 'Knowledge and cunning. Raises your maximum power, if you have any.',
    },
    presence: { name: 'Presence', description: 'Nerve, charm and force of personality.' },
  },
} as const satisfies {
  health: string;
  level: string;
  inventory: string;
  abilities: string;
  unarmed: string;
  stats: Record<Stat, { name: string; description: string }>;
};

/** Placeholders available in scene text and choice results. */
export const SCENE_PLACEHOLDERS = [
  'player',
  'role',
  'faction',
  'era',
  'location',
  'currency',
  'power',
] as const;

export const ITEM_TYPES = ['weapon', 'armor', 'consumable', 'quest', 'trinket'] as const;
export const EFFECT_KINDS = ['heal', 'restorePower', 'damage', 'buff'] as const;
export const FACTION_STANCES = ['heroic', 'neutral', 'villainous'] as const;

/**
 * Every text template the engine can ask a pack for, with the placeholders it supplies.
 * `requires: 'power'` keys are mandatory only when the pack defines a powerResource.
 */
export const TEMPLATE_KEYS = {
  intro: { placeholders: ['player', 'role', 'location', 'era'], required: true },
  'travel.depart': { placeholders: ['player', 'from', 'to'], required: true },
  'travel.arrive': { placeholders: ['player', 'location'], required: true },
  'combat.start': { placeholders: ['player', 'enemy', 'location'], required: true },
  'combat.playerHit': { placeholders: ['player', 'enemy', 'damage', 'weapon'], required: true },
  'combat.playerMiss': { placeholders: ['player', 'enemy', 'weapon'], required: true },
  'combat.enemyHit': { placeholders: ['player', 'enemy', 'damage'], required: true },
  'combat.enemyMiss': { placeholders: ['player', 'enemy'], required: true },
  'combat.victory': { placeholders: ['player', 'enemy'], required: true },
  'combat.defeat': { placeholders: ['player', 'enemy'], required: true },
  'combat.flee': { placeholders: ['player', 'enemy'], required: true },
  'power.use': { placeholders: ['player', 'power', 'amount', 'target'], required: 'power' },
  'power.insufficient': { placeholders: ['player', 'power'], required: 'power' },
  'loot.item': { placeholders: ['player', 'item'], required: true },
  'loot.currency': { placeholders: ['player', 'amount', 'currency'], required: true },
  rest: { placeholders: ['player', 'location'], required: true },
  'level.up': { placeholders: ['player', 'level'], required: true },
  'shop.greeting': { placeholders: ['player', 'location', 'currency'], required: false },
  // Skill checks and combat extras
  'check.success': {
    placeholders: ['player', 'stat', 'roll', 'modifier', 'total', 'difficulty'],
    required: true,
  },
  'check.failure': {
    placeholders: ['player', 'stat', 'roll', 'modifier', 'total', 'difficulty'],
    required: true,
  },
  'combat.fleeFail': { placeholders: ['player', 'enemy'], required: true },
  'ability.use': { placeholders: ['player', 'ability', 'target'], required: true },
  'item.use': { placeholders: ['player', 'item'], required: true },
  // Generated quests and campaigns
  'quest.offer': { placeholders: ['player', 'giver', 'description', 'location'], required: true },
  'quest.goal.rescue': { placeholders: ['player', 'giver', 'target', 'location'], required: true },
  'quest.goal.retrieve': { placeholders: ['player', 'giver', 'item', 'location'], required: true },
  'quest.goal.escort': { placeholders: ['player', 'giver', 'target', 'location'], required: true },
  'quest.goal.investigate': {
    placeholders: ['player', 'giver', 'mystery', 'location'],
    required: true,
  },
  'quest.goal.defeat': { placeholders: ['player', 'giver', 'enemy', 'location'], required: true },
  'complication.might': { placeholders: ['player', 'location'], required: true },
  'complication.agility': { placeholders: ['player', 'location'], required: true },
  'complication.wits': { placeholders: ['player', 'location'], required: true },
  'complication.presence': { placeholders: ['player', 'location'], required: true },
  'complication.ambush': { placeholders: ['player', 'enemy', 'location'], required: true },
  'quest.boss': { placeholders: ['player', 'enemy', 'location'], required: true },
  'quest.done.rescue': { placeholders: ['player', 'giver', 'target'], required: true },
  'quest.done.retrieve': { placeholders: ['player', 'giver', 'item'], required: true },
  'quest.done.escort': { placeholders: ['player', 'giver', 'target', 'location'], required: true },
  'quest.done.investigate': { placeholders: ['player', 'giver', 'mystery'], required: true },
  'quest.done.defeat': { placeholders: ['player', 'giver', 'enemy'], required: true },
  'campaign.intro': { placeholders: ['player', 'role', 'era', 'enemy'], required: true },
  'campaign.finale': { placeholders: ['player', 'enemy', 'location'], required: true },
  'campaign.victory': { placeholders: ['player', 'enemy'], required: true },
} as const satisfies Record<
  string,
  { placeholders: readonly string[]; required: boolean | 'power' }
>;
export type TemplateKey = keyof typeof TEMPLATE_KEYS;

// ---------------------------------------------------------------------------
// Building blocks
// ---------------------------------------------------------------------------

/** Ids are lowercase kebab-case: `river-guard`, `old-mill`. */
export const Id = z
  .string()
  .regex(/^[a-z0-9]+(?:-[a-z0-9]+)*$/, 'must be lowercase kebab-case, e.g. "river-guard"');

const Name = z.string().trim().min(1).max(60);
const ShortText = z.string().trim().min(1).max(160);
const LongText = z.string().trim().min(1).max(1200);
const EraList = z.array(Id).min(1).optional();
const PositiveInt = z.number().int().positive();
const NonNegInt = z.number().int().nonnegative();

const SceneText = z.string().trim().min(1).max(1200);

/** Role bonuses on top of point-buy: +1 or +2 to up to three stats, at most +3 in total. */
export const StatBonuses = z
  .strictObject({
    might: z.number().int().min(1).max(2).optional(),
    agility: z.number().int().min(1).max(2).optional(),
    wits: z.number().int().min(1).max(2).optional(),
    presence: z.number().int().min(1).max(2).optional(),
  })
  .refine(
    (b) => Object.values(b).reduce((a, v) => a + (v ?? 0), 0) <= 3,
    'stat bonuses may add up to at most +3',
  );

// ---------------------------------------------------------------------------
// pack.yaml — manifest
// ---------------------------------------------------------------------------

export const Era = z.strictObject({
  id: Id,
  name: Name,
  description: LongText,
});

export const Currency = z.strictObject({
  name: Name,
  plural: Name,
  symbol: z.string().trim().min(1).max(4).optional(),
});

export const PowerResource = z.strictObject({
  /** What the power is: "the Force", "magic". */
  name: Name,
  /** What the pool is counted in, as shown on the character sheet: "Force points", "mana". */
  points: Name,
  short: z.string().trim().min(1).max(4),
  description: LongText,
});

const StatTerm = z.strictObject({ name: Name, description: ShortText.optional() });

/** Universe-specific words for the character sheet. Everything is optional. */
export const Terms = z.strictObject({
  health: Name.optional(),
  level: Name.optional(),
  inventory: Name.optional(),
  abilities: Name.optional(),
  /** What the character fights with when carrying no weapon: "bare hands". */
  unarmed: Name.optional(),
  stats: z
    .strictObject({
      might: StatTerm.optional(),
      agility: StatTerm.optional(),
      wits: StatTerm.optional(),
      presence: StatTerm.optional(),
    })
    .optional(),
});

export const Manifest = z.strictObject({
  schemaVersion: z.literal(SCHEMA_VERSION),
  id: Id,
  name: Name,
  tagline: ShortText,
  description: LongText,
  genres: z.array(z.enum(GENRES)).min(1).max(4),
  tags: z.array(z.string().trim().min(1).max(30)).max(12).default([]),
  theme: z
    .strictObject({
      accent: z.string().regex(/^#[0-9a-fA-F]{6}$/, 'must be a 6-digit hex colour like "#ffcc00"'),
    })
    .optional(),
  eras: z.array(Era).min(1),
  currency: Currency,
  powerResource: PowerResource.nullable(),
  terms: Terms.optional(),
});

// ---------------------------------------------------------------------------
// Content files
// ---------------------------------------------------------------------------

export const Faction = z.strictObject({
  id: Id,
  name: Name,
  description: LongText,
  stance: z.enum(FACTION_STANCES),
  /** Whether players can join this faction at character creation. */
  playable: z.boolean().default(false),
  eras: EraList,
});

export const Role = z.strictObject({
  id: Id,
  name: Name,
  description: LongText,
  /** Playable factions this role can belong to. Omit to allow any faction, or none. */
  factions: z.array(Id).min(1).optional(),
  eras: EraList,
  nameList: Id,
  statBonuses: StatBonuses.default({}),
  /** 2–3 ability ids from abilities.yaml. */
  abilities: z.array(Id).min(2).max(3),
  health: PositiveInt.max(500),
  usesPower: z.boolean(),
  power: PositiveInt.max(500).optional(),
  startingLocation: Id,
  startingItems: z.array(Id).default([]),
  startingCurrency: NonNegInt,
});

export const Location = z.strictObject({
  id: Id,
  name: Name,
  description: LongText,
  region: Name.optional(),
  eras: EraList,
  danger: z.number().int().min(0).max(5),
  /** Two-way links: listing a connection on either side is enough. */
  connections: z.array(Id).default([]),
  /** Enemies that may appear here, picked by weight. */
  encounters: z.array(z.strictObject({ enemy: Id, weight: PositiveInt.max(100) })).default([]),
  /** What can be found here, picked by weight: an item, or an amount of money. */
  loot: z
    .array(
      z.union([
        z.strictObject({ item: Id, weight: PositiveInt.max(100) }),
        z.strictObject({
          currency: z.tuple([PositiveInt, PositiveInt]),
          weight: PositiveInt.max(100),
        }),
      ]),
    )
    .default([]),
  /** Item ids sold here. A non-empty shop requires the `shop.greeting` template. */
  shop: z.array(Id).default([]),
});

export const LootEntry = z.strictObject({
  item: Id,
  chance: z.number().gt(0).max(1),
});

export const Enemy = z.strictObject({
  id: Id,
  name: Name,
  description: LongText,
  faction: Id.optional(),
  eras: EraList,
  tier: z.number().int().min(1).max(5),
  health: PositiveInt.max(2000),
  attack: NonNegInt.max(100),
  defense: NonNegInt.max(100),
  /** Optional name list used to give individual enemies a personal name. */
  nameList: Id.optional(),
  loot: z.array(LootEntry).default([]),
  currency: z.tuple([NonNegInt, NonNegInt]).optional(),
});

export const Effect = z.strictObject({
  kind: z.enum(EFFECT_KINDS),
  amount: PositiveInt.max(1000),
  /** Only for `buff`. */
  stat: z.enum(STATS).optional(),
  /** Only for `buff`: number of turns. */
  turns: PositiveInt.max(20).optional(),
});

export const Item = z.strictObject({
  id: Id,
  name: Name,
  description: LongText,
  type: z.enum(ITEM_TYPES),
  value: NonNegInt,
  eras: EraList,
  attack: PositiveInt.max(100).optional(),
  defense: PositiveInt.max(100).optional(),
  effect: Effect.optional(),
});

/**
 * An ability a role starts with. Its effect works like an item effect: `damage` hits the
 * enemy, the rest affect the user. It costs `cost` power points; free abilities need
 * `uses` (per rest) so they can't be spammed.
 */
export const Ability = z.strictObject({
  id: Id,
  name: Name,
  description: LongText,
  cost: NonNegInt.max(100),
  uses: PositiveInt.max(10).optional(),
  /** Rounds to wait after using it in combat before it can be used again. */
  cooldown: NonNegInt.max(5).default(0),
  effect: Effect,
});

export const NameList = z.strictObject({
  given: z.array(Name).min(3),
  family: z.array(Name).min(1).optional(),
  epithets: z.array(Name).min(1).optional(),
});

// Records are keyed by plain strings; key validity is checked semantically so
// that typos produce a helpful "unknown template key" message.
export const NameLists = z.record(Id, NameList);
export const Templates = z.record(z.string(), z.array(z.string().trim().min(1).max(400)).min(1));

// ---------------------------------------------------------------------------
// Scenes: conditions, effects, text and choices
// ---------------------------------------------------------------------------

const OneOrMany = z.union([Id, z.array(Id).min(1)]);

/**
 * A condition has exactly one key. `stat`, `currency` and `power` mean "at least".
 * `role`, `faction` and `era` accept one id or a list (any of them matches).
 */
export interface Condition {
  item?: string;
  flag?: string;
  stat?: Partial<Record<Stat, number>>;
  role?: string | string[];
  faction?: string | string[];
  era?: string | string[];
  currency?: number;
  power?: number;
  all?: Condition[];
  any?: Condition[];
  not?: Condition;
}
export const CONDITION_KEYS = [
  'item',
  'flag',
  'stat',
  'role',
  'faction',
  'era',
  'currency',
  'power',
  'all',
  'any',
  'not',
] as const satisfies readonly (keyof Condition)[];

export const Condition: z.ZodType<Condition> = z.lazy(() =>
  z
    .strictObject({
      item: Id.optional(),
      flag: Id.optional(),
      stat: z
        .strictObject({
          might: z.number().int().min(1).max(20).optional(),
          agility: z.number().int().min(1).max(20).optional(),
          wits: z.number().int().min(1).max(20).optional(),
          presence: z.number().int().min(1).max(20).optional(),
        })
        .refine((s) => Object.keys(s).length > 0, 'name at least one stat')
        .optional(),
      role: OneOrMany.optional(),
      faction: OneOrMany.optional(),
      era: OneOrMany.optional(),
      currency: PositiveInt.optional(),
      power: PositiveInt.optional(),
      all: z.array(Condition).min(1).optional(),
      any: z.array(Condition).min(1).optional(),
      not: Condition.optional(),
    })
    .superRefine((c, ctx) => {
      const keys = Object.keys(c);
      if (keys.length !== 1) {
        ctx.addIssue({
          code: 'custom',
          message: `a condition needs exactly one of: ${CONDITION_KEYS.join(', ')} (found ${keys.length ? keys.join(', ') : 'none'})`,
        });
      }
    }),
);

/** A scene effect has exactly one key. Numbers are changes: `health: -5`, `currency: 20`. */
export interface SceneEffect {
  health?: number;
  power?: number;
  currency?: number;
  addItem?: string;
  removeItem?: string;
  setFlag?: string;
  clearFlag?: string;
  /** Full rest: restores health, power and ability uses. */
  rest?: true;
  /** Gain a level: +5 max health, +3 max power for power users. */
  levelUp?: true;
}
export const EFFECT_KEYS = [
  'health',
  'power',
  'currency',
  'addItem',
  'removeItem',
  'setFlag',
  'clearFlag',
  'rest',
  'levelUp',
] as const satisfies readonly (keyof SceneEffect)[];

const Delta = z
  .number()
  .int()
  .min(-10000)
  .max(10000)
  .refine((n) => n !== 0, 'must not be 0');

export const SceneEffect: z.ZodType<SceneEffect> = z
  .strictObject({
    health: Delta.optional(),
    power: Delta.optional(),
    currency: Delta.optional(),
    addItem: Id.optional(),
    removeItem: Id.optional(),
    setFlag: Id.optional(),
    clearFlag: Id.optional(),
    rest: z.literal(true).optional(),
    levelUp: z.literal(true).optional(),
  })
  .superRefine((e, ctx) => {
    const keys = Object.keys(e);
    if (keys.length !== 1) {
      ctx.addIssue({
        code: 'custom',
        message: `an effect needs exactly one of: ${EFFECT_KEYS.join(', ')} (found ${keys.length ? keys.join(', ') : 'none'})`,
      });
    }
  });

/** A paragraph is plain text, or text shown only when its condition holds. */
export const Paragraph = z.union([SceneText, z.strictObject({ text: SceneText, when: Condition })]);

/** Where a skill check or fight leads: effects, optional text, then the next scene. */
export const Outcome = z.strictObject({
  effects: z.array(SceneEffect).default([]),
  result: SceneText.optional(),
  next: Id,
});

/** d20 + stat modifier against a difficulty. */
export const SkillCheck = z.strictObject({
  stat: z.enum(STATS),
  difficulty: z.number().int().min(2).max(30),
  success: Outcome,
  failure: Outcome,
});

/**
 * A fight against a pack enemy. Stats default to the enemy's own; generated quests override
 * them to fit the character. Losing the fight ends the adventure in defeat.
 */
export const Fight = z.strictObject({
  enemy: Id,
  /** Display name, e.g. a personal name from the enemy's name list. */
  name: Name.optional(),
  health: PositiveInt.max(5000).optional(),
  attack: NonNegInt.max(200).optional(),
  defense: NonNegInt.max(30).optional(),
  /** Added to the enemy's d20 attack roll. Defaults to its tier. */
  hitBonus: z.number().int().min(-5).max(30).optional(),
  canFlee: z.boolean().default(true),
  win: Outcome,
  /** Where fleeing leads. Required when canFlee is true. */
  flee: Outcome.optional(),
});

/**
 * A choice applies its `effects` (costs), then does exactly one of: go to `next`, make a
 * skill `check`, or start a `fight`.
 */
export const Choice = z.strictObject({
  text: ShortText,
  /** The choice can only be taken when this holds. */
  when: Condition.optional(),
  /** Hide the choice entirely while locked, instead of showing it with the reason. */
  hideWhenLocked: z.boolean().default(false),
  effects: z.array(SceneEffect).default([]),
  /** Optional text shown after the choice is made. */
  result: SceneText.optional(),
  /** Next scene id, or `end` to finish the adventure. */
  next: Id.optional(),
  check: SkillCheck.optional(),
  fight: Fight.optional(),
});

export const Scene = z.strictObject({
  id: Id,
  title: Name,
  location: Id.optional(),
  /** Opening scenes are where adventures start. */
  opening: z.boolean().default(false),
  /** Openings only: which characters start here (era, role and faction conditions only). */
  when: Condition.optional(),
  text: z.array(Paragraph).min(1),
  choices: z.array(Choice).min(1),
});

/** `next: end` finishes the adventure; no scene may use this id. */
export const END_SCENE = 'end';

// ---------------------------------------------------------------------------
// quests.yaml: building blocks for generated quests
// ---------------------------------------------------------------------------

export const GOAL_TYPES = ['rescue', 'retrieve', 'escort', 'investigate', 'defeat'] as const;
export type GoalType = (typeof GOAL_TYPES)[number];

export const QuestGiver = z.strictObject({
  id: Id,
  name: Name,
  /** A short phrase: "a nervous Bothan information broker". */
  description: ShortText,
  location: Id,
  faction: Id.optional(),
  eras: EraList,
});

export const Quests = z.strictObject({
  givers: z.array(QuestGiver).min(1),
  /** People to rescue or escort: a name from `nameList`, plus one of `descriptions`. */
  people: z.strictObject({
    nameList: Id,
    descriptions: z.array(ShortText).min(2),
  }),
  /** Mysteries to investigate, as noun phrases: "lights moving on the old ridge". */
  mysteries: z.array(ShortText).min(2),
  /** Enemy ids that can lead a quest. The highest-tier one becomes the campaign's final boss. */
  bosses: z.array(Id).min(1),
});

// ---------------------------------------------------------------------------
// Assembled pack
// ---------------------------------------------------------------------------

export const Pack = Manifest.extend({
  factions: z.array(Faction).default([]),
  roles: z.array(Role).min(1),
  locations: z.array(Location).min(1),
  enemies: z.array(Enemy).min(1),
  items: z.array(Item).default([]),
  abilities: z.array(Ability).min(1),
  scenes: z.array(Scene).min(1),
  quests: Quests,
  names: NameLists.refine((v) => Object.keys(v).length > 0, 'define at least one name list'),
  templates: Templates,
});

export type Manifest = z.infer<typeof Manifest>;
export type Era = z.infer<typeof Era>;
export type Faction = z.infer<typeof Faction>;
export type Role = z.infer<typeof Role>;
export type Location = z.infer<typeof Location>;
export type Enemy = z.infer<typeof Enemy>;
export type Item = z.infer<typeof Item>;
export type NameList = z.infer<typeof NameList>;
export type Ability = z.infer<typeof Ability>;
export type Scene = z.infer<typeof Scene>;
export type Choice = z.infer<typeof Choice>;
export type Paragraph = z.infer<typeof Paragraph>;
export type PowerResource = z.infer<typeof PowerResource>;
export type Outcome = z.infer<typeof Outcome>;
export type SkillCheck = z.infer<typeof SkillCheck>;
export type Fight = z.infer<typeof Fight>;
export type QuestGiver = z.infer<typeof QuestGiver>;
export type Quests = z.infer<typeof Quests>;
export type Pack = z.infer<typeof Pack>;

/**
 * Which YAML file in a pack folder owns each top-level key.
 * Content files hold exactly one top-level key named after the file.
 */
export const PACK_FILES = {
  'pack.yaml': Object.keys(Manifest.shape),
  'factions.yaml': ['factions'],
  'roles.yaml': ['roles'],
  'locations.yaml': ['locations'],
  'enemies.yaml': ['enemies'],
  'items.yaml': ['items'],
  'abilities.yaml': ['abilities'],
  'scenes.yaml': ['scenes'],
  'quests.yaml': ['quests'],
  'names.yaml': ['names'],
  'templates.yaml': ['templates'],
} as const satisfies Record<string, readonly string[]>;
export type PackFileName = keyof typeof PACK_FILES;

export function fileForKey(key: string): PackFileName {
  for (const [file, keys] of Object.entries(PACK_FILES)) {
    if ((keys as readonly string[]).includes(key)) return file as PackFileName;
  }
  return 'pack.yaml';
}
