import { describe, expect, it } from 'vitest';
import { createRng } from '../rng';
import { placeholdersIn, renderTemplate, renderVariant, templateSyntaxErrors } from './template';

describe('renderTemplate', () => {
  it('substitutes placeholders', () => {
    expect(
      renderTemplate('{player} hits {enemy} for {damage}.', {
        player: 'Ana',
        enemy: 'a raider',
        damage: 7,
      }),
    ).toBe('Ana hits a raider for 7.');
  });

  it('supports literal braces', () => {
    expect(renderTemplate('{{not a var}} {x}', { x: 1 })).toBe('{not a var} 1');
  });

  it('throws when a variable is missing', () => {
    expect(() => renderTemplate('{player} waits', {})).toThrow(/player/);
  });

  it('renderVariant is deterministic for a seed', () => {
    const variants = ['a {x}', 'b {x}', 'c {x}', 'd {x}'];
    const run = () => renderVariant(variants, { x: 1 }, createRng(11));
    expect(run()).toBe(run());
  });
});

describe('placeholdersIn', () => {
  it('lists unique placeholders, ignoring escaped braces', () => {
    expect(placeholdersIn('{a} {b} {a} {{c}}')).toEqual(['a', 'b']);
  });
});

describe('templateSyntaxErrors', () => {
  it('accepts well-formed templates', () => {
    expect(templateSyntaxErrors('{a} and {{literal}}')).toEqual([]);
  });

  it('flags stray braces and empty placeholders', () => {
    expect(templateSyntaxErrors('{player hits')).toHaveLength(1);
    expect(templateSyntaxErrors('oops {}')).toContain('empty placeholder "{}"');
  });
});
