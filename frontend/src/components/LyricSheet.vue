<script setup lang="ts">
import { computed } from 'vue';

import type { LyricLine } from '@/api/lyrics';
import type { Reference } from '@/api/types';
import { formatDuration } from '@/format';
import { placeReferences } from '@/lyricPlacement';

const props = defineProps<{
  lines: ReadonlyArray<LyricLine>;
  references: ReadonlyArray<Reference>;
  selectedReferenceId?: number;
}>();
const emit = defineEmits<{ select: [reference: Reference] }>();

const placedLines = computed(() => placeReferences(props.lines, props.references));
</script>

<template>
  <ol class="lyric-sheet">
    <li
      v-for="placed in placedLines"
      :key="placed.line.index"
      class="lyric-line"
      :class="{ 'is-annotated': placed.parts.some((part) => part.kind === 'quote') || placed.unquoted.length }"
    >
      <span class="lyric-time">
        {{ placed.line.seconds === null ? '' : formatDuration(Math.floor(placed.line.seconds)) }}
      </span>
      <span class="lyric-text">
        <template v-for="(part, partIndex) in placed.parts" :key="partIndex">
          <button
            v-if="part.kind === 'quote'"
            type="button"
            class="lyric-quote"
            :style="{ '--quote-color': `var(--type-${part.reference.term_type})` }"
            :aria-pressed="part.reference.id === selectedReferenceId"
            @click="emit('select', part.reference)"
          >
            {{ part.text }}
          </button>
          <template v-else>{{ part.text }}</template>
        </template>
        <button
          v-for="reference in placed.unquoted"
          :key="reference.id"
          type="button"
          class="lyric-marker"
          :aria-pressed="reference.id === selectedReferenceId"
          @click="emit('select', reference)"
        >
          {{ reference.term_name }}
        </button>
      </span>
    </li>
  </ol>
</template>

<style scoped>
.lyric-sheet {
  margin: 0;
  padding: 0;
  list-style: none;
  font-family: var(--font-reading);
  font-size: 1.125rem;
  line-height: 1.7;
}

.lyric-line {
  display: grid;
  grid-template-columns: 3.25rem 1fr;
  column-gap: var(--space-3);
  padding: 0.1rem 0;
  color: var(--muted);
}

.lyric-line.is-annotated {
  color: var(--ink);
}

.lyric-time {
  font-family: var(--font-display);
  font-size: 0.8125rem;
  padding-top: 0.3rem;
  color: var(--muted);
}

.lyric-quote {
  padding: 0 0.15em;
  border: 0;
  border-bottom: 3px solid var(--quote-color);
  background: color-mix(in srgb, var(--quote-color) 14%, transparent);
  font: inherit;
  color: inherit;
  cursor: pointer;
}

.lyric-quote:hover,
.lyric-quote[aria-pressed='true'] {
  background: var(--quote-color);
  color: var(--paper);
}

.lyric-marker {
  margin-left: var(--space-2);
  padding: 0 0.5rem;
  border: 2px solid var(--ink);
  border-radius: 999px;
  background: var(--surface);
  font-family: var(--font-display);
  font-size: 0.8125rem;
  font-weight: 600;
  cursor: pointer;
}

.lyric-marker[aria-pressed='true'] {
  background: var(--ink);
  color: var(--paper);
}
</style>
