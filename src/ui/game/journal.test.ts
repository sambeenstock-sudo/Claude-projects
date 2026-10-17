import { describe, expect, it } from 'vitest';
import { generateCampaign } from '../../engine/quest/generate';
import { makeCharacter, pack } from '../../engine/scene/testHelpers';
import { journal } from './journal';

const campaign = generateCampaign(pack, makeCharacter(), 8);
const statuses = (sceneId: string, status: 'playing' | 'ended' = 'playing') =>
  journal(campaign, { sceneId, status }).map((e) => e.status);

describe('journal', () => {
  it('marks nothing done at the start', () => {
    expect(statuses('campaign-intro')).toEqual(['ahead', 'ahead', 'ahead']);
  });

  it('tracks the current quest and the ones before it', () => {
    expect(statuses('q1-travel')).toEqual(['current', 'ahead', 'ahead']);
    expect(statuses('q2-boss')).toEqual(['done', 'current', 'ahead']);
    expect(statuses('q3-reward')).toEqual(['done', 'done', 'current']);
  });

  it('marks everything done at the victory', () => {
    expect(statuses('campaign-victory')).toEqual(['done', 'done', 'done']);
    expect(statuses('q3-reward', 'ended')).toEqual(['done', 'done', 'done']);
  });

  it('flags the final confrontation', () => {
    expect(
      journal(campaign, { sceneId: 'q1-offer', status: 'playing' }).map((e) => e.final),
    ).toEqual([false, false, true]);
  });
});
