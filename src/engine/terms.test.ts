import { describe, expect, it } from 'vitest';
import { fixturePack } from './pack/__fixtures__/fixture';
import { formatCurrency, resolveTerms } from './terms';

describe('resolveTerms', () => {
  it('merges pack overrides over engine defaults', () => {
    const terms = resolveTerms(fixturePack());
    expect(terms.health).toBe('Vigour');
    expect(terms.abilities).toBe('Knacks');
    expect(terms.level).toBe('Level');
    expect(terms.stats.might.name).toBe('Brawn');
    expect(terms.stats.might.description).toMatch(/health/); // default description kept
    expect(terms.stats.wits.name).toBe('Wits');
    expect(terms.power?.points).toBe('spark points');
  });

  it('formats currency with singular and plural', () => {
    const terms = resolveTerms(fixturePack());
    expect(formatCurrency(terms, 1)).toBe('1 coin');
    expect(formatCurrency(terms, 7)).toBe('7 coins');
  });
});
