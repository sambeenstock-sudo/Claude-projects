import { describe, expect, it } from 'vitest';
import { fileURLToPath } from 'node:url';
import { formatPackError, loadPack } from '../engine/pack/validate';
import { readAllPacks } from './node/readPacks';

const contentDir = fileURLToPath(new URL('../../content', import.meta.url));
const packs = readAllPacks(contentDir);

describe('content packs', () => {
  it('has at least one pack', () => {
    expect(packs.length).toBeGreaterThan(0);
  });

  it.each(packs)('%s is valid', (folder, files) => {
    const result = loadPack(files, folder);
    expect(result.ok ? [] : result.errors.map(formatPackError)).toEqual([]);
  });
});
