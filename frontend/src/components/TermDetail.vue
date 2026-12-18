<script setup lang="ts">
import { computed } from 'vue';
import { useI18n } from 'vue-i18n';
import { RouterLink } from 'vue-router';

import { phrases } from '@/api/resources';
import type { Term } from '@/api/types';
import StatusBadge from '@/components/StatusBadge.vue';
import TypeTag from '@/components/TypeTag.vue';
import { useAsync } from '@/composables/useAsync';
import { formatDuration, formatSourceLabel, splitSources } from '@/format';

const props = defineProps<{
  term: Term;
  headingLevel?: 'h1' | 'h2' | 'h3';
}>();

const { t } = useI18n();
const appearances = useAsync(() => phrases.listAll({ term: props.term.id }));
const sources = computed(() => splitSources(props.term.sources));
</script>

<template>
  <article class="term">
    <header class="term-header">
      <component :is="headingLevel ?? 'h2'" class="term-name">
        {{ term.name }}
      </component>
      <div class="term-meta">
        <TypeTag :type="term.type" />
        <StatusBadge :status="term.status" />
      </div>
    </header>

    <div class="reading" :lang="term.explanation_ru ? 'ru' : 'en'">
      <p>{{ term.explanation_ru || term.explanation }}</p>
    </div>

    <details v-if="term.explanation_ru && term.explanation" class="term-ru">
      <summary>{{ t('term.readInEnglish') }}</summary>
      <p class="reading" lang="en">{{ term.explanation }}</p>
    </details>

    <section v-if="term.notes" class="term-section">
      <h3 class="term-section-title">{{ t('term.editorNotes') }}</h3>
      <p class="term-notes">{{ term.notes }}</p>
    </section>

    <section class="term-section">
      <h3 class="term-section-title">{{ t('term.sources') }}</h3>
      <ul class="term-sources">
        <li v-for="source in sources" :key="source">
          <a :href="source" target="_blank" rel="noopener noreferrer">
            {{ formatSourceLabel(source) }}
          </a>
        </li>
      </ul>
    </section>

    <section v-if="appearances.data.value?.length" class="term-section">
      <h3 class="term-section-title">{{ t('term.comesUp') }}</h3>
      <ul class="term-appearances">
        <li v-for="phrase in appearances.data.value" :key="phrase.id">
          <RouterLink
            :to="{
              name: 'track',
              params: { id: phrase.track },
              query: { line: phrase.line_index },
            }"
          >
            {{ t('term.appearance', { track: phrase.track_title, time: formatDuration(phrase.seconds) }) }}
          </RouterLink>
        </li>
      </ul>
    </section>
  </article>
</template>

<style scoped>
.term {
  display: grid;
  gap: var(--space-4);
}

.term-header {
  display: grid;
  gap: var(--space-2);
}

.term-name {
  font-size: clamp(1.75rem, 3.5vw, 2.5rem);
  font-weight: 800;
  font-stretch: 112%;
}

.term-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-3);
}

.term-ru summary {
  cursor: pointer;
  font-weight: 600;
}

.term-ru p {
  margin-top: var(--space-2);
}

.term-section {
  display: grid;
  gap: var(--space-1);
}

.term-section-title {
  font-size: 1rem;
  font-weight: 700;
}

.term-notes {
  max-width: var(--measure);
  font-family: var(--font-reading);
  font-style: italic;
}

.term-sources,
.term-appearances {
  margin: 0;
  padding-left: 1.1rem;
}

.term-sources a {
  overflow-wrap: anywhere;
}
</style>
