<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, shallowRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { RouterLink } from 'vue-router';

import { getErrorMessage } from '@/api/client';
import { getLyrics, type GenerationJob } from '@/api/lyrics';
import { lineTranslations, passages, phrases, tracks } from '@/api/resources';
import type { AnnotationStatus, Phrase, PhraseChange, Track } from '@/api/types';
import { useAuth } from '@/auth/useAuth';
import LoadState from '@/components/LoadState.vue';
import GenerationControls from '@/components/reading/GenerationControls.vue';
import PassagePanel from '@/components/reading/PassagePanel.vue';
import PhrasePopup from '@/components/reading/PhrasePopup.vue';
import ReadingSheet from '@/components/reading/ReadingSheet.vue';
import SaveButton from '@/components/SaveButton.vue';
import TrackTimeline from '@/components/TrackTimeline.vue';
import { useAsync } from '@/composables/useAsync';
import { useMediaQuery } from '@/composables/useMediaQuery';
import { useQueryState } from '@/composables/useQueryState';
import { formatDuration } from '@/format';
import { readGenerationNotice } from '@/reading/generation';
import { buildSheet, findGroupKey } from '@/reading/placement';

const POLL_INTERVAL_MS = 3000;
const ACTIVE_STATUSES: ReadonlyArray<AnnotationStatus> = ['queued', 'running'];
const SHOW_TRANSLATION_KEY = 'cypher.showTranslation';
const INLINE_PANEL_QUERY = '(max-width: 64rem)';

const props = defineProps<{ id: number }>();

const { t } = useI18n();
const { isStaff } = useAuth();
const selection = useQueryState({ passage: '' });
const openGroupKey = ref<string>();
const phraseError = ref<string>();
const pollError = ref<string>();
const liveTrack = shallowRef<Track>();
const showTranslation = ref(localStorage.getItem(SHOW_TRANSLATION_KEY) !== 'false');
let pollTimer: ReturnType<typeof setTimeout> | undefined;

const isPanelInline = useMediaQuery(INLINE_PANEL_QUERY);

const lyrics = useAsync(() => getLyrics(props.id));

const page = useAsync(async () => {
  const [track, translations, trackPhrases, trackPassages] = await Promise.all([
    tracks.get(props.id),
    lineTranslations.listAll({ track: props.id }),
    phrases.listAll({ track: props.id }),
    passages.listAll({ track: props.id }),
  ]);
  const albumTracks = await tracks.listAll({ album: track.album });
  return { track, albumTracks, translations, phrases: trackPhrases, passages: trackPassages };
});

const track = computed(() => liveTrack.value ?? page.data.value?.track);
const lyricLines = computed(() => lyrics.data.value?.lines ?? []);
const trackPhrases = computed(() => page.data.value?.phrases ?? []);
const trackPassages = computed(() => page.data.value?.passages ?? []);
const translations = computed(() => page.data.value?.translations ?? []);

const activeStep = computed(() => readActiveStatus(track.value));
const isGenerating = computed(() => activeStep.value !== undefined);
const notice = computed(() => (track.value ? readGenerationNotice(track.value, isStaff.value) : undefined));

const selectedPassage = computed(() =>
  trackPassages.value.find((passage) => String(passage.id) === selection.state.value.passage),
);

const unreviewedTermCount = computed(() => {
  const unreviewed = trackPhrases.value
    .filter((phrase) => phrase.term_detail?.status === 'ai_generated')
    .map((phrase) => phrase.term);
  return new Set(unreviewed).size;
});

const longestWordLength = computed(() =>
  Math.max(1, ...(track.value?.title ?? '').split(/\s+/).map((word) => word.length)),
);

const neighbours = computed(() => {
  const albumTracks = page.data.value?.albumTracks ?? [];
  const index = albumTracks.findIndex((entry) => entry.id === props.id);
  return { previous: albumTracks[index - 1], next: albumTracks[index + 1] };
});

watch(activeStep, schedulePoll, { immediate: true });
watch(showTranslation, (isShown) => localStorage.setItem(SHOW_TRANSLATION_KEY, String(isShown)));
watch(
  () => [selectedPassage.value?.id, lyricLines.value.length] as const,
  ([passageId]) => scrollToPassage(passageId),
);

onBeforeUnmount(() => clearTimeout(pollTimer));

function readActiveStatus(current: Track | undefined): AnnotationStatus | undefined {
  return [current?.translation_status, current?.breakdown_status].find(
    (status): status is AnnotationStatus => status !== undefined && ACTIVE_STATUSES.includes(status),
  );
}

function schedulePoll(status: AnnotationStatus | undefined): void {
  clearTimeout(pollTimer);
  if (status !== undefined) {
    pollTimer = setTimeout(pollTrack, POLL_INTERVAL_MS);
  }
}

async function pollTrack(): Promise<void> {
  try {
    const fresh = await tracks.get(props.id);
    liveTrack.value = fresh;
    if (readActiveStatus(fresh) === undefined) {
      liveTrack.value = undefined;
      await page.reload();
    } else {
      schedulePoll(readActiveStatus(fresh));
    }
  } catch (failure: unknown) {
    pollError.value = getErrorMessage(failure);
  }
}

