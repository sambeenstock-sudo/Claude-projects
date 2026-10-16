/**
 * Turns the raw YAML files of one pack folder into a single plain object.
 * Pure: callers (Vite loader, CLI, tests) are responsible for reading the files.
 */
import { parse, YAMLParseError } from 'yaml';
import { PACK_FILES, type PackFileName } from './schema';

export interface PackError {
  /** File within the pack folder, e.g. "roles.yaml". */
  file: string;
  /** Dotted path inside the assembled pack, e.g. "roles[2].startingLocation". Empty for file-level errors. */
  path: string;
  message: string;
}

export type PackFiles = Record<string, string>;

export interface AssembleResult {
  raw: Record<string, unknown>;
  errors: PackError[];
}

export function isPackFileName(name: string): name is PackFileName {
  return Object.hasOwn(PACK_FILES, name);
}

export function assemblePack(files: PackFiles): AssembleResult {
  const raw: Record<string, unknown> = {};
  const errors: PackError[] = [];

  for (const required of Object.keys(PACK_FILES)) {
    if (!(required in files)) {
      errors.push({ file: required, path: '', message: 'file is missing' });
    }
  }

  for (const [file, text] of Object.entries(files)) {
    if (!isPackFileName(file)) {
      errors.push({
        file,
        path: '',
        message: `unexpected file; allowed files are ${Object.keys(PACK_FILES).join(', ')}`,
      });
      continue;
    }

    let doc: unknown;
    try {
      doc = parse(text);
    } catch (e) {
      const where = e instanceof YAMLParseError && e.linePos ? ` (line ${e.linePos[0].line})` : '';
      errors.push({ file, path: '', message: `YAML syntax error${where}: ${firstLine(e)}` });
      continue;
    }

    if (doc === null || typeof doc !== 'object' || Array.isArray(doc)) {
      errors.push({ file, path: '', message: 'file must contain a YAML mapping at the top level' });
      continue;
    }

    const allowed: readonly string[] = PACK_FILES[file];
    for (const [key, value] of Object.entries(doc)) {
      if (!allowed.includes(key)) {
        const hint = file === 'pack.yaml' ? '' : ` (this file may only contain "${allowed[0]}")`;
        errors.push({ file, path: key, message: `unexpected key "${key}"${hint}` });
        continue;
      }
      raw[key] = value;
    }
  }

  return { raw, errors };
}

function firstLine(e: unknown): string {
  const message = e instanceof Error ? e.message : String(e);
  return message.split('\n')[0] ?? message;
}
