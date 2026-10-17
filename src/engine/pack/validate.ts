/**
 * Pack validator: shape (Zod) + semantics (references, graph, templates, mechanics).
 */
import type { z } from 'zod';
import { placeholdersIn, templateSyntaxErrors } from '../text/template';
import { probeCharacter } from '../character/character';
import { evaluate } from '../scene/conditions';
import { sceneProblems } from '../scene/verify';
import { assemblePack, type PackError, type PackFiles } from './assemble';
import { availableIn, factionOptions, roleOptions } from './query';
import { fileForKey, Manifest, Pack, TEMPLATE_KEYS, type TemplateKey } from './schema';

export type { PackError, PackFiles } from './assemble';

export type ValidationResult<T> = { ok: true; value: T } | { ok: false; errors: PackError[] };

/** Assemble + fully validate one pack folder. `folderName`, if given, must equal the pack id. */
export function loadPack(files: PackFiles, folderName?: string): ValidationResult<Pack> {
  const { raw, errors } = assemblePack(files);
  if (errors.length > 0) return { ok: false, errors };
  const result = validatePack(raw);
  if (result.ok && folderName !== undefined && result.value.id !== folderName) {
    return {
      ok: false,
      errors: [
        {
          file: 'pack.yaml',
          path: 'id',
          message: `id "${result.value.id}" must match the folder name "${folderName}"`,
        },
      ],
    };
  }
  return result;
}

/** Validate just the manifest (pack.yaml) — enough to list a pack in the library. */
export function validateManifest(raw: unknown): ValidationResult<Manifest> {
  const parsed = Manifest.safeParse(raw);
  if (!parsed.success) return { ok: false, errors: zodErrors(parsed.error, 'pack.yaml') };
  const errors: PackError[] = [];
  checkUnique(parsed.data.eras, 'eras', errors);
  return errors.length > 0 ? { ok: false, errors } : { ok: true, value: parsed.data };
}

export function validatePack(raw: unknown): ValidationResult<Pack> {
  const parsed = Pack.safeParse(raw);
  if (!parsed.success) return { ok: false, errors: zodErrors(parsed.error) };
  const errors = semanticErrors(parsed.data);
  return errors.length > 0 ? { ok: false, errors } : { ok: true, value: parsed.data };
}

export function formatPackError(e: PackError): string {
  return e.path ? `${e.file} › ${e.path}: ${e.message}` : `${e.file}: ${e.message}`;
}

// ---------------------------------------------------------------------------

function zodErrors(error: z.ZodError, fixedFile?: string): PackError[] {
  return error.issues.map((issue) => {
    const path = formatPath(issue.path);
    const top = issue.path[0];
    const file = fixedFile ?? (typeof top === 'string' ? fileForKey(top) : 'pack.yaml');
    return { file, path, message: issue.message };
  });
}

function formatPath(path: readonly PropertyKey[]): string {
  let out = '';
  for (const part of path) {
    if (typeof part === 'number') out += `[${part}]`;
    else if (typeof part === 'string' && /^[A-Za-z_][\w-]*$/.test(part))
      out += out ? `.${part}` : part;
    else out += `[${JSON.stringify(String(part))}]`;
  }
  return out;
}

