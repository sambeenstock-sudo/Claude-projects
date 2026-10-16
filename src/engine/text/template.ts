/**
 * Tiny template language for pack text.
 *
 *   "{player} strikes {enemy} for {damage} damage."
 *
 * Placeholders are `{name}` (letters, digits, underscore). Write `{{` or `}}` for a
 * literal brace. Rendering throws on a missing variable so bugs surface in tests
 * instead of as "{enemy}" in front of the player.
 */
import type { Rng } from '../rng';

const TOKEN = /\{\{|\}\}|\{([A-Za-z0-9_]*)\}/g;

export type TemplateVars = Record<string, string | number>;

/** Names of all placeholders used in a template, in order of first appearance. */
export function placeholdersIn(template: string): string[] {
  const seen = new Set<string>();
  for (const match of template.matchAll(TOKEN)) {
    if (match[1] !== undefined) seen.add(match[1]);
  }
  return [...seen];
}

/** Structural problems with a template string (empty or stray braces). */
export function templateSyntaxErrors(template: string): string[] {
  const errors: string[] = [];
  for (const match of template.matchAll(TOKEN)) {
    if (match[1] === '') errors.push('empty placeholder "{}"');
  }
  const stripped = template.replace(TOKEN, '');
  if (/[{}]/.test(stripped)) {
    errors.push('unbalanced brace; use "{{" or "}}" for a literal brace');
  }
  return errors;
}

export function renderTemplate(template: string, vars: TemplateVars): string {
  return template.replace(TOKEN, (token, name: string | undefined) => {
    if (token === '{{') return '{';
    if (token === '}}') return '}';
    const value = name === undefined ? undefined : vars[name];
    if (value === undefined) throw new Error(`Template variable "${name}" was not provided`);
    return String(value);
  });
}

/** Pick one variant with the RNG and render it. */
export function renderVariant(variants: readonly string[], vars: TemplateVars, rng: Rng): string {
  return renderTemplate(rng.pick(variants), vars);
}