async function onGenerationStarted(job: GenerationJob): Promise<void> {
  pollError.value = undefined;
  liveTrack.value = await tracks.get(job.track);
}

async function scrollToPassage(passageId: number | undefined): Promise<void> {
  if (passageId === undefined) {
    return;
  }
  await nextTick();
  document
    .querySelector(`[data-passage-start="${passageId}"]`)
    ?.scrollIntoView({ block: 'center', behavior: 'smooth' });
}

function selectPassage(passageId: number): void {
  const isSame = selectedPassage.value?.id === passageId;
  selection.set({ passage: isSame ? '' : String(passageId) });
}

function toggleGroup(key: string): void {
  phraseError.value = undefined;
  openGroupKey.value = openGroupKey.value === key ? undefined : key;
}

function openPhraseFromTimeline(phrase: Phrase): void {
  const sheet = buildSheet({
    lines: lyricLines.value,
    translations: translations.value,
    phrases: trackPhrases.value,
    passages: trackPassages.value,
  });
  openGroupKey.value = findGroupKey(sheet, phrase);
}

async function savePhrase(phrase: Phrase, change: PhraseChange): Promise<void> {
  phraseError.value = undefined;
  try {
    await phrases.patch(phrase.id, change);
    await page.reload();
  } catch (failure: unknown) {
    phraseError.value = getErrorMessage(failure);
  }
}

async function removePhrase(phrase: Phrase): Promise<void> {
  phraseError.value = undefined;
  try {
    await phrases.remove(phrase.id);
    openGroupKey.value = undefined;
    await page.reload();
  } catch (failure: unknown) {
    phraseError.value = getErrorMessage(failure);
  }
}

async function onPassageChanged(): Promise<void> {
  await page.reload();
}

async function onPassageRemoved(): Promise<void> {
  selection.set({ passage: '' });
  await page.reload();
}
</script>

<template>
  <LoadState :is-loading="page.isLoading.value" :error="page.error.value" @retry="page.reload">
    <template v-if="page.data.value && track">
      <header class="track-header">
        <p class="track-byline">
          <RouterLink :to="{ name: 'album', params: { id: track.album } }">
            {{ track.album_title }}
          </RouterLink>
          <span aria-hidden="true"> / </span>
          <template v-if="track.track_number !== null">
            {{ t('track.position', { number: track.track_number, count: page.data.value.albumTracks.length }) }}
          </template>
          <RouterLink v-else :to="{ name: 'artist', params: { id: track.artist } }">
            {{ track.artist_name }}
          </RouterLink>
        </p>
        <h1 class="track-title" :style="{ '--longest-word': longestWordLength }">
          {{ track.title }}
        </h1>
        <div class="track-save">
          <SaveButton :target="{ track: track.id }" label="track" />
        </div>
        <p class="track-facts">
          {{ t('track.facts', { duration: formatDuration(track.duration_seconds) }) }},
          {{ t('trackStatus.passages', trackPassages.length).toLowerCase() }}
        </p>
      </header>

      <p class="caution" role="note">
        <span class="caution-stripe" aria-hidden="true"></span>
        <span>
          {{ t('track.caution') }}
          <template v-if="unreviewedTermCount">{{ t('track.unreviewed', unreviewedTermCount) }}</template>
        </span>
      </p>

      <section v-if="isStaff || notice" class="generation" aria-live="polite">
        <p
          v-if="notice"
          :class="notice.key === 'generation.failed' || notice.key === 'generation.failedPlain' ? 'generation-error' : 'generation-status'"
        >
          <template v-if="notice.key === 'generation.running'">
            {{ t(notice.key, { step: t(notice.stepKey) }) }}
          </template>
          <template v-else-if="notice.key === 'generation.failed'">{{ t(notice.key, notice.params) }}</template>
          <template v-else>{{ t(notice.key) }}</template>
        </p>
        <GenerationControls
          v-if="isStaff && !isGenerating"
          :track="track"
          :has-translation="translations.length > 0"
          @started="onGenerationStarted"
        />
        <p v-if="pollError" class="generation-error" role="alert">{{ pollError }}</p>
      </section>

      <section class="timeline-section" :aria-label="t('track.timeline')">
        <TrackTimeline
          v-if="trackPassages.length || trackPhrases.length"
          :duration-seconds="track.duration_seconds"
          :phrases="trackPhrases"
          :passages="trackPassages"
          :lines="lyricLines"
          :selected-passage-id="selectedPassage?.id"
          @select-phrase="openPhraseFromTimeline"
          @select-passage="selectPassage"
        />
        <p v-else class="empty">{{ t('track.nothingYet') }}</p>
      </section>

      <div class="track-layout" :class="{ 'has-panel': selectedPassage && !isPanelInline }">
        <section class="reading" aria-labelledby="reading-title">
          <div class="reading-head">
            <h2 id="reading-title" class="section-title">{{ t('reading.lyrics') }}</h2>
            <label v-if="translations.length" class="translation-toggle">
              <input v-model="showTranslation" type="checkbox" />
              {{ t('reading.showTranslation') }}
            </label>
          </div>

          <p v-if="lyrics.isLoading.value" class="empty">{{ t('reading.loadingLyrics') }}</p>
          <p v-else-if="lyrics.data.value?.is_instrumental" class="empty">{{ t('reading.instrumental') }}</p>
          <p v-else-if="lyrics.error.value" class="empty">
            {{ t('reading.lyricsUnavailable', { error: lyrics.error.value }) }}
          </p>

          <ReadingSheet
            v-if="lyricLines.length"
            :lines="lyricLines"
            :translations="translations"
            :phrases="trackPhrases"
            :passages="trackPassages"
            :show-translation="showTranslation"
            :open-group-key="openGroupKey"
            :selected-passage-id="selectedPassage?.id"
            @toggle-group="toggleGroup"
            @select-passage="selectPassage"
          >
            <template #phrases="{ group }">
              <PhrasePopup
                :phrases="group.phrases"
                :can-edit="isStaff"
                :error="phraseError"
                @save="savePhrase"
                @remove="removePhrase"
                @close="openGroupKey = undefined"
              />
            </template>
            <template v-if="selectedPassage && isPanelInline" #passage>
              <PassagePanel
                :key="selectedPassage.id"
                :passage="selectedPassage"
                :line-count="lyricLines.length"
                @changed="onPassageChanged"
                @removed="onPassageRemoved"
                @close="selection.set({ passage: '' })"
              />
            </template>
          </ReadingSheet>
        </section>

        <aside v-if="selectedPassage && !isPanelInline" class="panel">
          <PassagePanel
            :key="selectedPassage.id"
            :passage="selectedPassage"
            :line-count="lyricLines.length"
            @changed="onPassageChanged"
            @removed="onPassageRemoved"
            @close="selection.set({ passage: '' })"
          />
        </aside>
      </div>

      <nav class="track-nav" :aria-label="t('track.otherTracks')">
        <RouterLink
          v-if="neighbours.previous"
          :to="{ name: 'track', params: { id: neighbours.previous.id } }"
          class="track-nav-link"
        >
          <span class="track-nav-label">{{ t('track.previous') }}</span>
          {{ neighbours.previous.title }}
        </RouterLink>
        <RouterLink
          v-if="neighbours.next"
          :to="{ name: 'track', params: { id: neighbours.next.id } }"
          class="track-nav-link track-nav-next"
        >
          <span class="track-nav-label">{{ t('track.next') }}</span>
          {{ neighbours.next.title }}
        </RouterLink>
      </nav>
    </template>
  </LoadState>
