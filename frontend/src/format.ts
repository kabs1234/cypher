import type { AnnotationStatus } from '@/api/types';
import { i18n } from '@/i18n';

const SECONDS_PER_MINUTE = 60;

export function formatDuration(totalSeconds: number): string {
  const wholeSeconds = Math.floor(totalSeconds);
  const minutes = Math.floor(wholeSeconds / SECONDS_PER_MINUTE);
  const seconds = wholeSeconds % SECONDS_PER_MINUTE;
  return `${minutes}:${String(seconds).padStart(2, '0')}`;
}

export function splitSources(sources: string): ReadonlyArray<string> {
  return sources
    .split('\n')
    .map((source) => source.trim())
    .filter(Boolean);
}

export function formatSourceLabel(source: string): string {
  try {
    const url = new URL(source);
    return decodeURIComponent(
      `${url.hostname.replace(/^www\./, '')}${url.pathname}`,
    );
  } catch {
    return source;
  }
}

export function splitParagraphs(text: string): ReadonlyArray<string> {
  return text
    .split(/\n\s*\n/)
    .map((paragraph) => paragraph.trim())
    .filter(Boolean);
}

export function formatAlbumByline(album: {
  readonly artist_name: string;
  readonly release_year: number | null;
}): string {
  return album.release_year === null
    ? album.artist_name
    : `${album.artist_name}, ${album.release_year}`;
}

export function formatTrackReading(track: {
  readonly breakdown_status: AnnotationStatus;
  readonly passage_count: number;
}): string {
  const { t } = i18n.global;
  switch (track.breakdown_status) {
    case 'queued':
    case 'running':
      return t('trackStatus.generating');
    case 'failed':
      return t('trackStatus.failed');
    case 'none':
      return t('trackStatus.none');
    case 'done':
      return t('trackStatus.passages', track.passage_count);
  }
}

export function parseYear(value: string | number): number | null {
  if (typeof value === 'number') {
    return value;
  }
  return value.trim() === '' ? null : Number(value);
}
