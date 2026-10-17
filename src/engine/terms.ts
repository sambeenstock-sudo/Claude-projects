/**
 * Player-facing vocabulary for one universe: engine defaults overridden by the pack's `terms`.
 */
import { DEFAULT_TERMS, STATS, type Manifest, type PowerResource, type Stat } from './pack/schema';

export interface Terms {
  health: string;
  level: string;
  inventory: string;
  abilities: string;
  unarmed: string;
  currency: Manifest['currency'];
  power: PowerResource | null;
  stats: Record<Stat, { name: string; description: string }>;
}

export function resolveTerms(pack: Manifest): Terms {
  const t = pack.terms ?? {};
  const stats = {} as Terms['stats'];
  for (const stat of STATS) {
    const override = t.stats?.[stat];
    stats[stat] = {
      name: override?.name ?? DEFAULT_TERMS.stats[stat].name,
      description: override?.description ?? DEFAULT_TERMS.stats[stat].description,
    };
  }
  return {
    health: t.health ?? DEFAULT_TERMS.health,
    level: t.level ?? DEFAULT_TERMS.level,
    inventory: t.inventory ?? DEFAULT_TERMS.inventory,
    abilities: t.abilities ?? DEFAULT_TERMS.abilities,
    unarmed: t.unarmed ?? DEFAULT_TERMS.unarmed,
    currency: pack.currency,
    power: pack.powerResource,
    stats,
  };
}

/** "3 credits" / "1 credit". */
export function formatCurrency(terms: Terms, amount: number): string {
  return `${amount} ${amount === 1 ? terms.currency.name : terms.currency.plural}`;
}
