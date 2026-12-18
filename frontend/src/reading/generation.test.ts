import { describe, expect, it } from 'vitest';

import { isConfirmationNeeded, readGenerationNotice } from './generation';

describe('isConfirmationNeeded', () => {
  it('skips confirming the first translation', () => {
    expect(isConfirmationNeeded({ step: 'translation', hasTranslation: false })).toBe(false);
  });

  it('confirms regenerating an existing translation', () => {
    expect(isConfirmationNeeded({ step: 'translation', hasTranslation: true })).toBe(true);
  });

  it('always confirms breakdowns and full runs', () => {
    expect(isConfirmationNeeded({ step: 'breakdown', hasTranslation: false })).toBe(true);
    expect(isConfirmationNeeded({ step: 'full', hasTranslation: false })).toBe(true);
  });
});

describe('readGenerationNotice', () => {
  const failedTrack = { translation_status: 'failed', breakdown_status: 'done', generation_error: null } as const;

  it('tells a reader that generation failed without a reason', () => {
    expect(readGenerationNotice(failedTrack, false)).toEqual({ key: 'generation.failedPlain' });
  });

  it('gives staff the reason when there is one', () => {
    const track = { ...failedTrack, generation_error: 'translation: quota' };

    expect(readGenerationNotice(track, true)).toEqual({
      key: 'generation.failed',
      params: { reason: 'translation: quota' },
    });
  });

  it('reports a running step', () => {
    const track = { translation_status: 'running', breakdown_status: 'queued', generation_error: null } as const;

    expect(readGenerationNotice(track, false)).toEqual({
      key: 'generation.running',
      stepKey: 'generation.steps.translation',
    });
  });

  it('reports a queued job', () => {
    const track = { translation_status: 'done', breakdown_status: 'queued', generation_error: null } as const;

    expect(readGenerationNotice(track, false)).toEqual({ key: 'generation.queued' });
  });

  it('has nothing to say when both steps are settled', () => {
    const track = { translation_status: 'done', breakdown_status: 'done', generation_error: null } as const;

    expect(readGenerationNotice(track, true)).toBeUndefined();
  });
});
