import { CUSTOM_NAME_MAX_LENGTH, CUSTOM_NAME_MIN_LENGTH } from "@rpg/shared";

/** Lower-case, ASCII, hyphen-separated slug. "The Lord of the Rings!" -> "the-lord-of-the-rings". */
export function slugify(name: string): string {
  return name
    .normalize("NFKD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/&/g, " and ")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

/** Collapses whitespace and validates a user-typed universe name. Returns null if unusable. */
export function normalizeCustomName(raw: unknown): string | null {
  if (typeof raw !== "string") return null;
  const name = raw.replace(/\s+/g, " ").trim();
  if (name.length < CUSTOM_NAME_MIN_LENGTH || name.length > CUSTOM_NAME_MAX_LENGTH) return null;
  if (slugify(name).length === 0) return null;
  return name;
}