</template>

<style scoped>
.track-header {
  display: grid;
  gap: var(--space-2);
}

.track-byline,
.track-facts {
  font-size: 1.125rem;
  color: var(--muted);
}

.track-header {
  container-type: inline-size;
}

.track-title {
  font-size: clamp(2rem, calc(100cqi / (var(--longest-word) * 0.9)), 9rem);
  font-weight: 800;
  font-stretch: 125%;
  line-height: 0.85;
  letter-spacing: -0.035em;
  overflow-wrap: break-word;
}

.caution {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  margin: var(--space-5) 0 var(--space-4);
  font-weight: 600;
}

.caution-stripe {
  flex: none;
  width: 2.5rem;
  height: 1rem;
  border-radius: 3px;
  background: var(--hatch);
}

.generation {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-3);
  padding-bottom: var(--space-4);
}

.generation-status {
  font-weight: 600;
}

.generation-error {
  color: var(--danger);
  font-weight: 600;
}

.timeline-section {
  padding-bottom: var(--space-4);
}

.track-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: var(--space-7);
  align-items: start;
  padding-top: var(--space-5);
  border-top: 3px solid var(--ink);
}

.reading {
  display: grid;
  gap: var(--space-4);
}

.reading-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
}

.section-title {
  font-size: 1.5rem;
  font-weight: 800;
}

.translation-toggle {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  font-weight: 600;
  cursor: pointer;
}

.translation-toggle input {
  width: 1.1rem;
  height: 1.1rem;
  accent-color: var(--ink);
}

.panel {
  position: sticky;
  top: var(--space-4);
  max-height: calc(100vh - var(--space-4) * 2);
  overflow-y: auto;
}

.track-nav {
  display: flex;
  justify-content: space-between;
  gap: var(--space-4);
  margin-top: var(--space-7);
  padding-top: var(--space-4);
  border-top: 1px solid var(--rule);
}

.track-nav-link {
  display: grid;
  font-weight: 700;
  font-size: 1.25rem;
  text-decoration: none;
}

.track-nav-link:hover {
  text-decoration: underline;
}

.track-nav-next {
  margin-left: auto;
  text-align: right;
}

.track-nav-label {
  font-size: 0.875rem;
  font-weight: 500;
  color: var(--muted);
}

.empty {
  color: var(--muted);
}

.track-layout.has-panel {
  grid-template-columns: minmax(0, 1.7fr) minmax(18rem, 1fr);
}


</style>
