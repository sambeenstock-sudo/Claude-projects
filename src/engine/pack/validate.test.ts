import { describe, expect, it } from 'vitest';
import { fixtureFiles, fixtureRaw as fixture } from './__fixtures__/fixture';
import { PACK_FILES } from './schema';
import {
  formatPackError,
  loadPack,
  validateManifest,
  validatePack,
  type PackError,
} from './validate';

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
    expect(result.value.factions[1]?.playable).toBe(false); // default applied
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
    raw.roles[1].statBonuses.wits = 5;
    expectError(raw, { file: 'roles.yaml', path: 'roles[1].statBonuses.wits' });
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
    raw.roles[0].factions = ['ghosts'];
    raw.roles[0].startingItems = ['sword', 'laser'];
    raw.roles[0].nameList = 'missing';
    raw.locations[1].encounters = [{ enemy: 'dragon', weight: 1 }];
    raw.locations[0].shop = ['unicorn'];
    raw.enemies[0].loot[0].item = 'gold-bar';
    raw.factions[1].eras = ['future'];
    expectError(raw, { path: 'roles[0].startingLocation', message: 'unknown location "nowhere"' });
    expectError(raw, { path: 'roles[0].factions[0]', message: 'unknown faction' });
    expectError(raw, { path: 'roles[0].startingItems[1]', message: 'unknown item "laser"' });
    expectError(raw, { path: 'roles[0].nameList', message: 'unknown name list' });
    expectError(raw, { path: 'locations[1].encounters[0].enemy', message: 'unknown enemy' });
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

describe('roles, factions and abilities', () => {
  it('requires role factions to be playable and abilities to exist', () => {
    const raw = fixture();
    raw.factions[0].playable = false;
    raw.roles[0].abilities = ['shove', 'teleport'];
    expectError(raw, { path: 'roles[0].factions[0]', message: 'not playable' });
    expectError(raw, { path: 'roles[0].abilities[1]', message: 'unknown ability "teleport"' });
  });

  it('enforces 2–3 abilities, no duplicates, and stat bonus limits', () => {
    const raw = fixture();
    raw.roles[0].abilities = ['shove'];
    raw.roles[1].statBonuses = { wits: 2, might: 2 };
    expectError(raw, { path: 'roles[0].abilities' });
    expectError(raw, { path: 'roles[1].statBonuses', message: 'at most +3' });

    const dup = fixture(); // shape is valid, so the semantic check runs
    dup.roles[1].abilities = ['focus', 'focus'];
    expectError(dup, { path: 'roles[1].abilities', message: 'same ability twice' });
  });

  it('rejects power abilities on roles without power, and free abilities without uses', () => {
    const raw = fixture();
    raw.roles[0].abilities = ['shove', 'spark-bolt'];
    delete raw.abilities[0].uses;
    expectError(raw, { path: 'roles[0].abilities[1]', message: 'does not use power' });
    expectError(raw, {
      file: 'abilities.yaml',
      path: 'abilities[0].uses',
      message: 'free abilities',
    });
  });

  it('rejects power costs in packs without a powerResource', () => {
    const raw = fixture();
    raw.powerResource = null;
    expectError(raw, { path: 'abilities[2].cost', message: 'powerResource' });
  });

  it('requires a role faction to exist in every era the role is playable', () => {
    const raw = fixture();
    raw.factions[0].eras = ['late'];
    expectError(raw, { path: 'roles[0].factions', message: 'era "early"' });
  });
});

