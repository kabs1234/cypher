<script setup lang="ts">
import { computed, useTemplateRef } from 'vue';
import { useI18n } from 'vue-i18n';

import type { LyricLine } from '@/api/lyrics';
import type { Passage, Phrase } from '@/api/types';
import { useElementWidth } from '@/composables/useElementWidth';
import { formatDuration } from '@/format';
import { findFocusLine } from '@/reading/focus';

type Span = { readonly start: number; readonly end: number };

type FocusedPassage = {
  readonly passage: Passage;
  readonly seconds: number;
  readonly label: string;
};

type PlacedPassage = FocusedPassage & {
  readonly position: number;
  readonly lane: number;
  readonly isRightAnchored: boolean;
  readonly span: Span;
};

type Layout = {
  readonly durationSeconds: number;
  readonly widthPx: number;
  readonly labelWidthPx: number;
};

const NARROW_WIDTH_PX = 600;
const LABEL_WIDTH_PX = 215;
const NARROW_LABEL_WIDTH_PX = 100;
const LABEL_GAP_PX = 8;
const MAX_LANES = 6;
const SECONDS_PER_MINUTE = 60;
const LONG_TRACK_SECONDS = 300;
const MIN_SECONDS_BEFORE_END_TICK = 30;
const PERCENT = 100;

const props = defineProps<{
  durationSeconds: number;
  phrases: ReadonlyArray<Phrase>;
  passages: ReadonlyArray<Passage>;
  lines: ReadonlyArray<LyricLine>;
  selectedPassageId?: number;
}>();

const emit = defineEmits<{
  selectPhrase: [phrase: Phrase];
  selectPassage: [passageId: number];
}>();

const { t } = useI18n();
const timeline = useTemplateRef<HTMLElement>('timeline');
const widthPx = useElementWidth(timeline);
const isNarrow = computed(() => widthPx.value < NARROW_WIDTH_PX);

const placedPassages = computed(() =>
  placeInLanes(props.passages.map((passage) => focusPassage(passage, props.lines)), {
    durationSeconds: props.durationSeconds,
    widthPx: widthPx.value,
    labelWidthPx: isNarrow.value ? NARROW_LABEL_WIDTH_PX : LABEL_WIDTH_PX,
  }),
);

const phraseMarks = computed(() =>
  props.phrases.filter(
    (phrase, index) =>
      props.phrases.findIndex(
        (other) => other.line_index === phrase.line_index && other.seconds === phrase.seconds,
      ) === index,
  ),
);

const usedLaneCount = computed(
  () => Math.max(-1, ...placedPassages.value.map((placed) => placed.lane)) + 1,
);

const ticks = computed(() => {
  const step =
    isNarrow.value && props.durationSeconds > LONG_TRACK_SECONDS
      ? 2 * SECONDS_PER_MINUTE
      : SECONDS_PER_MINUTE;
  return Array.from(
    { length: Math.floor(props.durationSeconds / step) + 1 },
    (_, index) => index * step,
  ).filter((tick) => props.durationSeconds - tick >= MIN_SECONDS_BEFORE_END_TICK);
});

function focusPassage(passage: Passage, lines: ReadonlyArray<LyricLine>): FocusedPassage {
  const focus = findFocusLine(lines, passage);
  const isQuotedLine = focus !== undefined && focus.index !== passage.first_line;
  return {
    passage,
    seconds: focus?.seconds ?? passage.seconds,
    label: isQuotedLine ? focus.text : passage.first_line_text,
  };
}

function placeInLanes(
  passages: ReadonlyArray<FocusedPassage>,
  layout: Layout,
): ReadonlyArray<PlacedPassage> {
  const ordered = [...passages].sort((first, second) => first.seconds - second.seconds);
  return ordered.reduce<ReadonlyArray<PlacedPassage>>((placed, focused) => {
    const position = toPercent(focused.seconds, layout.durationSeconds);
    const offsetPx = (position / PERCENT) * layout.widthPx;
    const isRightAnchored = offsetPx + layout.labelWidthPx > layout.widthPx;
    const span = isRightAnchored
      ? { start: offsetPx - layout.labelWidthPx, end: offsetPx }
      : { start: offsetPx, end: offsetPx + layout.labelWidthPx };
    const lane = findFreeLane(placed, span);
    return [...placed, { ...focused, position, lane, isRightAnchored, span }];
  }, []);
}

function findFreeLane(placed: ReadonlyArray<PlacedPassage>, span: Span): number {
  const isLaneFree = (lane: number): boolean =>
    placed
      .filter((entry) => entry.lane === lane)
      .every((entry) => !doSpansOverlap(entry.span, span));
  const freeLane = Array.from({ length: MAX_LANES }, (_, lane) => lane).find(isLaneFree);
  return freeLane ?? placed.length % MAX_LANES;
}

function doSpansOverlap(first: Span, second: Span): boolean {
  return first.start < second.end + LABEL_GAP_PX && second.start < first.end + LABEL_GAP_PX;
}

function toPercent(seconds: number, durationSeconds: number): number {
  return durationSeconds > 0 ? Math.min((seconds / durationSeconds) * PERCENT, PERCENT) : 0;
}

function readPhraseColor(phrase: Phrase): string {
  return phrase.term_detail ? `var(--type-${phrase.term_detail.type})` : 'var(--paper)';
}
</script>

