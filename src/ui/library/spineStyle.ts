import type { Manifest } from '../../engine/pack/schema';
import { seedFromString } from '../../engine/rng';

const FALLBACK_ACCENTS = ['#7a8fb8', '#a0705a', '#6f9a7d', '#9a7aa8', '#b59a5b', '#5f8ea0'];

export function accentOf(pack: Manifest): string {
  return pack.theme?.accent ?? FALLBACK_ACCENTS[seedFromString(pack.id) % FALLBACK_ACCENTS.length]!;
}

/** Dark or light ink, whichever reads better on `hex` (WCAG relative luminance). */
export function inkFor(hex: string): string {
  const channel = (i: number) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  };
  const lum = 0.2126 * channel(1) + 0.7152 * channel(3) + 0.0722 * channel(5);
  return lum > 0.22 ? '#1a1712' : '#f7f3ea';
}

/** Stable per-pack spine height (in %) so the shelf looks hand-stacked but never shuffles. */
export function spineHeight(pack: Manifest): number {
  return 82 + (seedFromString(`${pack.id}:height`) % 19);
}