describe('scenes', () => {
  it('checks references in conditions and effects', () => {
    const raw = fixture();
    raw.scenes[0].choices[0].when = { item: 'crown' };
    raw.scenes[0].choices[2].when = { any: [{ role: 'pirate' }, { faction: 'navy' }] };
    raw.scenes[1].choices[0].effects = [{ addItem: 'crown' }];
    raw.scenes[0].choices[3].next = 'nowhere';
    raw.scenes[0].location = 'atlantis';
    expectError(raw, {
      file: 'scenes.yaml',
      path: 'scenes[0].choices[0].when.item',
      message: 'unknown item',
    });
    expectError(raw, {
      path: 'scenes[0].choices[2].when.any[0].role',
      message: 'unknown role "pirate"',
    });
    expectError(raw, {
      path: 'scenes[0].choices[2].when.any[1].faction',
      message: 'unknown faction',
    });
    expectError(raw, { path: 'scenes[1].choices[0].effects[0]', message: 'unknown item "crown"' });
    expectError(raw, { path: 'scenes[0].choices[3].next', message: 'unknown scene "nowhere"' });
    expectError(raw, { path: 'scenes[0].location', message: 'unknown location' });
  });

  it('catches flags that are checked or cleared but never set', () => {
    const raw = fixture();
    raw.scenes[0].choices[0].effects = [{ currency: -5 }];
    expectError(raw, { path: 'scenes[1].text[1].when.flag', message: 'is checked but' });
    expectError(raw, { path: 'scenes[1].choices[3].effects[0]', message: 'cleared but' });
  });

  it('rejects conditions and effects with zero or several keys', () => {
    const raw = fixture();
    raw.scenes[0].choices[0].when = { item: 'sword', flag: 'x' };
    raw.scenes[0].choices[1].effects = [{}];
    raw.scenes[0].choices[2].when = { stat: { luck: 3 } };
    expectError(raw, { path: 'scenes[0].choices[0].when', message: 'exactly one of' });
    expectError(raw, { path: 'scenes[0].choices[1].effects[0]', message: 'exactly one of' });
    expectError(raw, { path: 'scenes[0].choices[2].when.stat' });
  });

  it('needs an unconditional choice in every scene', () => {
    const raw = fixture();
    raw.scenes[0].choices[2].when = { flag: 'paid-toll' };
    raw.scenes[0].choices[3].when = { flag: 'paid-toll' };
    expectError(raw, { path: 'scenes[0].choices', message: 'never get stuck' });
  });

  it('checks scene placeholders', () => {
    const raw = fixture();
    raw.scenes[1].text[0] = 'You see {location} and {enemy}.';
    expectError(raw, { path: 'scenes[1].text[0]', message: '{location} needs the scene' });
    expectError(raw, { path: 'scenes[1].text[0]', message: 'unknown placeholder "{enemy}"' });
  });

  it('finds unreachable scenes and missing openings', () => {
    const raw = fixture();
    raw.scenes.push({
      id: 'attic',
      title: 'Attic',
      text: ['Dusty.'],
      choices: [{ text: 'Down', next: 'end' }],
    });
    expectError(raw, { path: 'scenes[2]', message: 'cannot be reached' });

    const none = fixture();
    none.scenes[0].opening = false;
    expectError(none, { path: 'scenes', message: 'opening: true' });
  });

  it('restricts opening conditions and requires every character combination to have an opening', () => {
    const raw = fixture();
    raw.scenes[0].when = { role: 'soldier' };
    expectError(raw, {
      path: 'scenes',
      message: 'no opening scene for a mage in era "late" with no faction',
    });

    const bad = fixture();
    bad.scenes[0].when = { item: 'sword' };
    expectError(bad, { path: 'scenes[0].when.item', message: 'only use era, role and faction' });

    const nonOpening = fixture();
    nonOpening.scenes[1].when = { era: 'late' };
    expectError(nonOpening, { path: 'scenes[1].when', message: 'only opening scenes' });
  });
});

