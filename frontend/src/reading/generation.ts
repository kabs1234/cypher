import type { AnnotationStatus, GenerationStep, Track } from '@/api/types';

export type ConfirmationQuestion = {
  readonly step: GenerationStep;
  readonly hasTranslation: boolean;
};

export type GenerationNotice =
  | { readonly key: 'generation.queued' | 'generation.failedPlain' }
  | { readonly key: 'generation.running'; readonly stepKey: string }
  | { readonly key: 'generation.failed'; readonly params: { readonly reason: string } };

type TrackState = Pick<Track, 'translation_status' | 'breakdown_status' | 'generation_error'>;

const RUNNING: AnnotationStatus = 'running';
const QUEUED: AnnotationStatus = 'queued';
const FAILED: AnnotationStatus = 'failed';

export function isConfirmationNeeded(question: ConfirmationQuestion): boolean {
  return question.step !== 'translation' || question.hasTranslation;
}

export function readGenerationNotice(track: TrackState, isStaff: boolean): GenerationNotice | undefined {
  const statuses = [track.translation_status, track.breakdown_status];
  if (statuses.includes(RUNNING)) {
    const step = track.translation_status === RUNNING ? 'translation' : 'breakdown';
    return { key: 'generation.running', stepKey: `generation.steps.${step}` };
  }
  if (statuses.includes(QUEUED)) {
    return { key: 'generation.queued' };
  }
  if (!statuses.includes(FAILED)) {
    return undefined;
  }
  return isStaff && track.generation_error
    ? { key: 'generation.failed', params: { reason: track.generation_error } }
    : { key: 'generation.failedPlain' };
}
