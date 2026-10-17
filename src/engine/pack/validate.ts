/**
 * Pack validator: shape (Zod) + semantics (references, graph, templates, mechanics).
 */
import type { z } from 'zod';
import { placeholdersIn, templateSyntaxErrors } from '../text/template';
import type { Character } from '../character/character';
import { evaluate, walkCondition } from '../scene/conditions';
import { assemblePack, type PackError, type PackFiles } from './assemble';
import { availableIn, factionOptions, roleOptions } from './query';
import {
  END_SCENE,
  fileForKey,
  Manifest,
  Pack,
  SCENE_PLACEHOLDERS,
  TEMPLATE_KEYS,
  type Condition,
  type TemplateKey,
} from './schema';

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
  checkUnique(pack.scenes, 'scenes', errors);

  const eraIds = new Set(pack.eras.map((e) => e.id));
  const factionIds = new Set(pack.factions.map((f) => f.id));
  const locationIds = new Set(pack.locations.map((l) => l.id));
  const enemyIds = new Set(pack.enemies.map((e) => e.id));
  const itemIds = new Set(pack.items.map((i) => i.id));
  const nameListIds = new Set(Object.keys(pack.names));
  const roleIds = new Set(pack.roles.map((r) => r.id));
  const abilityIds = new Set(pack.abilities.map((a) => a.id));
  const sceneIds = new Set(pack.scenes.map((s) => s.id));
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
  checkScenes(pack, err, { itemIds, roleIds, factionIds, eraIds, sceneIds, locationIds, hasPower });
  checkCoverage(pack, err);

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

interface KnownIds {
  itemIds: Set<string>;
  roleIds: Set<string>;
  factionIds: Set<string>;
  eraIds: Set<string>;
  sceneIds: Set<string>;
  locationIds: Set<string>;
  hasPower: boolean;
}

function checkScenes(pack: Pack, err: ErrFn, known: KnownIds) {
  const setFlags = new Set<string>();
  for (const scene of pack.scenes) {
    for (const choice of scene.choices) {
      for (const fx of choice.effects) if (fx.setFlag) setFlags.add(fx.setFlag);
    }
  }

  const checkCondition = (cond: Condition, path: string) => {
    for (const { key, value, path: sub } of walkCondition(cond)) {
      const at = `${path}${sub}`;
      const ids =
        typeof value === 'string' ? [value] : Array.isArray(value) ? (value as string[]) : [];
      const lookup: Partial<Record<keyof Condition, [Set<string>, string]>> = {
        item: [known.itemIds, 'item'],
        role: [known.roleIds, 'role'],
        faction: [known.factionIds, 'faction'],
        era: [known.eraIds, 'era'],
      };
      const entry = lookup[key];
      if (entry) {
        for (const id of ids) if (!entry[0].has(id)) err(at, `unknown ${entry[1]} "${id}"`);
      }
      if (key === 'flag' && typeof value === 'string' && !setFlags.has(value)) {
        err(at, `flag "${value}" is checked but no choice ever sets it`);
      }
      if (key === 'power' && !known.hasPower) err(at, 'the pack has no powerResource');
    }
  };

  const checkText = (text: string, path: string, hasLocation: boolean) => {
    for (const problem of templateSyntaxErrors(text)) err(path, problem);
    for (const name of placeholdersIn(text)) {
      if (!(SCENE_PLACEHOLDERS as readonly string[]).includes(name)) {
        err(
          path,
          `unknown placeholder "{${name}}"; allowed: ${SCENE_PLACEHOLDERS.map((a) => `{${a}}`).join(' ')}`,
        );
      } else if (name === 'location' && !hasLocation) {
        err(path, '{location} needs the scene to have a location');
      } else if (name === 'power' && !known.hasPower) {
        err(path, '{power} needs the pack to define a powerResource');
      }
    }
  };

  if (!pack.scenes.some((s) => s.opening)) err('scenes', 'at least one scene needs opening: true');
  if (known.sceneIds.has(END_SCENE))
    err('scenes', `"${END_SCENE}" is reserved and cannot be a scene id`);

  pack.scenes.forEach((scene, i) => {
    const p = `scenes[${i}]`;
    const hasLocation = scene.location !== undefined;
    if (scene.location !== undefined && !known.locationIds.has(scene.location)) {
      err(`${p}.location`, `unknown location "${scene.location}"`);
    }
    if (scene.when) {
      if (!scene.opening) err(`${p}.when`, 'only opening scenes can have "when"');
      checkCondition(scene.when, `${p}.when`);
      for (const { key, path: sub } of walkCondition(scene.when)) {
        if (!['era', 'role', 'faction'].includes(key)) {
          err(`${p}.when${sub}`, 'opening conditions may only use era, role and faction');
        }
      }
    }
    scene.text.forEach((para, j) => {
      if (typeof para === 'string') checkText(para, `${p}.text[${j}]`, hasLocation);
      else {
        checkText(para.text, `${p}.text[${j}].text`, hasLocation);
        checkCondition(para.when, `${p}.text[${j}].when`);
      }
    });
    if (scene.choices.every((c) => c.when !== undefined)) {
      err(
        `${p}.choices`,
        'needs at least one choice without "when", so players can never get stuck',
      );
    }
    scene.choices.forEach((choice, j) => {
      const c = `${p}.choices[${j}]`;
      checkText(choice.text, `${c}.text`, hasLocation);
      if (choice.result) checkText(choice.result, `${c}.result`, hasLocation);
      if (choice.when) checkCondition(choice.when, `${c}.when`);
      if (choice.next !== END_SCENE && !known.sceneIds.has(choice.next)) {
        err(`${c}.next`, `unknown scene "${choice.next}" (use "${END_SCENE}" to finish)`);
      }
      choice.effects.forEach((fx, k) => {
        const id = fx.addItem ?? fx.removeItem;
        if (id !== undefined && !known.itemIds.has(id))
          err(`${c}.effects[${k}]`, `unknown item "${id}"`);
        if (fx.clearFlag !== undefined && !setFlags.has(fx.clearFlag)) {
          err(`${c}.effects[${k}]`, `flag "${fx.clearFlag}" is cleared but no choice ever sets it`);
        }
        if (fx.power !== undefined && !known.hasPower) {
          err(`${c}.effects[${k}]`, 'the pack has no powerResource');
        }
      });
    });
  });

  // Reachability from the opening scenes.
  const byId = new Map(pack.scenes.map((s) => [s.id, s]));
  const reached = new Set(pack.scenes.filter((s) => s.opening).map((s) => s.id));
  const queue = [...reached];
  while (queue.length > 0) {
    const scene = byId.get(queue.shift() as string);
    for (const choice of scene?.choices ?? []) {
      if (byId.has(choice.next) && !reached.has(choice.next)) {
        reached.add(choice.next);
        queue.push(choice.next);
      }
    }
  }
  pack.scenes.forEach((scene, i) => {
    if (!reached.has(scene.id))
      err(`scenes[${i}]`, `"${scene.id}" cannot be reached from any opening scene`);
  });
}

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
        const probe: Character = {
          name: '',
          era: era.id,
          faction: factionId,
          role: role.id,
          stats: { might: 0, agility: 0, wits: 0, presence: 0 },
          maxHealth: 1,
          health: 1,
          maxPower: 0,
          power: 0,
          currency: 0,
          inventory: {},
          abilities: [],
        };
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