function semanticErrors(pack: Pack): PackError[] {
  const errors: PackError[] = [];
  const err = (path: string, message: string) => {
    const top = path.split(/[.[]/)[0] ?? '';
    errors.push({ file: fileForKey(top), path, message });
  };

  // --- unique ids ----------------------------------------------------------
  checkUnique(pack.eras, 'eras', errors);
  checkUnique(pack.factions, 'factions', errors);
  checkUnique(pack.roles, 'roles', errors);
  checkUnique(pack.locations, 'locations', errors);
  checkUnique(pack.enemies, 'enemies', errors);
  checkUnique(pack.items, 'items', errors);
  checkUnique(pack.abilities, 'abilities', errors);

  const eraIds = new Set(pack.eras.map((e) => e.id));
  const factionIds = new Set(pack.factions.map((f) => f.id));
  const locationIds = new Set(pack.locations.map((l) => l.id));
  const enemyIds = new Set(pack.enemies.map((e) => e.id));
  const itemIds = new Set(pack.items.map((i) => i.id));
  const nameListIds = new Set(Object.keys(pack.names));
  const abilityIds = new Set(pack.abilities.map((a) => a.id));
  const locationsById = new Map(pack.locations.map((l) => [l.id, l]));
  const factionsById = new Map(pack.factions.map((f) => [f.id, f]));
  const abilitiesById = new Map(pack.abilities.map((a) => [a.id, a]));
  const hasPower = pack.powerResource !== null;

  const ref = (path: string, id: string | undefined, known: Set<string>, kind: string) => {
    if (id !== undefined && !known.has(id)) err(path, `unknown ${kind} "${id}"`);
  };
  const refs = (
    path: string,
    ids: readonly string[] | undefined,
    known: Set<string>,
    kind: string,
  ) => ids?.forEach((id, i) => ref(`${path}[${i}]`, id, known, kind));

  // --- eras ----------------------------------------------------------------
  const collections = ['factions', 'roles', 'locations', 'enemies', 'items'] as const;
  for (const key of collections) {
    pack[key].forEach((entry, i) => refs(`${key}[${i}].eras`, entry.eras, eraIds, 'era'));
  }

  // --- roles ---------------------------------------------------------------
  pack.roles.forEach((role, i) => {
    const p = `roles[${i}]`;
    refs(`${p}.factions`, role.factions, factionIds, 'faction');
    role.factions?.forEach((id, j) => {
      const faction = factionsById.get(id);
      if (faction && !faction.playable) {
        err(`${p}.factions[${j}]`, `faction "${id}" is not playable; set playable: true on it`);
      }
    });
    if (role.factions) {
      for (const era of role.eras ?? [...eraIds]) {
        const any = role.factions.some((id) => availableIn(factionsById.get(id)?.eras, era));
        if (!any)
          err(
            `${p}.factions`,
            `none of these factions exist in era "${era}", where this role is playable`,
          );
      }
    }
    ref(`${p}.nameList`, role.nameList, nameListIds, 'name list');
    refs(`${p}.abilities`, role.abilities, abilityIds, 'ability');
    if (new Set(role.abilities).size !== role.abilities.length) {
      err(`${p}.abilities`, 'lists the same ability twice');
    }
    role.abilities.forEach((id, j) => {
      const ability = abilitiesById.get(id);
      if (ability && ability.cost > 0 && !role.usesPower) {
        err(`${p}.abilities[${j}]`, `"${id}" costs power but this role does not use power`);
      }
    });
    ref(`${p}.startingLocation`, role.startingLocation, locationIds, 'location');
    refs(`${p}.startingItems`, role.startingItems, itemIds, 'item');

    if (role.usesPower && pack.powerResource === null) {
      err(`${p}.usesPower`, 'role uses power but the pack has no powerResource');
    }
    if (role.usesPower && role.power === undefined) {
      err(`${p}.power`, 'required when usesPower is true');
    }
    if (!role.usesPower && role.power !== undefined) {
      err(`${p}.power`, 'only allowed when usesPower is true');
    }

    const start = locationsById.get(role.startingLocation);
    if (start) {
      for (const era of role.eras ?? [...eraIds]) {
        if (!availableIn(start.eras, era)) {
          err(
            `${p}.startingLocation`,
            `"${start.id}" does not exist in era "${era}", where this role is playable`,
          );
        }
      }
    }
  });

  // --- locations -----------------------------------------------------------
  pack.locations.forEach((loc, i) => {
    const p = `locations[${i}]`;
    refs(`${p}.connections`, loc.connections, locationIds, 'location');
    loc.encounters.forEach((e, j) =>
      ref(`${p}.encounters[${j}].enemy`, e.enemy, enemyIds, 'enemy'),
    );
    loc.loot.forEach((entry, j) => {
      if ('item' in entry) ref(`${p}.loot[${j}].item`, entry.item, itemIds, 'item');
      else if (entry.currency[0] > entry.currency[1]) {
        err(`${p}.loot[${j}].currency`, 'minimum must not exceed maximum');
      }
    });
    refs(`${p}.shop`, loc.shop, itemIds, 'item');
    if (loc.connections.includes(loc.id))
      err(`${p}.connections`, 'a location cannot connect to itself');
  });
  checkConnected(pack, err);

  // --- enemies -------------------------------------------------------------
  pack.enemies.forEach((enemy, i) => {
    const p = `enemies[${i}]`;
    ref(`${p}.faction`, enemy.faction, factionIds, 'faction');
    ref(`${p}.nameList`, enemy.nameList, nameListIds, 'name list');
    enemy.loot.forEach((l, j) => ref(`${p}.loot[${j}].item`, l.item, itemIds, 'item'));
    if (enemy.currency && enemy.currency[0] > enemy.currency[1]) {
      err(`${p}.currency`, 'minimum must not exceed maximum');
    }
  });

  // --- items ---------------------------------------------------------------
  pack.items.forEach((item, i) => {
    const p = `items[${i}]`;
    if (item.type === 'weapon' && item.attack === undefined)
      err(`${p}.attack`, 'weapons need an attack value');
    if (item.type !== 'weapon' && item.attack !== undefined)
      err(`${p}.attack`, 'only weapons have attack');
    if (item.type === 'armor' && item.defense === undefined)
      err(`${p}.defense`, 'armor needs a defense value');
    if (item.type !== 'armor' && item.defense !== undefined)
      err(`${p}.defense`, 'only armor has defense');
    if (item.type === 'consumable' && !item.effect)
      err(`${p}.effect`, 'consumables need an effect');
    if (item.effect) checkEffect(item.effect, `${p}.effect`);
  });

  // --- abilities -----------------------------------------------------------
  pack.abilities.forEach((ability, i) => {
    const p = `abilities[${i}]`;
    checkEffect(ability.effect, `${p}.effect`);
    if (ability.cost > 0 && !hasPower) {
      err(`${p}.cost`, 'abilities can only cost power when the pack defines a powerResource');
    }
    if (ability.cost === 0 && ability.uses === undefined) {
      err(`${p}.uses`, 'free abilities need "uses" (times per rest)');
    }
  });

  // --- scenes --------------------------------------------------------------
  for (const problem of sceneProblems(pack, pack.scenes)) err(problem.path, problem.message);
  checkCoverage(pack, err);

  // --- quests --------------------------------------------------------------
  checkQuests(pack, err);

  // --- templates -----------------------------------------------------------
  const hasShop = pack.locations.some((l) => l.shop.length > 0);
  for (const [key, spec] of Object.entries(TEMPLATE_KEYS)) {
    const needed =
      spec.required === true ||
      (spec.required === 'power' && hasPower) ||
      (key === 'shop.greeting' && hasShop);
    if (needed && !(key in pack.templates)) {
      err(`templates`, `missing required template "${key}"`);
    }
  }
  for (const [key, variants] of Object.entries(pack.templates)) {
    const p = `templates[${JSON.stringify(key)}]`;
    if (!Object.hasOwn(TEMPLATE_KEYS, key)) {
      err(p, `unknown template key "${key}"`);
      continue;
    }
    const spec = TEMPLATE_KEYS[key as TemplateKey];
    if (spec.required === 'power' && !hasPower) {
      err(p, 'power templates are only allowed when the pack defines a powerResource');
    }
    const allowed: readonly string[] = spec.placeholders;
    variants.forEach((text, j) => {
      for (const problem of templateSyntaxErrors(text)) err(`${p}[${j}]`, problem);
      for (const name of placeholdersIn(text)) {
        if (name !== '' && !allowed.includes(name)) {
          err(
            `${p}[${j}]`,
            `unknown placeholder "{${name}}"; allowed: ${allowed.map((a) => `{${a}}`).join(' ')}`,
          );
        }
      }
    });
  }

  return errors;

  function checkEffect(fx: Pack['items'][number]['effect'] & object, path: string) {
    const isBuff = fx.kind === 'buff';
    if (isBuff && (fx.stat === undefined || fx.turns === undefined)) {
      err(path, 'buff effects need both "stat" and "turns"');
    }
    if (!isBuff && (fx.stat !== undefined || fx.turns !== undefined)) {
      err(path, '"stat" and "turns" are only allowed on buff effects');
    }
    if (fx.kind === 'restorePower' && !hasPower) {
      err(`${path}.kind`, 'restorePower needs the pack to define a powerResource');
    }
  }
}

type ErrFn = (path: string, message: string) => void;

/** Every era must be playable, and every era/faction/role combination needs an opening scene. */
function checkCoverage(pack: Pack, err: ErrFn) {
  for (const era of pack.eras) {
    const factions = factionOptions(pack, era.id);
    if (factions.length === 0) {
      err('eras', `no role can be played in era "${era.id}"`);
      continue;
    }
    for (const faction of factions) {
      const factionId = faction?.id ?? null;
      for (const role of roleOptions(pack, era.id, factionId)) {
        const probe = probeCharacter(era.id, factionId, role.id);
        const ctx = { character: probe, flags: new Set<string>() };
        const covered = pack.scenes.some(
          (s) => s.opening && (s.when === undefined || evaluate(s.when, ctx)),
        );
        if (!covered) {
          err(
            'scenes',
            `no opening scene for a ${role.id} in era "${era.id}" with ${factionId ? `faction "${factionId}"` : 'no faction'}`,
          );
        }
      }
    }
  }
}

/**
 * quests.yaml: references resolve, and every era has what the quest generator needs
 * (a quest giver, a boss, and a location other than the giver's).
 */
function checkQuests(pack: Pack, err: ErrFn) {
  const q = pack.quests;
  const locationIds = new Set(pack.locations.map((l) => l.id));
  const factionIds = new Set(pack.factions.map((f) => f.id));
  const eraIds = new Set(pack.eras.map((e) => e.id));
  const enemiesById = new Map(pack.enemies.map((e) => [e.id, e]));

  const seen = new Map<string, number>();
  q.givers.forEach((g, i) => {
    const p = `quests.givers[${i}]`;
    const first = seen.get(g.id);
    if (first !== undefined)
      err(`${p}.id`, `duplicate id "${g.id}" (first used at quests.givers[${first}])`);
    else seen.set(g.id, i);
    if (!locationIds.has(g.location)) err(`${p}.location`, `unknown location "${g.location}"`);
    if (g.faction !== undefined && !factionIds.has(g.faction))
      err(`${p}.faction`, `unknown faction "${g.faction}"`);
    g.eras?.forEach((e, j) => {
      if (!eraIds.has(e)) err(`${p}.eras[${j}]`, `unknown era "${e}"`);
    });
  });
  if (!(q.people.nameList in pack.names)) {
    err('quests.people.nameList', `unknown name list "${q.people.nameList}"`);
  }
  q.bosses.forEach((id, i) => {
    if (!enemiesById.has(id)) err(`quests.bosses[${i}]`, `unknown enemy "${id}"`);
  });

  for (const era of pack.eras) {
    if (!q.givers.some((g) => availableIn(g.eras, era.id))) {
      err('quests.givers', `no quest giver is available in era "${era.id}"`);
    }
    if (!q.bosses.some((id) => availableIn(enemiesById.get(id)?.eras, era.id))) {
      err('quests.bosses', `no boss is available in era "${era.id}"`);
    }
    const places = pack.locations.filter((l) => availableIn(l.eras, era.id));
    if (places.length < 2)
      err('locations', `era "${era.id}" needs at least two locations for quests`);
  }
}

function checkUnique(list: readonly { id: string }[], key: string, errors: PackError[]) {
  const seen = new Map<string, number>();
  list.forEach((entry, i) => {
    const first = seen.get(entry.id);
    if (first !== undefined) {
      errors.push({
        file: fileForKey(key),
        path: `${key}[${i}].id`,
        message: `duplicate id "${entry.id}" (first used at ${key}[${first}])`,
      });
    } else {
      seen.set(entry.id, i);
    }
  });
}

/** Every location must be reachable from the first role's starting location (links are two-way). */
function checkConnected(pack: Pack, err: (path: string, message: string) => void) {
  const start = pack.roles[0]?.startingLocation;
  const ids = new Set(pack.locations.map((l) => l.id));
  if (!start || !ids.has(start)) return;

  const adjacency = new Map<string, Set<string>>([...ids].map((id) => [id, new Set<string>()]));
  for (const loc of pack.locations) {
    for (const other of loc.connections) {
      if (!ids.has(other)) continue;
      adjacency.get(loc.id)?.add(other);
      adjacency.get(other)?.add(loc.id);
    }
  }

  const reached = new Set([start]);
  const queue = [start];
  while (queue.length > 0) {
    const current = queue.shift() as string;
    for (const next of adjacency.get(current) ?? []) {
      if (!reached.has(next)) {
        reached.add(next);
        queue.push(next);
      }
    }
  }

  pack.locations.forEach((loc, i) => {
    if (!reached.has(loc.id)) {
      err(`locations[${i}]`, `"${loc.id}" cannot be reached from starting location "${start}"`);
    }
  });
}
