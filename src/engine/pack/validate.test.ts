import { describe, expect, it } from 'vitest';
import { readdirSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { assemblePack } from './assemble';
import {
  formatPackError,
  loadPack,
  validateManifest,
  validatePack,
  type PackError,
} from './validate';

const fixtureDir = fileURLToPath(new URL('./__fixtures__/valid-pack', import.meta.url));
const fixtureFiles = Object.fromEntries(
  readdirSync(fixtureDir).map((name) => [name, readFileSync(`${fixtureDir}/${name}`, 'utf8')]),
);

/** A fresh, mutable copy of the valid fixture's assembled object. */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
function fixture(): any {
  return structuredClone(assemblePack(fixtureFiles).raw);
}

function errorsFor(raw: unknown): PackError[] {
  const result = validatePack(raw);
  return result.ok ? [] : result.errors;
}

function expectError(
  raw: unknown,
  match: Omit<Partial<PackError>, 'message'> & { message?: string | RegExp },
) {
  const errors = errorsFor(raw);
  const { message, ...rest } = match;
  const found = errors.some(
    (e) =>
      Object.entries(rest).every(([k, v]) => e[k as keyof PackError] === v) &&
      (message === undefined ||
        (typeof message === 'string' ? e.message.includes(message) : message.test(e.message))),
  );
  expect(
    found,
    `expected an error matching ${JSON.stringify(match)}, got:\n${errors.map(formatPackError).join('\n')}`,
  ).toBe(true);
}

describe('loadPack', () => {
  it('accepts the valid fixture', () => {
    const result = loadPack(fixtureFiles, 'fixture-realm');
    if (!result.ok) throw new Error(result.errors.map(formatPackError).join('\n'));
    expect(result.value.roles).toHaveLength(2);
    expect(result.value.locations[0]?.encounters).toEqual([]); // defaults applied
  });

  it('requires the id to match the folder name', () => {
    const result = loadPack(fixtureFiles, 'other-folder');
    expect(result.ok).toBe(false);
  });

  it('reports missing files', () => {
    const rest = { ...fixtureFiles };
    delete rest['items.yaml'];
    const result = loadPack(rest);
    expect(result.ok).toBe(false);
    if (!result.ok)
      expect(result.errors[0]).toMatchObject({ file: 'items.yaml', message: 'file is missing' });
  });

  it('reports YAML syntax errors with the file name', () => {
    const result = loadPack({ ...fixtureFiles, 'roles.yaml': 'roles: [unclosed' });
    expect(result.ok).toBe(false);
    if (!result.ok) expect(result.errors[0]?.file).toBe('roles.yaml');
  });

  it('rejects keys in the wrong file and unexpected files', () => {
    const result = loadPack({ ...fixtureFiles, 'roles.yaml': 'items: []', 'extra.yaml': 'a: 1' });
    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.errors.map((e) => e.file)).toEqual(
        expect.arrayContaining(['roles.yaml', 'extra.yaml']),
      );
    }
  });
});

describe('shape errors', () => {
  it('maps zod issues to the owning file and a readable path', () => {
    const raw = fixture();
    raw.roles[1].stats.wits = 99;
    expectError(raw, { file: 'roles.yaml', path: 'roles[1].stats.wits' });
  });

  it('rejects unknown fields (typo protection)', () => {
    const raw = fixture();
    raw.items[0].attak = 3;
    expectError(raw, { file: 'items.yaml', path: 'items[0]' });
  });

  it('rejects unknown genres and bad ids', () => {
    const raw = fixture();
    raw.genres = ['space-western'];
    raw.locations[0].id = 'Town Square';
    expectError(raw, { file: 'pack.yaml', path: 'genres[0]' });
    expectError(raw, { file: 'locations.yaml', path: 'locations[0].id', message: 'kebab-case' });
  });
});

