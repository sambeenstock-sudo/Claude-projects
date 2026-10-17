import type { Character } from '../character/character';
import type { RngState } from '../rng';

export type GameStatus = 'playing' | 'ended' | 'defeated';

/** One scene as the player saw it, plus what they chose there. */
export interface LogEntry {
  sceneId: string;
  title: string;
  paragraphs: string[];
  choice?: string;
  result?: string;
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
}
