<script setup lang="ts">
import { computed, ref } from 'vue';
import { useI18n } from 'vue-i18n';

import type { LyricLine } from '@/api/lyrics';
import type { LineTranslation, Passage, Phrase } from '@/api/types';
import { formatDuration } from '@/format';
import { buildSheet, buildUnplacedKey, type PhraseGroup, type SheetLine } from '@/reading/placement';

const props = defineProps<{
  lines: ReadonlyArray<LyricLine>;
  translations: ReadonlyArray<LineTranslation>;
  phrases: ReadonlyArray<Phrase>;
  passages: ReadonlyArray<Passage>;
  showTranslation: boolean;
  openGroupKey?: string;
  selectedPassageId?: number;
}>();
const emit = defineEmits<{
  toggleGroup: [key: string];
  selectPassage: [passageId: number];
}>();

defineSlots<{
  phrases(props: { group: PhraseGroup }): unknown;
  passage(): unknown;
}>();

const { t } = useI18n();
const hoveredGroupKey = ref<string>();

const sheet = computed(() =>
  buildSheet({
    lines: props.lines,
    translations: props.translations,
    phrases: props.phrases,
    passages: props.passages,
  }),
);
const passagesById = computed(() => new Map(props.passages.map((passage) => [passage.id, passage])));
const hasTranslationColumn = computed(() => props.showTranslation && props.translations.length > 0);

function findPassageRange(passageId: number): { first: number; last: number } {
  const lineIndexes = sheet.value
    .filter((row) => row.passageId === passageId)
    .map((row) => row.line.index);
  return { first: (lineIndexes[0] ?? 0) + 1, last: (lineIndexes.at(-1) ?? 0) + 1 };
}

function buildRowClasses(row: SheetLine): Record<string, boolean> {
  const passage = row.passageId === undefined ? undefined : passagesById.value.get(row.passageId);
  return {
    'is-in-passage': passage !== undefined,
    'is-passage-start': row.isPassageStart,
    'is-passage-end': row.isPassageEnd,
    'has-wordplay': Boolean(passage?.wordplay),
    'is-selected': passage !== undefined && passage.id === props.selectedPassageId,
  };
}

function findOpenGroups(row: SheetLine): ReadonlyArray<PhraseGroup> {
  const unplacedGroups = row.unplaced.map((phrase) => ({
    key: buildUnplacedKey(phrase),
    span: { start: 0, end: 0 },
    phrases: [phrase],
  }));
  return [...row.groups, ...unplacedGroups].filter((group) => group.key === props.openGroupKey);
}

function readGroupColor(group: PhraseGroup | undefined): string {
  const linkedTerm = group?.phrases.find((phrase) => phrase.term_detail)?.term_detail;
  return linkedTerm ? `var(--type-${linkedTerm.type})` : 'var(--draft)';
}

function findGroup(row: SheetLine, key: string | undefined): PhraseGroup | undefined {
  return row.groups.find((group) => group.key === key);
}
</script>

<template>
  <div class="sheet" :class="{ 'has-translation': hasTranslationColumn }">
    <div class="sheet-head" aria-hidden="true">
      <span></span>
      <span>{{ t('reading.original') }}</span>
      <span v-if="hasTranslationColumn" lang="ru">{{ t('reading.translation') }}</span>
    </div>
    <ol class="sheet-lines">
      <li
        v-for="row in sheet"
        :key="row.line.index"
        class="sheet-row"
        :class="buildRowClasses(row)"
        :data-passage-start="row.isPassageStart ? row.passageId : undefined"
      >
        <span class="sheet-gutter">
          <button
            v-if="row.isPassageStart && row.passageId !== undefined"
            type="button"
            class="passage-bracket"
            :aria-pressed="row.passageId === selectedPassageId"
            :aria-label="t('reading.openBreakdown', findPassageRange(row.passageId))"
            @click="emit('selectPassage', row.passageId)"
          ></button>
          <span class="sheet-time">
            {{ row.line.seconds === null ? '' : formatDuration(Math.floor(row.line.seconds)) }}
          </span>
        </span>
        <span class="sheet-original" lang="en">
          <template v-for="(segment, index) in row.originalSegments" :key="index">
            <button
              v-if="segment.groupKey"
              type="button"
              class="phrase"
              :class="{ 'is-lit': hoveredGroupKey === segment.groupKey }"
              :style="{ '--phrase-color': readGroupColor(findGroup(row, segment.groupKey)) }"
              :aria-expanded="openGroupKey === segment.groupKey"
              @mouseenter="hoveredGroupKey = segment.groupKey"
              @mouseleave="hoveredGroupKey = undefined"
              @focus="hoveredGroupKey = segment.groupKey"
              @blur="hoveredGroupKey = undefined"
              @click="emit('toggleGroup', segment.groupKey)"
            >{{ segment.text }}</button>
            <template v-else>{{ segment.text }}</template>
          </template>
        </span>
        <span v-if="hasTranslationColumn" class="sheet-translation" lang="ru">
          <template v-for="(segment, index) in row.translationSegments" :key="index">
            <mark
              v-if="segment.groupKey"
              class="phrase-echo"
              :class="{ 'is-lit': hoveredGroupKey === segment.groupKey || openGroupKey === segment.groupKey }"
              :style="{ '--phrase-color': readGroupColor(findGroup(row, segment.groupKey)) }"
            >{{ segment.text }}</mark>
            <template v-else>{{ segment.text }}</template>
          </template>
        </span>
        <span v-if="row.unplaced.length" class="sheet-unplaced">
          <button
            v-for="phrase in row.unplaced"
            :key="phrase.id"
            type="button"
            class="unplaced-marker"
            :aria-expanded="openGroupKey === buildUnplacedKey(phrase)"
            @click="emit('toggleGroup', buildUnplacedKey(phrase))"
          >
            {{ phrase.original }}
          </button>
        </span>
        <div v-for="group in findOpenGroups(row)" :key="group.key" class="sheet-card">
          <slot name="phrases" :group="group" />
        </div>
        <div
          v-if="row.isPassageEnd && row.passageId !== undefined && row.passageId === selectedPassageId && $slots.passage"
          class="sheet-card"
        >
          <slot name="passage" />
        </div>
      </li>
    </ol>
  </div>