<template>
  <div ref="timeline" class="timeline" :style="{ '--lane-count': usedLaneCount }">
    <ol class="timeline-ruler" aria-hidden="true">
      <li
        v-for="tick in ticks"
        :key="tick"
        class="timeline-tick"
        :style="{ left: `${toPercent(tick, durationSeconds)}%` }"
      >
        {{ formatDuration(tick) }}
      </li>
      <li class="timeline-tick timeline-tick-end">{{ formatDuration(durationSeconds) }}</li>
    </ol>
    <div class="timeline-bar">
      <ol class="timeline-phrases" :aria-label="t('timeline.phrases')">
        <li
          v-for="phrase in phraseMarks"
          :key="phrase.id"
          class="timeline-phrase"
          :style="{ left: `${toPercent(phrase.seconds, durationSeconds)}%`, '--mark': readPhraseColor(phrase) }"
        >
          <button
            type="button"
            class="phrase-mark"
            :aria-label="t('timeline.phraseAt', { time: formatDuration(phrase.seconds), phrase: phrase.original })"
            :title="phrase.original"
            @click="emit('selectPhrase', phrase)"
          ></button>
        </li>
      </ol>
    </div>
    <ol class="timeline-moments" :aria-label="t('timeline.passages')">
      <li
        v-for="placed in placedPassages"
        :key="placed.passage.id"
        class="timeline-moment"
        :class="{ 'is-right': placed.isRightAnchored, 'has-wordplay': placed.passage.wordplay }"
        :style="{ left: `${placed.position}%`, '--lane': placed.lane }"
      >
        <button
          type="button"
          class="moment-button"
          :aria-pressed="placed.passage.id === selectedPassageId"
          :aria-label="t('timeline.passageAt', { time: formatDuration(placed.seconds), opening: placed.label })"
          @click="emit('selectPassage', placed.passage.id)"
        >
          <span class="moment-head"></span>
          <span class="moment-stem"></span>
          <span class="moment-label">
            <span class="moment-time">{{ formatDuration(placed.seconds) }}</span>
            <span class="moment-name" lang="en">{{ placed.label }}</span>
          </span>
        </button>
      </li>
    </ol>
  </div>
</template>

<style scoped>
.timeline {
  --bar-height: 18px;
  --lane-height: 3.25rem;
  position: relative;
  isolation: isolate;
  container-type: inline-size;
  padding-top: 1.5rem;
  height: calc(
    1.5rem + var(--bar-height) + var(--lane-count) * var(--lane-height) + 1rem
  );
}

.timeline-ruler,
.timeline-moments {
  margin: 0;
  padding: 0;
  list-style: none;
}

.timeline-tick {
  position: absolute;
  top: 0;
  transform: translateX(-50%);
  font-size: 0.75rem;
  color: var(--muted);
}

.timeline-tick:first-child {
  transform: none;
}

.timeline-tick-end {
  right: 0;
  transform: none;
  color: var(--ink);
  font-weight: 700;
}

.timeline-bar {
  position: relative;
  height: var(--bar-height);
  background: var(--ink);
  border-radius: 3px;
}

.timeline-phrases {
  margin: 0;
  padding: 0;
  list-style: none;
}

.timeline-phrase {
  position: absolute;
  z-index: 2;
  top: 50%;
  transform: translate(-50%, -50%);
}

.phrase-mark {
  display: block;
  width: 9px;
  height: 9px;
  padding: 0;
  border: 2px solid var(--ink);
  border-radius: 50%;
  background: var(--mark);
  cursor: pointer;
}

.phrase-mark:hover {
  transform: scale(1.4);
}

.phrase-mark:focus-visible {
  outline: 3px solid var(--focus);
  outline-offset: 2px;
}

.timeline-moment {
  position: absolute;
  top: 1.5rem;
}

.moment-button {
  position: relative;
  display: block;
  padding: 0;
  border: 0;
  background: none;
  cursor: pointer;
  text-align: left;
}

.moment-head {
  position: absolute;
  left: -2px;
  top: 0;
  width: 4px;
  height: var(--bar-height);
  background: var(--paper);
}

.has-wordplay .moment-head {
  background: var(--draft);
}

.moment-stem {
  position: absolute;
  left: -1px;
  top: var(--bar-height);
  width: 2px;
  height: calc(var(--lane) * var(--lane-height) + 0.75rem);
  background: var(--ink);
}

.moment-label {
  position: absolute;
  left: -1px;
  top: calc(var(--bar-height) + var(--lane) * var(--lane-height) + 0.75rem);
  z-index: 1;
  width: max-content;
  display: grid;
  column-gap: var(--space-2);
  padding: 0.2rem 0.5rem;
  border: 2px solid var(--ink);
  border-radius: 0 6px 6px 6px;
  background: var(--surface);
  white-space: nowrap;
}

.is-right .moment-label {
  left: auto;
  right: -1px;
  border-radius: 6px 0 6px 6px;
}

.moment-time {
  font-weight: 800;
  font-size: 0.9375rem;
}

.moment-name {
  font-family: var(--font-reading);
  font-style: italic;
  max-width: 12rem;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 0.8125rem;
  color: var(--muted);
}

.moment-button:hover .moment-label {
  border-color: var(--focus);
}

.moment-button:focus-visible {
  outline: none;
}

.moment-button:focus-visible .moment-label {
  outline: 3px solid var(--focus);
  outline-offset: 2px;
}

.moment-button[aria-pressed='true'] .moment-label {
  background: var(--ink);
  color: var(--paper);
}

.moment-button[aria-pressed='true'] .moment-name {
  color: var(--paper);
}

.moment-button[aria-pressed='true'] .moment-head {
  left: -4px;
  width: 8px;
}

@container (max-width: 600px) {
  .moment-name {
    display: none;
  }
}
</style>
