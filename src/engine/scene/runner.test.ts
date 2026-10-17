import { describe, expect, it } from 'vitest';
import { choiceViews, choose, openingScenesFor, renderScene, startGame } from './runner';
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
    const views = choiceViews(pack, makeState(mage())); // mage: 5 coins, no sword, agility 3
    expect(views.map((v) => [v.index, v.available, v.reasons])).toEqual([
      [0, true, []],
      [2, false, ['Requires Agility 5']],
      [3, true, []],
    ]);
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
    expect(next.log[0]).toMatchObject({ choice: 'Pay the toll', result: 'Alda pays in coins.' });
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
    const lost = choose(pack, inSquare, 4); // pick a fight: -999 health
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
