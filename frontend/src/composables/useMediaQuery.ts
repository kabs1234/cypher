import { onBeforeUnmount, ref, type Ref } from 'vue';

export function useMediaQuery(query: string): Readonly<Ref<boolean>> {
  const media = window.matchMedia(query);
  const isMatching = ref(media.matches);
  const update = (evt: MediaQueryListEvent): void => {
    isMatching.value = evt.matches;
  };
  media.addEventListener('change', update);
  onBeforeUnmount(() => media.removeEventListener('change', update));
  return isMatching;
}
