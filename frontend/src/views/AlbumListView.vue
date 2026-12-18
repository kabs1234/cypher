<script setup lang="ts">
import { watch } from 'vue';
import { RouterLink } from 'vue-router';

import { albums } from '@/api/resources';
import LoadState from '@/components/LoadState.vue';
import Pager from '@/components/Pager.vue';
import SearchSortBar from '@/components/SearchSortBar.vue';
import StatusBadge from '@/components/StatusBadge.vue';
import { useAsync } from '@/composables/useAsync';
import { useQueryState } from '@/composables/useQueryState';
import { formatAlbumByline } from '@/format';

const PAGE_SIZE = 20;
const SORT_OPTIONS = [
  { value: 'title', label: 'Title A–Z' },
  { value: '-release_year', label: 'Newest release' },
  { value: '-created_at', label: 'Recently added' },
] as const;

const query = useQueryState({ search: '', ordering: 'title', page: '1' });

const { data, error, isLoading, reload } = useAsync(() =>
  albums.list({
    search: query.state.value.search,
    ordering: query.state.value.ordering,
    page: Number(query.state.value.page),
  }),
);

watch(query.state, reload);
</script>

<template>
  <section class="intro">
    <h1 class="intro-title">Hear what the track is talking about.</h1>
    <p class="intro-text reading">
      Hip-hop is full of people, places, events, brands and faith that a
      listener from elsewhere may not know. Open a track to read its lyrics
      with those references explained, in English and Russian.
    </p>
  </section>

  <SearchSortBar
    label="Search albums and artists"
    :search="query.state.value.search"
    :ordering="query.state.value.ordering"
    :options="SORT_OPTIONS"
    @update:search="query.set({ search: $event })"
    @update:ordering="query.set({ ordering: $event })"
  />

  <LoadState :is-loading="isLoading && !data" :error="error" @retry="reload">
    <p v-if="!data?.count" class="empty">
      No albums match. Log in and find a song to import it.
    </p>
    <ul v-else class="album-list" aria-label="Albums">
      <li v-for="album in data?.results" :key="album.id" class="album-row">
        <RouterLink
          :to="{ name: 'album', params: { id: album.id } }"
          class="album-link"
        >
          <span
            class="album-title"
            :style="{ '--title-length': Math.max(album.title.length, 4) }"
            >{{ album.title }}</span
          >
          <span class="album-byline">
            {{ formatAlbumByline(album) }}
          </span>
        </RouterLink>
        <p v-if="album.overview" class="album-status">
          Briefing
          <StatusBadge :status="album.overview_status" />
        </p>
      </li>
    </ul>
    <Pager
      :page="Number(query.state.value.page)"
      :count="data?.count ?? 0"
      :page-size="PAGE_SIZE"
      @change="query.set({ page: String($event) })"
    />
  </LoadState>
</template>

<style scoped>
.intro {
  display: grid;
  gap: var(--space-4);
  padding-bottom: var(--space-6);
}

.intro-title {
  max-width: 16ch;
  font-size: clamp(2.25rem, 6vw, 4.5rem);
  font-weight: 800;
  font-stretch: 112%;
}

.album-list {
  container-type: inline-size;
  margin: 0;
  padding: 0;
  list-style: none;
  border-top: 3px solid var(--ink);
}

.album-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  padding: var(--space-5) 0;
  border-bottom: 1px solid var(--rule);
}

.album-link {
  display: grid;
  gap: var(--space-1);
  text-decoration: none;
}

.album-title {
  font-size: clamp(2.25rem, calc(110cqi / var(--title-length)), 7.5rem);
  font-weight: 800;
  font-stretch: 125%;
  line-height: 0.9;
  letter-spacing: -0.03em;
  overflow-wrap: break-word;
}

.album-link:hover .album-title {
  text-decoration: underline;
  text-decoration-color: var(--draft);
  text-decoration-thickness: 0.08em;
}

.album-byline {
  font-size: 1.125rem;
  color: var(--muted);
}

.album-status {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  color: var(--muted);
}

.empty {
  color: var(--muted);
}
</style>
