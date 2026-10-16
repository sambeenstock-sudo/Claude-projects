/**
 * Pack validator: shape (Zod) + semantics (references, graph, templates, mechanics).
 */
import type { z } from 'zod';
import { placeholdersIn, templateSyntaxErrors } from '../text/template';
import { assemblePack, type PackError, type PackFiles } from './assemble';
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

  const eraIds = new Set(pack.eras.map((e) => e.id));
  const factionIds = new Set(pack.factions.map((f) => f.id));
  const locationIds = new Set(pack.locations.map((l) => l.id));
  const enemyIds = new Set(pack.enemies.map((e) => e.id));
  const itemIds = new Set(pack.items.map((i) => i.id));
  const nameListIds = new Set(Object.keys(pack.names));
  const locationsById = new Map(pack.locations.map((l) => [l.id, l]));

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

  // --- factions ------------------------------------------------------------
  // (no outgoing references yet)

  // --- roles ---------------------------------------------------------------
  pack.roles.forEach((role, i) => {
    const p = `roles[${i}]`;
    ref(`${p}.faction`, role.faction, factionIds, 'faction');
    ref(`${p}.nameList`, role.nameList, nameListIds, 'name list');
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
    refs(`${p}.encounters`, loc.encounters, enemyIds, 'enemy');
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
    const fx = item.effect;
    if (fx) {
      const isBuff = fx.kind === 'buff';
      if (isBuff && (fx.stat === undefined || fx.turns === undefined)) {
        err(`${p}.effect`, 'buff effects need both "stat" and "turns"');
      }
      if (!isBuff && (fx.stat !== undefined || fx.turns !== undefined)) {
        err(`${p}.effect`, '"stat" and "turns" are only allowed on buff effects');
      }
      if (fx.kind === 'restorePower' && pack.powerResource === null) {
        err(`${p}.effect.kind`, 'restorePower needs the pack to define a powerResource');
      }
    }
  });

  // --- templates -----------------------------------------------------------
  const hasPower = pack.powerResource !== null;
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
}

function availableIn(eras: readonly string[] | undefined, era: string): boolean {
  return eras === undefined || eras.includes(era);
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
