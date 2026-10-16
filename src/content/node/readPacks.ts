/**
 * Node-only helpers for reading pack folders from disk (CLI + tests).
 * The browser build uses src/content/loadPacks.ts instead.
 */
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import type { PackFiles } from '../../engine/pack/validate';

export function readPackDir(dir: string): PackFiles {
  const files: PackFiles = {};
  for (const name of readdirSync(dir)) {
    const full = join(dir, name);
    if (statSync(full).isFile() && /\.ya?ml$/.test(name)) files[name] = readFileSync(full, 'utf8');
  }
  return files;
}

/** All pack folders under `contentDir`, as [folderName, files] pairs, sorted by name. */
export function readAllPacks(contentDir: string): [string, PackFiles][] {
  return readdirSync(contentDir)
    .filter((name) => statSync(join(contentDir, name)).isDirectory())
    .sort()
    .map((name) => [name, readPackDir(join(contentDir, name))]);
}
