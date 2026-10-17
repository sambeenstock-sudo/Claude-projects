/** Test helpers for the neutral fixture pack. Node-only; never imported by app code. */
import { readdirSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { assemblePack } from '../assemble';
import type { Pack } from '../schema';
import { loadPack } from '../validate';

const dir = fileURLToPath(new URL('./valid-pack', import.meta.url));

export const fixtureFiles: Record<string, string> = Object.fromEntries(
  readdirSync(dir).map((name) => [name, readFileSync(`${dir}/${name}`, 'utf8')]),
);

/** A fresh, mutable copy of the fixture's assembled (unvalidated) object. */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export function fixtureRaw(): any {
  return structuredClone(assemblePack(fixtureFiles).raw);
}

/** The validated fixture pack. */
export function fixturePack(): Pack {
  const result = loadPack(fixtureFiles, 'fixture-realm');
  if (!result.ok) throw new Error(JSON.stringify(result.errors, null, 2));
  return result.value;
}
