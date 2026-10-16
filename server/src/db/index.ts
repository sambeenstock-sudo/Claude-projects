import Database from "better-sqlite3";
import { mkdirSync } from "node:fs";
import { dirname } from "node:path";

export type Db = Database.Database;

const SCHEMA = `
CREATE TABLE IF NOT EXISTS universes (
  slug        TEXT PRIMARY KEY,
  name        TEXT NOT NULL,
  genre       TEXT NOT NULL,
  description TEXT NOT NULL,
  is_custom   INTEGER NOT NULL DEFAULT 0,
  created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS universe_profiles (
  slug           TEXT PRIMARY KEY REFERENCES universes(slug),
  profile_json   TEXT NOT NULL,
  schema_version INTEGER NOT NULL,
  model          TEXT NOT NULL,
  created_at     TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS game_sessions (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  universe_slug TEXT NOT NULL REFERENCES universes(slug),
  role          TEXT NOT NULL,
  era           TEXT NOT NULL,
  turn          INTEGER NOT NULL DEFAULT 0,
  created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS turns (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  session_id    INTEGER NOT NULL REFERENCES game_sessions(id),
  turn_number   INTEGER NOT NULL,
  player_action TEXT,
  narration     TEXT NOT NULL,
  created_at    TEXT NOT NULL DEFAULT (datetime('now')),
  UNIQUE (session_id, turn_number)
);
`;

/** Opens (creating if needed) the database and applies the schema. Pass ":memory:" in tests. */
export function openDb(path: string): Db {
  if (path !== ":memory:") mkdirSync(dirname(path), { recursive: true });
  const db = new Database(path);
  db.pragma("journal_mode = WAL");
  db.pragma("foreign_keys = ON");
  db.exec(SCHEMA);
  return db;
}
