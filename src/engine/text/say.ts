import type { Pack, TemplateKey } from '../pack/schema';
import type { Rng } from '../rng';
import { renderTemplate, type TemplateVars } from './template';

/** Render one variant of a pack template, picked with the RNG. */
export function say(pack: Pack, key: TemplateKey, vars: TemplateVars, rng: Rng): string {
  const variants = pack.templates[key];
  if (!variants || variants.length === 0)
    throw new Error(`Pack "${pack.id}" has no "${key}" template`);
  return renderTemplate(rng.pick(variants), vars);
}

/** Escape braces so already-rendered text survives being rendered again as a template. */
export function escapeBraces(text: string): string {
  return text.replace(/[{}]/g, (b) => b + b);
}
