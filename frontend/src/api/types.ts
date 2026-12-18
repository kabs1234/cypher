export const TERM_TYPES = [
  'slang',
  'person',
  'place',
  'event',
  'brand',
  'religion',
  'other',
] as const;
export type TermType = (typeof TERM_TYPES)[number];

export const STATUSES = ['ai_generated', 'reviewed'] as const;
export type Status = (typeof STATUSES)[number];

export const ANNOTATION_STATUSES = [
  'none',
  'queued',
  'running',
  'done',
  'failed',
] as const;
export type AnnotationStatus = (typeof ANNOTATION_STATUSES)[number];

export const GENERATION_STEPS = ['full', 'translation', 'breakdown'] as const;
export type GenerationStep = (typeof GENERATION_STEPS)[number];

export const PHRASE_ORIGINS = ['translation', 'breakdown'] as const;
export type PhraseOrigin = (typeof PHRASE_ORIGINS)[number];

export type Page<TItem> = {
  readonly count: number;
  readonly next: string | null;
  readonly previous: string | null;
  readonly results: ReadonlyArray<TItem>;
};

export type ListQuery = {
  readonly search?: string;
  readonly ordering?: string;
  readonly page?: number;
  readonly page_size?: number;
};

type Stored = {
  readonly id: number;
  readonly created_at: string;
  readonly updated_at: string;
};

export type User = {
  readonly id: number;
  readonly username: string;
  readonly email: string;
  readonly is_staff: boolean;
  readonly date_joined: string;
};

export type Artist = Stored & {
  readonly name: string;
  readonly city_region: string;
  readonly active_since: number | null;
  readonly bio: string;
};

export type ArtistFilter = ListQuery;

export type AlbumPayload = {
  readonly title: string;
  readonly release_year: number | null;
  readonly artist: number;
  readonly overview: string;
  readonly overview_status: Status;
};
export type Album = Stored & AlbumPayload & { readonly artist_name: string };

export type Track = Stored & {
  readonly title: string;
  readonly album: number;
  readonly album_title: string;
  readonly artist: number;
  readonly artist_name: string;
  readonly track_number: number | null;
  readonly duration_seconds: number;
  readonly lrclib_id: number | null;
  readonly translation_status: AnnotationStatus;
  readonly breakdown_status: AnnotationStatus;
  readonly generation_error: string | null;
  readonly passage_count: number;
};

export type TermPayload = {
  readonly name: string;
  readonly type: TermType;
  readonly explanation: string;
  readonly explanation_ru: string;
  readonly sources: string;
  readonly status: Status;
  readonly notes: string;
};
export type Term = Stored & TermPayload;

export type LineTranslation = {
  readonly id: number;
  readonly track: number;
  readonly line_index: number;
  readonly text: string;
};

export type Phrase = Stored & {
  readonly track: number;
  readonly track_title: string;
  readonly line_index: number;
  readonly seconds: number;
  readonly original: string;
  readonly translated: string;
  readonly note: string;
  readonly term: number | null;
  readonly term_detail: Term | null;
  readonly origin: PhraseOrigin;
};

export type PhraseChange = {
  readonly translated: string;
  readonly note: string;
  readonly term: number | null;
};

export type Passage = Stored & {
  readonly track: number;
  readonly first_line: number;
  readonly last_line: number;
  readonly seconds: number;
  readonly first_line_text: string;
  readonly wordplay: string;
  readonly meaning: string;
  readonly interpretation: string;
  readonly is_unclear: boolean;
  readonly unclear_count: number | null;
};

export type PassageChange = {
  readonly first_line: number;
  readonly last_line: number;
  readonly wordplay: string;
  readonly meaning: string;
  readonly interpretation: string;
};

export type NeedsReviewPassage = Passage & {
  readonly track_title: string;
  readonly album_title: string;
};

export type RegenerationImpact = {
  readonly saved_phrases: number;
  readonly unclear_marks: number;
};

export type AlbumFilter = ListQuery & { readonly artist?: number };
export type TrackFilter = ListQuery & {
  readonly album?: number;
  readonly artist?: number;
  readonly translation_status?: AnnotationStatus;
  readonly breakdown_status?: AnnotationStatus;
};
export type TermFilter = ListQuery & {
  readonly type?: TermType;
  readonly status?: Status;
};
export type PhraseFilter = ListQuery & {
  readonly track?: number;
  readonly term?: number;
};
export type TrackPartFilter = ListQuery & { readonly track?: number };
