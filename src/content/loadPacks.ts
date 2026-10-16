/**
 * Browser-side pack loading via Vite globs (app layer — not part of the engine).
 * Manifests are bundled eagerly so the library can list every pack; the rest of a
 * pack's files are fetched only when it is opened.
 */
import { parse } from 'yaml';
import {
  formatPackError,
  loadPack,
  validateManifest,
  type ValidationResult,
} from '../engine/pack/validate';
import type { Manifest, Pack } from '../engine/pack/schema';

const manifestTexts = import.meta.glob<string>('/content/*/pack.yaml', {
  query: '?raw',
  import: 'default',
  eager: true,
});

const contentLoaders = import.meta.glob<string>(['/content/*/*.yaml', '!/content/*/pack.yaml'], {
  query: '?raw',
  import: 'default',
});

export interface PackProblem {
  folder: string;
  messages: string[];
}

export interface Library {
  manifests: Manifest[];
  problems: PackProblem[];
}

const folderOf = (path: string) => path.split('/')[2] ?? '';
const fileOf = (path: string) => path.split('/')[3] ?? '';

export function loadLibrary(): Library {
  const manifests: Manifest[] = [];
  const problems: PackProblem[] = [];

  for (const [path, text] of Object.entries(manifestTexts)) {
    const folder = folderOf(path);
    let raw: unknown;
    try {
      raw = parse(text);
    } catch (e) {
      problems.push({ folder, messages: [`pack.yaml: ${(e as Error).message.split('\n')[0]}`] });
      continue;
    }
    const result = validateManifest(raw);
    if (!result.ok) {
      problems.push({ folder, messages: result.errors.map(formatPackError) });
    } else if (result.value.id !== folder) {
      problems.push({
        folder,
        messages: [`pack.yaml › id: must match the folder name "${folder}"`],
      });
    } else {
      manifests.push(result.value);
    }
  }

  manifests.sort((a, b) => a.name.localeCompare(b.name));
  return { manifests, problems };
}

/** Fetch and fully validate one pack. */
export async function loadFullPack(id: string): Promise<ValidationResult<Pack>> {
  const files: Record<string, string> = {};
  const manifest = manifestTexts[`/content/${id}/pack.yaml`];
  if (manifest !== undefined) files['pack.yaml'] = manifest;

  const entries = Object.entries(contentLoaders).filter(([path]) => folderOf(path) === id);
  await Promise.all(
    entries.map(async ([path, load]) => {
      files[fileOf(path)] = await load();
    }),
  );
  return loadPack(files, id);
}
