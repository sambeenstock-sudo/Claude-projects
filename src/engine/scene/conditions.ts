/**
 * Evaluating choice/paragraph conditions, and explaining unmet ones to the player.
 */
import type { Character } from '../character/character';
import { findById } from '../pack/query';
import { STATS, type Condition, type Pack } from '../pack/schema';
import { formatCurrency, resolveTerms } from '../terms';

export interface ConditionContext {
  character: Character;
  flags: ReadonlySet<string>;
}

const asList = (v: string | string[]) => (Array.isArray(v) ? v : [v]);

export function evaluate(cond: Condition, ctx: ConditionContext): boolean {
  const c = ctx.character;
  if (cond.item !== undefined) return (c.inventory[cond.item] ?? 0) > 0;
  if (cond.flag !== undefined) return ctx.flags.has(cond.flag);
  if (cond.stat !== undefined) {
    return STATS.every((s) => cond.stat?.[s] === undefined || c.stats[s] >= (cond.stat[s] ?? 0));
  }
  if (cond.role !== undefined) return asList(cond.role).includes(c.role);
  if (cond.faction !== undefined)
    return c.faction !== null && asList(cond.faction).includes(c.faction);
  if (cond.era !== undefined) return asList(cond.era).includes(c.era);
  if (cond.currency !== undefined) return c.currency >= cond.currency;
  if (cond.power !== undefined) return c.power >= cond.power;
  if (cond.all !== undefined) return cond.all.every((x) => evaluate(x, ctx));
  if (cond.any !== undefined) return cond.any.some((x) => evaluate(x, ctx));
  if (cond.not !== undefined) return !evaluate(cond.not, ctx);
  throw new Error(`Empty condition: ${JSON.stringify(cond)}`);
}

/**
 * Short, player-facing reasons why `cond` is not met ([] when it is met), worded with the
 * universe's own terms: "Requires Lightsaber", "Requires Might 6", "Jedi Knight only".
 */
export function unmetReasons(cond: Condition, ctx: ConditionContext, pack: Pack): string[] {
  if (evaluate(cond, ctx)) return [];
  const terms = resolveTerms(pack);
  const nameOf = (list: readonly { id: string; name: string }[], id: string) =>
    findById(list, id)?.name ?? id;
  const orList = (names: string[]) =>
    names.length <= 1 ? (names[0] ?? '') : `${names.slice(0, -1).join(', ')} or ${names.at(-1)}`;

  if (cond.item !== undefined) return [`Requires ${nameOf(pack.items, cond.item)}`];
  if (cond.flag !== undefined) return ['Not available yet'];
  if (cond.stat !== undefined) {
    return STATS.filter((s) => {
      const need = cond.stat?.[s];
      return need !== undefined && ctx.character.stats[s] < need;
    }).map((s) => `Requires ${terms.stats[s].name} ${cond.stat?.[s]}`);
  }
  if (cond.role !== undefined)
    return [`${orList(asList(cond.role).map((r) => nameOf(pack.roles, r)))} only`];
  if (cond.faction !== undefined) {
    return [`${orList(asList(cond.faction).map((f) => nameOf(pack.factions, f)))} only`];
  }
  if (cond.era !== undefined)
    return [`Only during ${orList(asList(cond.era).map((e) => nameOf(pack.eras, e)))}`];
  if (cond.currency !== undefined) return [`Requires ${formatCurrency(terms, cond.currency)}`];
  if (cond.power !== undefined) {
    return [`Requires ${cond.power} ${terms.power?.points ?? 'power'}`];
  }
  if (cond.all !== undefined) return cond.all.flatMap((x) => unmetReasons(x, ctx, pack));
  if (cond.any !== undefined) {
    const parts = cond.any.flatMap((x) => unmetReasons(x, ctx, pack));
    return parts.length > 0 ? [`One of: ${parts.join('; ')}`] : ['Not available'];
  }
  return ['Not available'];
}

/** Every id a condition refers to, by kind. Used by the validator. */
export function* walkCondition(
  cond: Condition,
  path = '',
): Generator<{ key: keyof Condition; value: unknown; path: string }> {
  for (const key of Object.keys(cond) as (keyof Condition)[]) {
    const value = cond[key];
    if (key === 'all' || key === 'any') {
      const list = value as Condition[];
      for (let i = 0; i < list.length; i++)
        yield* walkCondition(list[i] as Condition, `${path}.${key}[${i}]`);
    } else if (key === 'not') {
      yield* walkCondition(value as Condition, `${path}.not`);
    } else {
      yield { key, value, path: `${path}.${key}` };
    }
  }
}
