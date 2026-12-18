<script setup lang="ts">
import type { FieldErrors } from '@/api/client';

defineProps<{ errors: FieldErrors; formError?: string }>();
</script>

<template>
  <ul
    v-if="errors.non_field_errors || formError"
    class="form-errors"
    role="alert"
  >
    <li v-for="message in errors.non_field_errors" :key="message">
      {{ message }}
    </li>
    <li v-if="formError">{{ formError }}</li>
  </ul>
</template>
