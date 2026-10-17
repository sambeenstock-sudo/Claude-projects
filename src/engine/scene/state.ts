import type { Character } from '../character/character';
import type { CombatState } from '../combat/combat';
import type { Stat } from '../pack/schema';
import type { Campaign } from '../quest/campaign';
import type { RngState } from '../rng';

export type GameStatus = 'playing' | 'ended' | 'defeated';

export type LogLine =
  /** A skill check, with the numbers behind it. */
  | {
      kind: 'check';
      stat: Stat;
      roll: number;
      modifier: number;
      total: number;
      difficulty: number;
      success: boolean;
      text: string;
    }
  /** One beat of combat. Health/power fields are changes (negative = lost). */
  | {
      kind: 'combat';
      by: 'player' | 'enemy';
      text: string;
      enemyHealth?: number;
      playerHealth?: number;
      power?: number;
    }
  /** Result text, loot, rests and level-ups. */
  | { kind: 'note'; text: string };

/** One scene as the player saw it, plus what happened there. */
export interface LogEntry {
  sceneId: string;
  title: string;
  paragraphs: string[];
  choice?: string;
  lines: LogLine[];
}

/** Everything needed to save and resume a run. Plain JSON. */
export interface GameState {
  packId: string;
  seed: number;
  rng: RngState;
  character: Character;
  /** Flags that are currently set, sorted. */
  flags: string[];
  sceneId: string;
  status: GameStatus;
  /** The last entry is the current scene while playing. */
  log: LogEntry[];
  /** A fight in progress in the current scene, or null. */
  combat: CombatState | null;
  /** Present when playing a generated campaign instead of the pack's own scenes. */
  campaign?: Campaign;
}
