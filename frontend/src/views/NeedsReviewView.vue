<script setup lang="ts">
import { useI18n } from 'vue-i18n';
import { RouterLink, type RouteLocationRaw } from 'vue-router';

import { listNeedsReview } from '@/api/resources';
import type { NeedsReviewPassage } from '@/api/types';
import LoadState from '@/components/LoadState.vue';
import { useAsync } from '@/composables/useAsync';

const { t } = useI18n();
const passages = useAsync(listNeedsReview);

function buildPassageLink(passage: NeedsReviewPassage): RouteLocationRaw {
  return { name: 'track', params: { id: passage.track }, query: { passage: String(passage.id) } };
}
</script>

<template>
  <h1 class="review-title">{{ t('review.title') }}</h1>
  <p class="review-lead">{{ t('review.lead') }}</p>

  <LoadState :is-loading="passages.isLoading.value" :error="passages.error.value" @retry="passages.reload">
    <p v-if="!passages.data.value?.length" class="empty">{{ t('review.empty') }}</p>
    <table v-else class="review">
      <thead>
        <tr>
          <th scope="col" class="review-count">{{ t('review.marks') }}</th>
          <th scope="col">{{ t('review.track') }}</th>
          <th scope="col">{{ t('review.lines') }}</th>
          <th scope="col">{{ t('review.opening') }}</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="passage in passages.data.value" :key="passage.id">
          <td class="review-count">{{ passage.unclear_count }}</td>
          <th scope="row" class="review-track">
            <RouterLink :to="buildPassageLink(passage)">{{ passage.track_title }}</RouterLink>
            <span class="review-album">{{ passage.album_title }}</span>
          </th>
          <td class="review-lines">
            {{ t('review.linesRange', { first: passage.first_line + 1, last: passage.last_line + 1 }) }}
          </td>
          <td class="review-opening" lang="en">{{ passage.first_line_text }}…</td>
        </tr>
      </tbody>
    </table>
  </LoadState>
</template>

<style scoped>
.review-title {
  font-size: clamp(2.5rem, 7vw, 5rem);
  font-weight: 800;
  font-stretch: 118%;
  letter-spacing: -0.02em;
}

.review-lead {
  max-width: 44rem;
  padding: var(--space-3) 0 var(--space-5);
  color: var(--muted);
  font-size: 1.125rem;
}

.review {
  width: 100%;
  border-collapse: collapse;
  border-top: 3px solid var(--ink);
}

.review th,
.review td {
  padding: var(--space-3) var(--space-4) var(--space-3) 0;
  border-bottom: 1px solid var(--rule);
  text-align: left;
  vertical-align: baseline;
}

.review thead th {
  padding-top: var(--space-2);
  padding-bottom: var(--space-2);
  color: var(--muted);
  font-size: 0.875rem;
  font-weight: 600;
}

.review .review-count {
  width: 1%;
  text-align: right;
  font-variant-numeric: tabular-nums;
}

.review tbody .review-count {
  font-size: 2rem;
  font-weight: 800;
  font-stretch: 120%;
  line-height: 1;
}

.review-track {
  font-size: 1.125rem;
  font-weight: 800;
}

.review-album {
  display: block;
  color: var(--muted);
  font-size: 0.875rem;
  font-weight: 500;
}

.review-lines {
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}

.review-opening {
  font-family: var(--font-reading);
  font-style: italic;
}

.empty {
  color: var(--muted);
}

@media (max-width: 40rem) {
  .review thead {
    display: none;
  }

  .review tr {
    display: grid;
    grid-template-columns: auto 1fr;
    gap: 0 var(--space-3);
    padding: var(--space-3) 0;
    border-bottom: 1px solid var(--rule);
  }

  .review th,
  .review td {
    padding: 0;
    border: 0;
  }

  .review tbody .review-count {
    grid-row: span 3;
  }

  .review-track,
  .review-lines,
  .review-opening {
    grid-column: 2;
  }
}
</style>
