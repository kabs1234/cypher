<script setup lang="ts">
import { useI18n } from 'vue-i18n';

const { t } = useI18n();
defineProps<{ isLoading: boolean; error?: string }>();
defineEmits<{ retry: [] }>();
</script>

<template>
  <p v-if="isLoading" class="load-state" role="status">{{ t('common.loading') }}</p>
  <div v-else-if="error" class="load-state load-state-error" role="alert">
    <p>{{ t('common.loadFailed', { error }) }}</p>
    <p>{{ t('common.loadHint') }}</p>
    <button type="button" class="button button-quiet" @click="$emit('retry')">
      {{ t('common.tryAgain') }}
    </button>
  </div>
  <slot v-else />
</template>

<style scoped>
.load-state {
  padding: var(--space-6) 0;
  color: var(--muted);
}

.load-state-error {
  display: grid;
  gap: var(--space-3);
  justify-items: start;
  color: var(--ink);
}
</style>
