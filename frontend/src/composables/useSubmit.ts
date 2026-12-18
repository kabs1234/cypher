import { ref, type Ref } from 'vue';

import {
  getErrorMessage,
  getFieldErrors,
  type FieldErrors,
} from '@/api/client';

export type SubmitState = {
  readonly errors: Ref<FieldErrors>;
  readonly formError: Ref<string | undefined>;
  readonly isSaving: Ref<boolean>;
  readonly submit: (action: () => Promise<void>) => Promise<void>;
};

export function useSubmit(): SubmitState {
  const errors = ref<FieldErrors>({});
  const formError = ref<string>();
  const isSaving = ref(false);

  async function submit(action: () => Promise<void>): Promise<void> {
    isSaving.value = true;
    errors.value = {};
    formError.value = undefined;
    try {
      await action();
    } catch (failure: unknown) {
      errors.value = getFieldErrors(failure);
      formError.value = Object.keys(errors.value).length
        ? undefined
        : getErrorMessage(failure);
    } finally {
      isSaving.value = false;
    }
  }

  return { errors, formError, isSaving, submit };
}
