import { describe, expect, it } from 'vitest';
import { findById } from '../pack/query';
import type { Location } from '../pack/schema';
import { createRng } from '../rng';
import { pack } from '../scene/testHelpers';
import { encounterChance, encounterTable, pickEncounter, rollLocationLoot, route } from './tables';

const road = findById(pack.locations, 'road') as Location;
const town = findById(pack.locations, 'town') as Location;

describe('encounters', () => {
  it('filters by era and keeps weights', () => {
    expect(encounterTable(pack, road, 'early').map((e) => [e.enemy.id, e.weight])).toEqual([
      ['wolf', 3],
    ]);
    expect(encounterTable(pack, road, 'late').map((e) => [e.enemy.id, e.weight])).toEqual([
      ['wolf', 3],
      ['bandit', 1],
    ]);
  });

  it('picks by weight', () => {
    const rng = createRng(4);
    const counts = { wolf: 0, bandit: 0 } as Record<string, number>;
    for (let i = 0; i < 4000; i++)
      counts[(pickEncounter(pack, road, 'late', rng) as { id: string }).id]!++;
    expect(counts.wolf! / 4000).toBeCloseTo(0.75, 1);
  });

  it('returns nothing for empty tables and scales the chance with danger', () => {
    expect(pickEncounter(pack, town, 'early', createRng(1))).toBeUndefined();
    expect(encounterChance(town)).toBe(0);
    expect(encounterChance(road)).toBeCloseTo(0.24);
  });
});

describe('location loot', () => {
  it('rolls items and money by weight', () => {
    const rng = createRng(2);
    const drops = Array.from({ length: 3000 }, () => rollLocationLoot(pack, town, 'early', rng));
    const potions = drops.filter((d) => d && 'item' in d && d.item === 'potion').length;
    expect(potions / drops.length).toBeCloseTo(2 / 3, 1);
    for (const d of drops) if (d && 'currency' in d) expect(d.currency).toBeGreaterThanOrEqual(2);
  });

  it('is empty when nothing is listed', () => {
    expect(rollLocationLoot(pack, { ...town, loot: [] }, 'early', createRng(1))).toBeUndefined();
  });
});

describe('route', () => {
  it('follows two-way connections through places that exist in the era', () => {
    expect(route(pack, 'town', 'tower', 'late')).toEqual(['town', 'road', 'tower']);
    expect(route(pack, 'tower', 'town', 'late')).toEqual(['tower', 'road', 'town']);
    expect(route(pack, 'town', 'town', 'late')).toEqual(['town']);
  });
});
