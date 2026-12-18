<script setup lang="ts">
import { ref } from 'vue';
import { useI18n } from 'vue-i18n';

import { getErrorMessage } from '@/api/client';
import { generate, getRegenerationImpact, type GenerationJob } from '@/api/lyrics';
import type { GenerationStep, Track } from '@/api/types';
import { isConfirmationNeeded } from '@/reading/generation';

const props = defineProps<{
  track: Track;
  hasTranslation: boolean;
}>();
const emit = defineEmits<{ started: [job: GenerationJob] }>();

const { t } = useI18n();
const isBusy = ref(false);
const error = ref<string>();

async function confirmRegeneration(step: GenerationStep): Promise<boolean> {
  if (!isConfirmationNeeded({ step, hasTranslation: props.hasTranslation })) {
    return true;
  }
  const impact = await getRegenerationImpact(props.track.id, step);
  const hasLosses = impact.saved_phrases > 0 || impact.unclear_marks > 0;
  const question = hasLosses
    ? t('generation.confirm', {
        saved: t('generation.savedPhrases', impact.saved_phrases),
        marks: t('generation.unclearMarks', impact.unclear_marks),
      })
    : t('generation.confirmPlain');
  return window.confirm(question);
}

async function start(step: GenerationStep): Promise<void> {
  isBusy.value = true;
  error.value = undefined;
  try {
    if (await confirmRegeneration(step)) {
      emit('started', await generate(props.track.id, step));
    }
  } catch (failure: unknown) {
    error.value = getErrorMessage(failure);
  } finally {
    isBusy.value = false;
  }
}
</script>

<template>
  <div class="controls">
    <button
      v-if="!hasTranslation"
      type="button"
      class="button"
      :disabled="isBusy"
      @click="start('translation')"
    >
      {{ t('generation.translate') }}
    </button>
    <button
      v-else
      type="button"
      class="button button-quiet"
      :disabled="isBusy"
      @click="start('translation')"
    >
      {{ t('generation.regenerateTranslation') }}
    </button>
    <button type="button" class="button button-quiet" :disabled="isBusy" @click="start('breakdown')">
      {{ t('generation.regenerateBreakdowns') }}
    </button>
    <button type="button" class="button button-quiet" :disabled="isBusy" @click="start('full')">
      {{ t('generation.regenerateAll') }}
    </button>
    <p v-if="error" class="controls-error" role="alert">{{ error }}</p>
  </div>
</template>

<style scoped>
.controls {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-3);
}

.controls-error {
  flex-basis: 100%;
  color: var(--danger);
  font-weight: 600;
}
</style>
