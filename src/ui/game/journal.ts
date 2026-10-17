/** Campaign progress for the journal: which quests are done, current and still ahead. */
import type { Campaign } from '../../engine/quest/campaign';
import type { GameState } from '../../engine/scene/state';

export type QuestStatus = 'done' | 'current' | 'ahead';

export interface JournalEntry {
  title: string;
  boss: string;
  final: boolean;
  status: QuestStatus;
}

export function journal(
  campaign: Campaign,
  state: Pick<GameState, 'sceneId' | 'status'>,
): JournalEntry[] {
  const finished = state.status === 'ended' || state.sceneId === 'campaign-victory';
  const current = finished
    ? -1
    : campaign.quests.findIndex((q) => q.sceneIds.includes(state.sceneId));
  return campaign.quests.map((q, i) => ({
    title: q.title,
    boss: q.boss,
    final: q.final,
    status:
      finished || (current >= 0 && i < current) ? 'done' : i === current ? 'current' : 'ahead',
  }));
}