describe('checks, fights, encounters, loot and quests', () => {
  it('requires exactly one of next, check or fight on a choice', () => {
    const both = fixture();
    both.scenes[0].choices[3].check = {
      stat: 'wits',
      difficulty: 10,
      success: { next: 'end' },
      failure: { next: 'end' },
    };
    expectError(both, {
      path: 'scenes[0].choices[3]',
      message: 'exactly one of "next", "check" or "fight"',
    });
    const neither = fixture();
    delete neither.scenes[0].choices[3].next;
    expectError(neither, { path: 'scenes[0].choices[3]', message: 'exactly one of' });
  });

  it('checks fight and check outcomes', () => {
    const raw = fixture();
    raw.scenes[1].choices[4].fight.enemy = 'dragon';
    delete raw.scenes[1].choices[4].fight.flee;
    expectError(raw, {
      path: 'scenes[1].choices[4].fight.enemy',
      message: 'unknown enemy "dragon"',
    });
    expectError(raw, { path: 'scenes[1].choices[4].fight', message: '"flee"' });

    const badStat = fixture();
    badStat.scenes[0].choices[2].check.stat = 'luck';
    expectError(badStat, { path: 'scenes[0].choices[2].check.stat' });

    const badNext = fixture();
    badNext.scenes[0].choices[2].check.failure.next = 'nowhere';
    expectError(badNext, {
      path: 'scenes[0].choices[2].check.failure.next',
      message: 'unknown scene "nowhere"',
    });

    const noEscape = fixture();
    noEscape.scenes[1].choices[4].fight.canFlee = false;
    expectError(noEscape, { path: 'scenes[1].choices[4].fight.flee', message: 'canFlee is false' });
  });

  it('checks weighted encounter and loot tables', () => {
    const raw = fixture();
    raw.locations[1].encounters[0].weight = 0;
    raw.locations[0].loot = [
      { item: 'crown', weight: 1 },
      { currency: [9, 2], weight: 1 },
    ];
    expectError(raw, { path: 'locations[1].encounters[0].weight' });

    const refs = fixture();
    refs.locations[0].loot = [
      { item: 'crown', weight: 1 },
      { currency: [9, 2], weight: 1 },
    ];
    expectError(refs, { path: 'locations[0].loot[0].item', message: 'unknown item "crown"' });
    expectError(refs, { path: 'locations[0].loot[1].currency', message: 'minimum' });
  });

  it('checks quests.yaml references and coverage', () => {
    const raw = fixture();
    raw.quests.givers[0].location = 'moon';
    raw.quests.bosses.push('dragon');
    raw.quests.people.nameList = 'nobody';
    expectError(raw, {
      file: 'quests.yaml',
      path: 'quests.givers[0].location',
      message: 'unknown location',
    });
    expectError(raw, { path: 'quests.bosses[2]', message: 'unknown enemy "dragon"' });
    expectError(raw, { path: 'quests.people.nameList', message: 'unknown name list' });

    const lonely = fixture();
    lonely.quests.givers = [lonely.quests.givers[1]]; // the sage only exists in the late era
    lonely.quests.bosses = ['bandit']; // late era only too
    expectError(lonely, {
      path: 'quests.givers',
      message: 'no quest giver is available in era "early"',
    });
    expectError(lonely, { path: 'quests.bosses', message: 'no boss is available in era "early"' });
  });

  it('requires the new templates', () => {
    const raw = fixture();
    delete raw.templates['check.success'];
    delete raw.templates['quest.goal.rescue'];
    expectError(raw, { message: 'missing required template "check.success"' });
    expectError(raw, { message: 'missing required template "quest.goal.rescue"' });
  });

  it('accepts cooldowns on abilities, within limits', () => {
    const raw = fixture();
    raw.abilities[0].cooldown = 9;
    expectError(raw, { path: 'abilities[0].cooldown' });
  });
});

const CONTENT_KEYS = Object.entries(PACK_FILES)
  .filter(([file]) => file !== 'pack.yaml')
  .flatMap(([, keys]) => keys as readonly string[]);

describe('validateManifest', () => {
  it('accepts the fixture manifest alone', () => {
    const raw = fixture();
    const manifestOnly = Object.fromEntries(
      Object.entries(raw).filter(([k]) => !CONTENT_KEYS.includes(k)),
    );
    expect(validateManifest(manifestOnly).ok).toBe(true);
  });

  it('rejects duplicate era ids', () => {
    const raw = fixture();
    const manifest = { ...raw, eras: [raw.eras[0], raw.eras[0]] };
    for (const key of CONTENT_KEYS) {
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
