<script setup lang="ts">
import { computed } from 'vue';
import { useI18n } from 'vue-i18n';
import { RouterLink } from 'vue-router';

import { albums, artists } from '@/api/resources';
import type { Artist } from '@/api/types';
import LoadState from '@/components/LoadState.vue';
import { useAsync } from '@/composables/useAsync';
import { splitParagraphs } from '@/format';

const props = defineProps<{ id: number }>();
const { t } = useI18n();

const page = useAsync(async () => {
  const [artist, artistAlbums] = await Promise.all([
    artists.get(props.id),
    albums.listAll({ artist: props.id, ordering: '-release_year' }),
  ]);
  return { artist, artistAlbums };
});

const facts = computed(() =>
  page.data.value ? describeArtist(page.data.value.artist) : '',
);

const bioParagraphs = computed(() =>
  splitParagraphs(page.data.value?.artist.bio ?? ''),
);

function describeArtist(artist: Artist): string {
  const place = artist.city_region;
  const year = artist.active_since;
  if (place && year) {
    return `${t('artist.fromSince', { place, year })}.`;
  }
  if (place) {
    return `${t('artist.from', { place })}.`;
  }
  return year ? `${t('artist.since', { year })}.` : '';
}
</script>

<template>
  <LoadState
    :is-loading="page.isLoading.value"
    :error="page.error.value"
    @retry="page.reload"
  >
    <template v-if="page.data.value">
      <header class="artist-header">
        <h1 class="artist-name">{{ page.data.value.artist.name }}</h1>
        <p v-if="facts" class="artist-facts">{{ facts }}</p>
      </header>

      <div class="artist-layout">
        <section v-if="bioParagraphs.length" class="reading" :aria-label="t('artist.biography')">
          <p v-for="paragraph in bioParagraphs" :key="paragraph">{{ paragraph }}</p>
        </section>

        <section class="discography" aria-labelledby="discography-title">
          <h2 id="discography-title" class="section-title">{{ t('artist.albums') }}</h2>
          <ol class="discography-list">
            <li v-for="album in page.data.value.artistAlbums" :key="album.id">
              <RouterLink
                :to="{ name: 'album', params: { id: album.id } }"
                class="discography-link"
              >
                <span class="discography-year">{{ album.release_year ?? '' }}</span>
                <span class="discography-title">{{ album.title }}</span>
              </RouterLink>
            </li>
          </ol>
        </section>
      </div>
    </template>
  </LoadState>
</template>

<style scoped>
.artist-header {
  display: grid;
  gap: var(--space-3);
  padding-bottom: var(--space-6);
}

.artist-name {
  font-size: clamp(3rem, 10vw, 8rem);
  font-weight: 800;
  font-stretch: 125%;
  line-height: 0.88;
  letter-spacing: -0.035em;
  overflow-wrap: break-word;
}

.artist-facts {
  font-size: 1.125rem;
  color: var(--muted);
}

.artist-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(16rem, 24rem);
  gap: var(--space-7);
  align-items: start;
  padding-top: var(--space-5);
  border-top: 3px solid var(--ink);
}

.discography {
  display: grid;
  gap: var(--space-4);
}

.section-title {
  font-size: 1.5rem;
  font-weight: 800;
}

.discography-list {
  margin: 0;
  padding: 0;
  list-style: none;
  border-top: 1px solid var(--rule);
}

.discography-link {
  display: grid;
  grid-template-columns: 3.5rem 1fr;
  gap: var(--space-3);
  align-items: baseline;
  padding: var(--space-3) var(--space-2);
  border-bottom: 1px solid var(--rule);
  text-decoration: none;
}

.discography-link:hover {
  background: var(--surface);
}

.discography-year {
  color: var(--muted);
  font-weight: 600;
}

.discography-title {
  font-size: 1.25rem;
  font-weight: 800;
}

@media (max-width: 56rem) {
  .artist-layout {
    grid-template-columns: 1fr;
    gap: var(--space-6);
  }
}
</style>
