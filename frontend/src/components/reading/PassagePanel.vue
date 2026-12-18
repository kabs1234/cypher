<script setup lang="ts">
import { computed, reactive, ref } from 'vue';
import { useI18n } from 'vue-i18n';
import { RouterLink, useRoute } from 'vue-router';

import { getErrorMessage } from '@/api/client';
import { markUnclear, passages } from '@/api/resources';
import type { Passage, PassageChange } from '@/api/types';
import { useAuth } from '@/auth/useAuth';

const props = defineProps<{
  passage: Passage;
  lineCount: number;
}>();
const emit = defineEmits<{
  changed: [passage: Passage];
  removed: [passageId: number];
  close: [];
}>();

const { t } = useI18n();
const route = useRoute();
const { isAuthenticated, isStaff } = useAuth();
const isEditing = ref(false);
const isBusy = ref(false);
const error = ref<string>();
const isUnclear = ref(props.passage.is_unclear);
const draft = reactive<PassageChange>(readDraft(props.passage));

const range = computed(() => ({
  first: props.passage.first_line + 1,
  last: props.passage.last_line + 1,
}));

function readDraft(passage: Passage): PassageChange {
  return {
    first_line: passage.first_line + 1,
    last_line: passage.last_line + 1,
    wordplay: passage.wordplay,
    meaning: passage.meaning,
    interpretation: passage.interpretation,
  };
}

async function run(action: () => Promise<void>): Promise<void> {
  isBusy.value = true;
  error.value = undefined;
  try {
    await action();
  } catch (failure: unknown) {
    error.value = getErrorMessage(failure);
  } finally {
    isBusy.value = false;
  }
}

function toggleUnclear(): Promise<void> {
  return run(async () => {
    await markUnclear(props.passage.id, !isUnclear.value);
    isUnclear.value = !isUnclear.value;
  });
}

function startEditing(): void {
  Object.assign(draft, readDraft(props.passage));
  isEditing.value = true;
}

function submitEdit(): Promise<void> {
  return run(async () => {
    const saved = await passages.patch(props.passage.id, {
      ...draft,
      first_line: draft.first_line - 1,
      last_line: draft.last_line - 1,
    });
    isEditing.value = false;
    emit('changed', saved);
  });
}

function confirmRemove(): Promise<void> {
  if (!window.confirm(t('passage.deleteConfirm', range.value))) {
    return Promise.resolve();
  }
  return run(async () => {
    await passages.remove(props.passage.id);
    emit('removed', props.passage.id);
  });
}
</script>

<template>
  <article class="passage" :aria-labelledby="`passage-${passage.id}`">
    <header class="passage-head">
      <h2 :id="`passage-${passage.id}`" class="passage-title">{{ t('passage.title', range) }}</h2>
      <button type="button" class="passage-close" @click="emit('close')">
        {{ t('passage.close') }}
      </button>
    </header>
    <p class="passage-opening" lang="en">{{ passage.first_line_text }}…</p>

    <form v-if="isEditing" class="passage-form" @submit.prevent="submitEdit">
      <div class="passage-range">
        <label class="passage-field">
          {{ t('passage.firstLine') }}
          <input v-model.number="draft.first_line" type="number" min="1" :max="lineCount" required />
        </label>
        <label class="passage-field">
          {{ t('passage.lastLine') }}
          <input v-model.number="draft.last_line" type="number" min="1" :max="lineCount" required />
        </label>
      </div>
      <p class="passage-hint">{{ t('passage.editHint') }}</p>
      <label class="passage-field">
        {{ t('passage.wordplay') }}
        <textarea v-model="draft.wordplay" rows="2" lang="ru"></textarea>
      </label>
      <label class="passage-field">
        {{ t('passage.meaning') }}
        <textarea v-model="draft.meaning" rows="4" lang="ru" required></textarea>
      </label>
      <label class="passage-field">
        {{ t('passage.interpretation') }}
        <textarea v-model="draft.interpretation" rows="3" lang="ru"></textarea>
      </label>
      <div class="passage-actions">
        <button type="submit" class="button" :disabled="isBusy">{{ t('common.saveChanges') }}</button>
        <button type="button" class="button button-quiet" @click="isEditing = false">
          {{ t('common.cancel') }}
        </button>
      </div>
    </form>

    <template v-else>
      <section v-if="passage.wordplay" class="passage-wordplay">
        <h3 class="passage-label">{{ t('passage.wordplay') }}</h3>
        <p class="passage-text" lang="ru">{{ passage.wordplay }}</p>
      </section>
      <section>
        <h3 class="passage-label">{{ t('passage.meaning') }}</h3>
        <p class="passage-text" lang="ru">{{ passage.meaning }}</p>
      </section>
      <section v-if="passage.interpretation">
        <h3 class="passage-label">{{ t('passage.interpretation') }}</h3>
        <p class="passage-text" lang="ru">{{ passage.interpretation }}</p>
      </section>
    </template>

    <footer class="passage-foot">
      <div v-if="isAuthenticated" class="unclear">
        <button
          type="button"
          class="unclear-toggle"
          :aria-pressed="isUnclear"
          :disabled="isBusy"
          @click="toggleUnclear"
        >
          <span class="unclear-box" aria-hidden="true"></span>
          {{ t('passage.stillUnclear') }}
        </button>
        <p class="passage-hint">{{ t('passage.unclearHint') }}</p>
      </div>
      <RouterLink
        v-else
        :to="{ name: 'login', query: { next: route.fullPath } }"
        class="passage-login"
      >
        {{ t('passage.loginForUnclear') }}
      </RouterLink>

      <template v-if="isStaff">
        <p v-if="passage.unclear_count !== null" class="passage-count">
          {{ t('passage.unclearCount', passage.unclear_count) }}
        </p>
        <div v-if="!isEditing" class="passage-actions">
          <button type="button" class="button button-quiet" @click="startEditing">
            {{ t('passage.edit') }}
          </button>
          <button type="button" class="button button-danger" :disabled="isBusy" @click="confirmRemove">
            {{ t('passage.delete') }}
          </button>
        </div>
      </template>
      <p v-if="error" class="passage-error" role="alert">{{ error }}</p>
    </footer>
  </article>