</template>

<style scoped>
.sheet {
  --gutter-width: 4.25rem;
  --bracket-width: 6px;
}

.sheet-head,
.sheet-row {
  display: grid;
  grid-template-columns: var(--gutter-width) minmax(0, 1fr);
  column-gap: var(--space-4);
}

.has-translation .sheet-head,
.has-translation .sheet-row {
  grid-template-columns: var(--gutter-width) minmax(0, 1.15fr) minmax(0, 1fr);
}

.sheet-head {
  padding-bottom: var(--space-2);
  border-bottom: 1px solid var(--rule);
  color: var(--muted);
  font-size: 0.875rem;
  font-weight: 600;
}

.sheet-lines {
  margin: 0;
  padding: 0;
  list-style: none;
}

.sheet-row {
  position: relative;
  padding: 0.2rem 0;
}

.sheet-gutter {
  position: relative;
  display: flex;
  justify-content: flex-end;
  padding-right: calc(var(--bracket-width) + var(--space-2));
}

.sheet-time {
  color: var(--muted);
  font-size: 0.8125rem;
  line-height: 1.95rem;
  font-variant-numeric: tabular-nums;
}

.is-in-passage::before {
  content: '';
  position: absolute;
  top: 0;
  bottom: 0;
  left: calc(var(--gutter-width) - var(--bracket-width));
  width: var(--bracket-width);
  background: var(--ink);
}

.is-in-passage.has-wordplay::before {
  background: var(--draft);
}

.is-passage-start::before {
  top: 0.35rem;
}

.is-passage-end::before {
  bottom: 0.35rem;
}

.is-in-passage.is-selected {
  background: var(--surface);
}

.is-in-passage.is-selected::before {
  background: var(--ink);
  width: calc(var(--bracket-width) + 3px);
}

.passage-bracket {
  position: absolute;
  inset: 0;
  z-index: 1;
  width: 100%;
  padding: 0;
  border: 0;
  background: transparent;
  cursor: pointer;
}

.passage-bracket:focus-visible {
  outline: 3px solid var(--focus);
  outline-offset: 2px;
}

.sheet-original {
  font-family: var(--font-reading);
  font-size: 1.1875rem;
  line-height: 1.65;
}

.sheet-translation {
  font-family: var(--font-display);
  font-stretch: 95%;
  font-size: 1rem;
  line-height: 1.95;
  color: var(--muted);
}

.phrase {
  padding: 0;
  border: 0;
  background: none;
  font: inherit;
  color: inherit;
  text-decoration: underline;
  text-decoration-color: var(--phrase-color);
  text-decoration-thickness: 3px;
  text-underline-offset: 0.22em;
  cursor: pointer;
}

.phrase.is-lit,
.phrase[aria-expanded='true'] {
  background: color-mix(in srgb, var(--phrase-color) 28%, transparent);
}

.phrase:focus-visible {
  outline: 3px solid var(--focus);
  outline-offset: 1px;
}

.phrase-echo {
  background: none;
  color: var(--ink);
  text-decoration: underline;
  text-decoration-color: var(--phrase-color);
  text-decoration-thickness: 2px;
  text-underline-offset: 0.22em;
}

.phrase-echo.is-lit {
  background: color-mix(in srgb, var(--phrase-color) 28%, transparent);
}

.sheet-unplaced {
  grid-column: 2 / -1;
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.unplaced-marker {
  padding: 0 var(--space-2);
  border: 1px dashed var(--ink);
  border-radius: 999px;
  background: transparent;
  font-size: 0.8125rem;
  font-weight: 600;
  cursor: pointer;
}

.sheet-card {
  grid-column: 2 / -1;
  margin: var(--space-2) 0 var(--space-3);
}

@media (max-width: 40rem) {
  .sheet {
    --gutter-width: 2.25rem;
  }

  .sheet-time {
    visibility: hidden;
  }

  .has-translation .sheet-head {
    display: none;
  }

  .has-translation .sheet-row {
    grid-template-columns: var(--gutter-width) minmax(0, 1fr);
  }

  .has-translation .sheet-translation {
    grid-column: 2;
    line-height: 1.5;
    padding-bottom: var(--space-2);
  }
}

@media (prefers-reduced-motion: no-preference) {
  .phrase,
  .phrase-echo {
    transition: background-color 120ms ease-out;
  }
}
</style>
