<script setup lang="ts">
import { useI18n } from 'vue-i18n';

import type { Status } from '@/api/types';

defineProps<{ status: Status }>();
const { t } = useI18n();
</script>

<template>
  <span v-if="status === 'reviewed'" class="status status-reviewed">
    {{ t('common.reviewed') }}
  </span>
  <span v-else class="status status-ai">
    <span class="status-swatch" aria-hidden="true"></span>
    {{ t('common.aiGenerated') }}
  </span>
</template>

<style scoped>
.status {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  padding: 0.15rem 0.6rem 0.15rem 0.2rem;
  border: 2px solid var(--ink);
  border-radius: 999px;
  font-family: var(--font-display);
  font-size: 0.8125rem;
  font-weight: 600;
  line-height: 1.4;
  white-space: nowrap;
}

.status-reviewed {
  padding-left: 0.6rem;
  background: var(--ink);
  color: var(--paper);
}

.status-ai {
  background: var(--surface);
}

.status-swatch {
  width: 1.1rem;
  height: 1.1rem;
  border-radius: 999px;
  background: var(--hatch);
}
</style>