</template>

<style scoped>
.passage {
  display: grid;
  gap: var(--space-4);
  padding: var(--space-5);
  border: 2px solid var(--ink);
  border-radius: 10px;
  background: var(--surface);
}

.passage-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--space-3);
}

.passage-title {
  font-size: 1.5rem;
  font-weight: 800;
  font-stretch: 110%;
}

.passage-close {
  padding: 0;
  border: 0;
  background: none;
  color: var(--muted);
  font-size: 0.875rem;
  font-weight: 600;
  text-decoration: underline;
  cursor: pointer;
}

.passage-opening {
  margin-top: calc(var(--space-3) * -1);
  font-family: var(--font-reading);
  font-style: italic;
  color: var(--muted);
}

.passage-wordplay {
  padding: var(--space-3) var(--space-4);
  border-radius: 6px;
  background: color-mix(in srgb, var(--draft) 32%, transparent);
}

.passage-label {
  margin-bottom: var(--space-1);
  font-size: 0.9375rem;
  font-weight: 800;
}

.passage-text {
  max-width: var(--measure);
  font-family: var(--font-reading);
  font-size: 1.0625rem;
  line-height: 1.6;
}

.passage-form {
  display: grid;
  gap: var(--space-3);
}

.passage-range {
  display: flex;
  gap: var(--space-4);
}

.passage-field {
  display: grid;
  gap: var(--space-1);
  font-size: 0.875rem;
  font-weight: 600;
}

.passage-range input {
  width: 6rem;
}

.passage-foot {
  display: grid;
  gap: var(--space-3);
  padding-top: var(--space-4);
  border-top: 1px solid var(--rule);
}

.unclear {
  display: grid;
  gap: var(--space-1);
}

.unclear-toggle {
  display: inline-flex;
  align-items: center;
  justify-self: start;
  gap: var(--space-2);
  padding: 0.35rem 0.75rem 0.35rem 0.5rem;
  border: 2px solid var(--ink);
  border-radius: 999px;
  background: transparent;
  font-weight: 700;
  cursor: pointer;
}

.unclear-box {
  width: 1rem;
  height: 1rem;
  border: 2px solid var(--ink);
  border-radius: 50%;
}

.unclear-toggle[aria-pressed='true'] {
  background: var(--ink);
  color: var(--paper);
}

.unclear-toggle[aria-pressed='true'] .unclear-box {
  border-color: var(--draft);
  background: var(--draft);
}

.unclear-toggle:focus-visible {
  outline: 3px solid var(--focus);
  outline-offset: 2px;
}

.passage-hint,
.passage-count {
  font-size: 0.875rem;
  color: var(--muted);
}

.passage-count {
  color: var(--ink);
  font-weight: 700;
}

.passage-login {
  font-weight: 600;
}

.passage-actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-3);
}

.passage-error {
  color: var(--danger);
  font-weight: 600;
}
</style>
