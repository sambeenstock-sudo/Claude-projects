/**
 * Validate every universe pack in /content (or only the ones named on the command line).
 *
 *   npm run validate:packs
 *   npm run validate:packs -- star-wars
 */
import { fileURLToPath } from 'node:url';
import { readAllPacks } from '../src/content/node/readPacks';
import { formatPackError, loadPack } from '../src/engine/pack/validate';

const contentDir = fileURLToPath(new URL('../content', import.meta.url));
const only = new Set(process.argv.slice(2));

const packs = readAllPacks(contentDir).filter(([name]) => only.size === 0 || only.has(name));
if (only.size > 0 && packs.length !== only.size) {
  const found = new Set(packs.map(([name]) => name));
  console.error(`Unknown pack(s): ${[...only].filter((n) => !found.has(n)).join(', ')}`);
  process.exit(1);
}

let failed = 0;
for (const [folder, files] of packs) {
  const result = loadPack(files, folder);
  if (result.ok) {
    const p = result.value;
    console.log(
      `✔ ${folder}  (${p.roles.length} roles, ${p.locations.length} locations, ` +
        `${p.enemies.length} enemies, ${p.items.length} items)`,
    );
  } else {
    failed++;
    console.log(`✘ ${folder}  — ${result.errors.length} error(s)`);
    for (const e of result.errors) console.log(`    ${formatPackError(e)}`);
  }
}

console.log(`\n${packs.length - failed}/${packs.length} packs valid.`);
process.exit(failed > 0 ? 1 : 0);
