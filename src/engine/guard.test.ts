/**
 * Guard for the core rule: the engine never contains universe-specific code.
 * Fails if any pack id or pack name from /content appears in src/engine.
 */
import { describe, expect, it } from 'vitest';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parse } from 'yaml';

const engineDir = fileURLToPath(new URL('.', import.meta.url));
const contentDir = fileURLToPath(new URL('../../content', import.meta.url));

function walk(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const full = join(dir, name);
    if (statSync(full).isDirectory()) return walk(full);
    return /\.(ts|tsx)$/.test(name) && full !== fileURLToPath(import.meta.url) ? [full] : [];
  });
}

function universeTerms(): string[] {
  const terms = new Set<string>();
  for (const folder of readdirSync(contentDir)) {
    const manifestPath = join(contentDir, folder, 'pack.yaml');
    terms.add(folder);
    try {
      const manifest = parse(readFileSync(manifestPath, 'utf8')) as { id?: string; name?: string };
      if (manifest.id) terms.add(manifest.id);
      if (manifest.name) terms.add(manifest.name);
    } catch {
      // Malformed packs are reported by the pack tests; nothing to guard here.
    }
  }
  return [...terms].filter((t) => t.length >= 4);
}

describe('engine/content separation', () => {
  it('src/engine mentions no universe by id or name', () => {
    const terms = universeTerms();
    const offenders: string[] = [];
    for (const file of walk(engineDir)) {
      const text = readFileSync(file, 'utf8').toLowerCase();
      for (const term of terms) {
        if (text.includes(term.toLowerCase())) offenders.push(`${file}: "${term}"`);
      }
    }
    expect(offenders).toEqual([]);
  });
});
