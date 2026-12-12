import { computed, onScopeDispose, ref, watch } from 'vue';

import { defineStore } from 'pinia';

function media(query: string) {
  const mediaQuery = window.matchMedia(query);
  const matches = ref(mediaQuery.matches);
  const update = () => {
    matches.value = mediaQuery.matches;
  };
  mediaQuery.addEventListener('change', update);
  onScopeDispose(() => mediaQuery.removeEventListener('change', update));
  return matches;
}

/** 偏好只在当前页面生效，跟随系统时实时响应配色变化。 */
export const usePreferences = defineStore('preferences', () => {
  const narrow = media('(width < 760px)');
  const systemDark = media('(prefers-color-scheme: dark)');
  const theme = ref<'dark' | 'light' | 'system'>('system');
  const dark = computed(() => (theme.value === 'system' ? systemDark.value : theme.value === 'dark'));
  const landscape = ref(true);
  const wrap = ref(true);
  const rows = ref(narrow.value ? 2 : 3);
  const send = ref<'enter' | 'modifier'>(window.matchMedia('(pointer: coarse)').matches ? 'modifier' : 'enter');
  watch(dark, (enabled) => document.documentElement.classList.toggle('kun-dark-mode', enabled), { immediate: true });
  onScopeDispose(() => document.documentElement.classList.remove('kun-dark-mode'));
  return { narrow, theme, dark, landscape, wrap, rows, send };
});
