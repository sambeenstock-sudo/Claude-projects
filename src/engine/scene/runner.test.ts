import { describe, expect, it } from 'vitest';
import {
  choiceViews,
  choose,
  combatAction,
  combatOptions,
  openingScenesFor,
  renderScene,
  startGame,
} from './runner';
import { mage, makeCharacter, makeState, pack } from './testHelpers';

const gate = pack.scenes[0]!;

describe('startGame', () => {
  it('opens on a matching opening scene with rendered text', () => {
    const state = startGame(pack, makeCharacter(), 42);
    expect(state.sceneId).toBe('gate');
    expect(state.status).toBe('playing');
    expect(state.log).toHaveLength(1);
    expect(state.log[0]?.paragraphs[0]).toBe(
      'Alda the Soldier stands at the gate of Town in the Early Age.',
    );
  });

  it('is deterministic for a seed', () => {
    expect(startGame(pack, makeCharacter(), 7)).toEqual(startGame(pack, makeCharacter(), 7));
  });

  it('only uses openings whose "when" matches', () => {
    const restricted = {
      ...pack,
      scenes: pack.scenes.map((s) => (s.id === 'gate' ? { ...s, when: { role: 'mage' } } : s)),
    };
    expect(openingScenesFor(restricted, makeCharacter())).toEqual([]);
    expect(() => startGame(restricted, makeCharacter(), 1)).toThrow(/No opening/);
    expect(openingScenesFor(restricted, mage()).map((s) => s.id)).toEqual(['gate']);
  });
});

describe('scene text', () => {
  it('varies by role and faction', () => {
    expect(renderScene(pack, makeState(), gate)).toEqual([
      'Alda the Soldier stands at the gate of Town in the Early Age.',
      'A fellow guard nods to you.',
    ]);
    const m = mage();
    expect(renderScene(pack, makeState(m), gate)).toEqual([
      'Alda the Mage stands at the gate of Town in the Late Age.',
      'The guards eye your robes warily.',
    ]);
  });
});

describe('choiceViews', () => {
  it('shows available and locked choices, hiding those marked hideWhenLocked', () => {
    const views = choiceViews(pack, makeState(mage())); // mage: 5 coins, no sword
    expect(views.map((v) => [v.index, v.available, v.reasons])).toEqual([
      [0, true, []],
      [2, true, []], // a skill check: always available, may fail
      [3, true, []],
    ]);
    const poor = makeState({ ...mage(), currency: 0 });
    expect(choiceViews(pack, poor)[0]).toMatchObject({
      available: false,
      reasons: ['Requires 5 coins'],
    });
  });

  it('renders placeholders in choice text', () => {
    const state = { ...makeState(mage()), sceneId: 'square' };
    expect(choiceViews(pack, state).find((v) => v.index === 2)?.text).toBe('Channel the Spark');
  });
});

describe('choose', () => {
  it('applies effects, records the choice and result, and moves on', () => {
    const start = startGame(pack, makeCharacter(), 1);
    const next = choose(pack, start, 0); // pay the toll
    expect(next.character.currency).toBe(5);
    expect(next.flags).toEqual(['paid-toll']);
    expect(next.sceneId).toBe('square');
    expect(next.log[0]).toMatchObject({
      choice: 'Pay the toll',
      lines: [{ kind: 'note', text: 'Alda pays in coins.' }],
    });
    expect(next.log[1]?.paragraphs).toEqual([
      'The square is busy.',
      'Your receipt flutters in your pocket.',
    ]);
  });

  it('refuses locked choices', () => {
    const state = startGame(pack, mage(), 1);
    expect(() => choose(pack, state, 1)).toThrow(/locked/);
  });

  it('ends the adventure on next: end', () => {
    const done = choose(pack, startGame(pack, makeCharacter(), 1), 3);
    expect(done.status).toBe('ended');
    expect(choiceViews(pack, done)).toEqual([]);
    expect(() => choose(pack, done, 0)).toThrow(/over/);
  });

  it('defeats the character at 0 health', () => {
    const inSquare = choose(pack, startGame(pack, makeCharacter(), 1), 0);
    const lost = choose(pack, inSquare, 5); // throw yourself off the tower: -999 health
    expect(lost.character.health).toBe(0);
    expect(lost.status).toBe('defeated');
  });

  it('supports loops, items and power spending', () => {
    let state = choose(pack, startGame(pack, mage(), 1), 0); // pay toll, 0 coins left
    state = choose(pack, state, 2); // channel: -4 power
    expect(state.character.power).toBe(state.character.maxPower - 4);
    expect(state.sceneId).toBe('square');
    const tonic = choiceViews(pack, state).find((v) => v.index === 0);
    expect(tonic).toMatchObject({ available: false, reasons: ['Requires 3 coins'] });
  });

  it('never mutates the previous state', () => {
    const start = startGame(pack, makeCharacter(), 1);
    const copy = structuredClone(start);
    choose(pack, start, 0);
    expect(start).toEqual(copy);
  });
});

