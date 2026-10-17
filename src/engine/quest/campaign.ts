import type { GoalType, Scene } from '../pack/schema';

/** What the journal shows about one generated quest. */
export interface QuestSummary {
  index: number;
  goal: GoalType;
  /** "Rescue Mira Valen" — names come from the pack. */
  title: string;
  giver: string;
  location: string;
  boss: string;
  complications: ('might' | 'agility' | 'wits' | 'presence' | 'ambush')[];
  /** The last quest: its boss is the campaign's final confrontation. */
  final: boolean;
  /** Ids of this quest's scenes, in order. */
  sceneIds: string[];
}

/** A generated campaign: plain scenes the normal runner plays, plus a summary for the journal. */
export interface Campaign {
  seed: number;
  quests: QuestSummary[];
  /** Display name of the final boss. */
  nemesis: string;
  /**
   * Enemy strength multiplier the campaign was built with. 1 normally; lower when the
   * generator had to ease fights so that a winning line exists for this seed.
   */
  difficulty: number;
  /** True when the generator has played it through on its seed and won. */
  proven: boolean;
  scenes: Scene[];
}
