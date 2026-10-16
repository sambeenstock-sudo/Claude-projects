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

export const STATS = ['might', 'agility', 'wits', 'presence', 'resolve'] as const;
export type Stat = (typeof STATS)[number];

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

export const StatBlock = z.strictObject({
  might: z.number().int().min(1).max(10),
  agility: z.number().int().min(1).max(10),
  wits: z.number().int().min(1).max(10),
  presence: z.number().int().min(1).max(10),
  resolve: z.number().int().min(1).max(10),
});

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
  name: Name,
  short: z.string().trim().min(1).max(4),
  description: LongText,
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
});

// ---------------------------------------------------------------------------
// Content files
// ---------------------------------------------------------------------------

export const Faction = z.strictObject({
  id: Id,
  name: Name,
  description: LongText,
  stance: z.enum(FACTION_STANCES),
  eras: EraList,
});

export const Role = z.strictObject({
  id: Id,
  name: Name,
  description: LongText,
  faction: Id.optional(),
  eras: EraList,
  nameList: Id,
  stats: StatBlock,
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
  /** Enemy ids that may appear here. */
  encounters: z.array(Id).default([]),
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
// Assembled pack
// ---------------------------------------------------------------------------

export const Pack = Manifest.extend({
  factions: z.array(Faction).default([]),
  roles: z.array(Role).min(1),
  locations: z.array(Location).min(1),
  enemies: z.array(Enemy).min(1),
  items: z.array(Item).default([]),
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