describe('skill checks', () => {
  it('rolls d20 + modifier, logs the numbers, and follows success or failure', () => {
    const seen = new Set<boolean>();
    for (let seed = 1; seed <= 40; seed++) {
      const start = startGame(pack, makeCharacter(), seed); // agility 3 + 1 bonus = 4 → +1
      const after = choose(pack, start, 2); // climb the wall: agility DC 12
      const line = after.log[0]?.lines.find((l) => l.kind === 'check');
      if (line?.kind !== 'check') throw new Error('no check line');
      expect(line.stat).toBe('agility');
      expect(line.modifier).toBe(1);
      expect(line.total).toBe(line.roll + 1);
      expect(line.difficulty).toBe(12);
      expect(line.text).toBe(
        `Alda rolls ${line.roll}+1 = ${line.total} against 12 with Agility: ${line.success ? 'success' : 'failure'}.`,
      );
      expect(after.sceneId).toBe('square');
      expect(after.character.health).toBe(
        line.success ? start.character.health : start.character.health - 2,
      );
      seen.add(line.success);
    }
    expect(seen).toEqual(new Set([true, false]));
  });

  it('shows the odds on the choice', () => {
    const view = choiceViews(pack, startGame(pack, makeCharacter(), 1)).find((v) => v.index === 2);
    expect(view?.check).toEqual({
      stat: 'agility',
      statName: 'Agility',
      difficulty: 12,
      chance: 0.5,
    });
  });
});

describe('fights', () => {
  const inSquare = () => choose(pack, startGame(pack, makeCharacter(), 3), 0);

  it('starts a fight, offers combat actions, and blocks scene choices meanwhile', () => {
    const fighting = choose(pack, inSquare(), 4); // pick a fight with a wolf
    expect(fighting.combat?.enemy.name).toBe('Wolf');
    expect(choiceViews(pack, fighting)).toEqual([]);
    expect(() => choose(pack, fighting, 0)).toThrow(/fight/);
    const options = combatOptions(pack, fighting);
    expect(options.map((o) => o.label)).toEqual([
      'Attack',
      'Shove',
      'Second Wind',
      'Potion',
      'Flee',
    ]);
    expect(options.find((o) => o.label === 'Shove')?.detail).toBe('2/2 left');
  });

  it('plays out to a win: loot is collected and the story moves on', () => {
    let state = choose(pack, inSquare(), 4);
    while (state.combat) state = combatAction(pack, state, { type: 'attack' });
    expect(state.status).toBe('playing');
    expect(state.sceneId).toBe('square');
    const lines = state.log.at(-2)?.lines ?? [];
    expect(lines.some((l) => l.kind === 'combat' && /defeats Wolf/.test(l.text))).toBe(true);
    expect(lines.filter((l) => l.kind === 'combat').length).toBeGreaterThan(2);
  });

  it('refuses combat actions outside a fight', () => {
    expect(() => combatAction(pack, inSquare(), { type: 'attack' })).toThrow();
  });

  it('ends the adventure when the character falls', () => {
    let state = choose(pack, inSquare(), 4);
    state = {
      ...state,
      character: { ...state.character, health: 1 },
      combat: state.combat && {
        ...state.combat,
        enemy: { ...state.combat.enemy, hitBonus: 30, health: 999 },
      },
    };
    while (state.status === 'playing') state = combatAction(pack, state, { type: 'attack' });
    expect(state.status).toBe('defeated');
    expect(state.combat).toBeNull();
  });
});
