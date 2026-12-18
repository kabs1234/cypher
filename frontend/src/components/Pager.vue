<script setup lang="ts">
import { computed } from 'vue';

const props = defineProps<{ page: number; count: number; pageSize: number }>();
const emit = defineEmits<{ change: [page: number] }>();

const pageCount = computed(() =>
  Math.max(1, Math.ceil(props.count / props.pageSize)),
);
</script>

<template>
  <nav v-if="pageCount > 1" class="pager" aria-label="Pages">
    <button
      type="button"
      class="button button-quiet"
      :disabled="page <= 1"
      @click="emit('change', page - 1)"
    >
      Previous
    </button>
    <p class="pager-status">Page {{ page }} of {{ pageCount }}</p>
    <button
      type="button"
      class="button button-quiet"
      :disabled="page >= pageCount"
      @click="emit('change', page + 1)"
    >
      Next
    </button>
  </nav>
</template>

<style scoped>
.pager {
  display: flex;
  align-items: center;
  gap: var(--space-4);
  padding-top: var(--space-5);
}

.pager-status {
  color: var(--muted);
}
</style>
