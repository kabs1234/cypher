import { requestJson } from './client';
import type { GenerationStep, RegenerationImpact, Track } from './types';

export type LyricLine = {
  readonly index: number;
  readonly seconds: number | null;
  readonly text: string;
};

export type Lyrics = {
  readonly is_instrumental: boolean;
  readonly has_synced: boolean;
  readonly lines: ReadonlyArray<LyricLine>;
};

export type LrclibResult = {
  readonly lrclib_id: number;
  readonly track: string;
  readonly artist: string;
  readonly album: string;
  readonly duration_seconds: number;
  readonly has_synced: boolean;
  readonly already_imported_track_id: number | null;
};

export type GenerationJob = {
  readonly id: number;
  readonly step: GenerationStep;
  readonly status: string;
  readonly track: number;
};

export function getLyrics(trackId: number): Promise<Lyrics> {
  return requestJson(`/tracks/${trackId}/lyrics/`);
}

export function searchLrclib(query: string): Promise<ReadonlyArray<LrclibResult>> {
  return requestJson(`/lrclib/search/?${new URLSearchParams({ q: query })}`);
}

export function importTrack(lrclibId: number): Promise<Track> {
  return requestJson('/tracks/import/', {
    method: 'POST',
    body: JSON.stringify({ lrclib_id: lrclibId }),
  });
}

export function generate(trackId: number, step: GenerationStep): Promise<GenerationJob> {
  return requestJson(`/tracks/${trackId}/generate/`, {
    method: 'POST',
    body: JSON.stringify({ step }),
  });
}

export function getRegenerationImpact(
  trackId: number,
  step: GenerationStep,
): Promise<RegenerationImpact> {
  return requestJson(`/tracks/${trackId}/regeneration-impact/?${new URLSearchParams({ step })}`);
}