describe('semantic errors', () => {
  it('detects duplicate ids', () => {
    const raw = fixture();
    raw.items[1].id = 'sword';
    expectError(raw, { path: 'items[1].id', message: 'duplicate id "sword"' });
  });

  it('detects broken references', () => {
    const raw = fixture();
    raw.roles[0].startingLocation = 'nowhere';
    raw.roles[0].faction = 'ghosts';
    raw.roles[0].startingItems = ['sword', 'laser'];
    raw.roles[0].nameList = 'missing';
    raw.locations[1].encounters = ['dragon'];
    raw.locations[0].shop = ['unicorn'];
    raw.enemies[0].loot[0].item = 'gold-bar';
    raw.factions[1].eras = ['future'];
    expectError(raw, { path: 'roles[0].startingLocation', message: 'unknown location "nowhere"' });
    expectError(raw, { path: 'roles[0].faction', message: 'unknown faction' });
    expectError(raw, { path: 'roles[0].startingItems[1]', message: 'unknown item "laser"' });
    expectError(raw, { path: 'roles[0].nameList', message: 'unknown name list' });
    expectError(raw, { path: 'locations[1].encounters[0]', message: 'unknown enemy' });
    expectError(raw, { path: 'locations[0].shop[0]', message: 'unknown item' });
    expectError(raw, { path: 'enemies[0].loot[0].item', message: 'unknown item' });
    expectError(raw, {
      file: 'factions.yaml',
      path: 'factions[1].eras[0]',
      message: 'unknown era',
    });
  });

  it('detects unreachable locations', () => {
    const raw = fixture();
    raw.locations.push({ id: 'island', name: 'Island', description: 'Cut off.', danger: 1 });
    expectError(raw, { path: 'locations[3]', message: 'cannot be reached' });
  });

  it('treats connections as two-way', () => {
    // "tower" lists no connections itself but is linked from "road".
    expect(errorsFor(fixture())).toEqual([]);
  });

  it('detects a starting location that does not exist in the role eras', () => {
    const raw = fixture();
    raw.roles[0].startingLocation = 'tower'; // soldier: all eras; tower: late only
    expectError(raw, { path: 'roles[0].startingLocation', message: 'era "early"' });
  });

  it('checks power consistency', () => {
    const raw = fixture();
    raw.roles[1].power = undefined;
    raw.roles[0].power = 5;
    expectError(raw, { path: 'roles[1].power', message: 'required when usesPower' });
    expectError(raw, { path: 'roles[0].power', message: 'only allowed' });

    const noPower = fixture();
    noPower.powerResource = null;
    expectError(noPower, { path: 'roles[1].usesPower', message: 'no powerResource' });
    expectError(noPower, { path: 'templates["power.use"]', message: 'only allowed' });
  });

  it('checks item mechanics', () => {
    const raw = fixture();
    delete raw.items[0].attack;
    raw.items[1].attack = 2;
    delete raw.items[2].effect;
    delete raw.items[3].effect.turns;
    expectError(raw, { path: 'items[0].attack', message: 'weapons need' });
    expectError(raw, { path: 'items[1].attack', message: 'only weapons' });
    expectError(raw, { path: 'items[2].effect', message: 'consumables need' });
    expectError(raw, { path: 'items[3].effect', message: 'buff effects need' });
  });

  it('checks enemy currency ranges', () => {
    const raw = fixture();
    raw.enemies[1].currency = [9, 2];
    expectError(raw, { path: 'enemies[1].currency', message: 'minimum' });
  });

  it('requires engine template keys', () => {
    const raw = fixture();
    delete raw.templates['combat.victory'];
    delete raw.templates['shop.greeting']; // required because "town" has a shop
    expectError(raw, {
      file: 'templates.yaml',
      message: 'missing required template "combat.victory"',
    });
    expectError(raw, { message: 'missing required template "shop.greeting"' });
  });

  it('rejects unknown template keys, unknown placeholders and bad syntax', () => {
    const raw = fixture();
    raw.templates['combat.taunt'] = ['Hah!'];
    raw.templates['combat.victory'] = ['{player} beats {foe}.', '{player wins'];
    expectError(raw, { path: 'templates["combat.taunt"]', message: 'unknown template key' });
    expectError(raw, {
      path: 'templates["combat.victory"][0]',
      message: 'unknown placeholder "{foe}"',
    });
    expectError(raw, { path: 'templates["combat.victory"][1]', message: 'unbalanced brace' });
  });
});

describe('validateManifest', () => {
  it('accepts the fixture manifest alone', () => {
    const raw = fixture();
    const manifestOnly = Object.fromEntries(
      Object.entries(raw).filter(
        ([k]) =>
          !['factions', 'roles', 'locations', 'enemies', 'items', 'names', 'templates'].includes(k),
      ),
    );
    expect(validateManifest(manifestOnly).ok).toBe(true);
  });

  it('rejects duplicate era ids', () => {
    const raw = fixture();
    const manifest = { ...raw, eras: [raw.eras[0], raw.eras[0]] };
    for (const key of [
      'factions',
      'roles',
      'locations',
      'enemies',
      'items',
      'names',
      'templates',
    ]) {
      delete manifest[key];
    }
    const result = validateManifest(manifest);
    expect(result.ok).toBe(false);
    if (!result.ok) expect(result.errors[0]?.message).toContain('duplicate id "early"');
  });

  it('rejects content keys in a bare manifest', () => {
    expect(validateManifest(fixture()).ok).toBe(false);
  });
});
