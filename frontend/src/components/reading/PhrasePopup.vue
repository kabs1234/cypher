<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, useTemplateRef } from 'vue';
import { useI18n } from 'vue-i18n';

import type { Phrase, PhraseChange } from '@/api/types';
import SaveButton from '@/components/SaveButton.vue';
import TermDetail from '@/components/TermDetail.vue';

const props = defineProps<{
  phrases: ReadonlyArray<Phrase>;
  canEdit: boolean;
  error?: string;
}>();
const emit = defineEmits<{
  save: [phrase: Phrase, change: PhraseChange];
  remove: [phrase: Phrase];
  close: [];
}>();

const { t } = useI18n();
const card = useTemplateRef<HTMLElement>('card');
const editingId = ref<number>();
const draft = reactive({ note: '', translated: '' });

const heading = computed(() => props.phrases[0]?.original ?? '');
const terms = computed(() => {
  const linked = props.phrases.flatMap((phrase) => (phrase.term_detail ? [phrase.term_detail] : []));
  return linked.filter((term, index) => linked.findIndex((other) => other.id === term.id) === index);
});

onMounted(() => {
  card.value?.focus();
  document.addEventListener('keydown', closeOnEscape);
});

onBeforeUnmount(() => document.removeEventListener('keydown', closeOnEscape));

function closeOnEscape(evt: KeyboardEvent): void {
  if (evt.key === 'Escape') {
    emit('close');
  }
}

function startEditing(phrase: Phrase): void {
  editingId.value = phrase.id;
  Object.assign(draft, { note: phrase.note, translated: phrase.translated });
}

function submitEdit(phrase: Phrase): void {
  emit('save', phrase, { note: draft.note.trim(), translated: draft.translated.trim(), term: phrase.term });
  editingId.value = undefined;
}

function confirmRemove(phrase: Phrase): void {
  if (window.confirm(t('reading.deletePhraseConfirm', { original: phrase.original }))) {
    emit('remove', phrase);
  }
}
</script>

<template>
  <section
    ref="card"
    class="phrase-card"
    tabindex="-1"
    :aria-label="t('reading.phraseCard', { original: heading })"
  >
    <button type="button" class="phrase-card-close" @click="emit('close')">
      {{ t('reading.close') }}
    </button>
    <article v-for="phrase in phrases" :key="phrase.id" class="phrase-entry">
      <p class="phrase-pair">
        <span class="phrase-original" lang="en">{{ phrase.original }}</span>
        <template v-if="phrase.translated">
          <span class="phrase-arrow" aria-hidden="true">→</span>
          <span class="phrase-translated" lang="ru">{{ phrase.translated }}</span>
        </template>
      </p>
      <p v-if="phrase.note && editingId !== phrase.id" class="phrase-note" lang="ru">{{ phrase.note }}</p>
      <form
        v-if="editingId === phrase.id"
        class="phrase-form"
        @submit.prevent="submitEdit(phrase)"
      >
        <label class="phrase-field">
          {{ t('reading.note') }}
          <textarea v-model="draft.note" rows="2" maxlength="300" lang="ru"></textarea>
        </label>
        <label class="phrase-field">
          {{ t('reading.translatedWords') }}
          <input v-model="draft.translated" type="text" maxlength="200" lang="ru" />
        </label>
        <div class="phrase-actions">
          <button type="submit" class="button">{{ t('reading.savePhrase') }}</button>
          <button type="button" class="button button-quiet" @click="editingId = undefined">
            {{ t('common.cancel') }}
          </button>
        </div>
      </form>
      <div class="phrase-actions">
        <SaveButton :target="{ phrase: phrase.id }" label="phrase" />
        <template v-if="canEdit && editingId !== phrase.id">
          <button type="button" class="button button-quiet" @click="startEditing(phrase)">
            {{ t('reading.editPhrase') }}
          </button>
          <button type="button" class="button button-danger" @click="confirmRemove(phrase)">
            {{ t('reading.deletePhrase') }}
          </button>
        </template>
      </div>
    </article>
    <p v-if="error" class="phrase-error" role="alert">{{ error }}</p>
    <div v-for="term in terms" :key="term.id" class="phrase-term">
      <TermDetail :term="term" heading-level="h3" />
    </div>
  </section>
</template>

<style scoped>
.phrase-card {
  position: relative;
  display: grid;
  gap: var(--space-4);
  padding: var(--space-4) var(--space-5);
  border-left: 6px solid var(--draft);
  background: var(--surface);
}

.phrase-card:focus {
  outline: none;
}

.phrase-card:focus-visible {
  outline: 3px solid var(--focus);
  outline-offset: 2px;
}

.phrase-card-close {
  position: absolute;
  top: var(--space-2);
  right: var(--space-3);
  padding: 0;
  border: 0;
  background: none;
  color: var(--muted);
  font-size: 0.875rem;
  font-weight: 600;
  text-decoration: underline;
  cursor: pointer;
}

.phrase-entry {
  display: grid;
  gap: var(--space-2);
}

.phrase-entry + .phrase-entry {
  padding-top: var(--space-3);
  border-top: 1px solid var(--rule);
}

.phrase-pair {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: var(--space-2);
  padding-right: var(--space-7);
}

.phrase-original {
  font-family: var(--font-reading);
  font-style: italic;
  font-size: 1.25rem;
}

.phrase-arrow {
  color: var(--muted);
}

.phrase-translated {
  font-weight: 700;
  font-size: 1.125rem;
}

.phrase-note {
  max-width: var(--measure);
  font-family: var(--font-reading);
  font-size: 1.0625rem;
}

.phrase-form {
  display: grid;
  gap: var(--space-3);
  max-width: var(--measure);
}

.phrase-field {
  display: grid;
  gap: var(--space-1);
  font-weight: 600;
  font-size: 0.875rem;
}

.phrase-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  gap: var(--space-3);
}

.phrase-error {
  color: var(--danger);
  font-weight: 600;
}

.phrase-term {
  padding-top: var(--space-4);
  border-top: 2px solid var(--ink);
}
</style>
