import { describe, expect, it } from 'vitest';
import { createCharacter } from '../../engine/character/character';
import { baseAllocation } from '../../engine/character/pointBuy';
import { fixturePack } from '../../engine/pack/__fixtures__/fixture';
import { sheetModel } from './sheetModel';

const pack = fixturePack();

function character(role: 'soldier' | 'mage') {
  const r = createCharacter(pack, {
    name: 'Bren',
    era: 'late',
    faction: role === 'soldier' ? 'guard' : null,
    role,
    allocation: baseAllocation(),
  });
  if (!r.ok) throw new Error(r.errors.join(', '));
  return r.character;
}

describe('sheetModel', () => {
  it("uses the universe's terms for every label", () => {
    const m = sheetModel(pack, character('soldier'));
    expect(m.health.label).toBe('Vigour');
    expect(m.terms.abilities).toBe('Knacks');
    expect(m.stats.map((s) => s.name)).toEqual(['Brawn', 'Agility', 'Wits', 'Presence']);
    expect(m.money).toBe('10 coins');
    expect(m.faction).toBe('The Guard');
    expect(m.era).toBe('Late Age');
    expect(m.level).toBe('Level 1');
  });

  it('shows a power pool only for power users, named in the pack terms', () => {
    expect(sheetModel(pack, character('soldier')).power).toBeNull();
    const mage = sheetModel(pack, character('mage'));
    expect(mage.power).toMatchObject({ label: 'spark points', short: 'SP' });
    expect(mage.faction).toBe('No faction');
  });

  it('labels ability costs in power points or uses per rest', () => {
    expect(sheetModel(pack, character('mage')).abilities.map((a) => a.cost)).toEqual([
      '4 spark points',
      '1 use per rest',
      '2 spark points',
    ]);
    expect(sheetModel(pack, character('soldier')).abilities[0]?.cost).toBe('2 uses per rest');
  });

  it('lists inventory with names and counts', () => {
    expect(sheetModel(pack, character('soldier')).inventory.map((i) => [i.name, i.count])).toEqual([
      ['Sword', 1],
      ['Potion', 2],
    ]);
  });
});
