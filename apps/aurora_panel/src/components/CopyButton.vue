<script setup lang="ts">
import { onUnmounted, ref } from 'vue';

import { Check, Copy } from '@lucide/vue';
const props = defineProps<{ compact?: boolean; label: string; text: string }>();
const feedback = ref('');
let timer: ReturnType<typeof setTimeout>;
async function copy() {
  try {
    await navigator.clipboard.writeText(props.text);
    feedback.value = '已复制';
  } catch {
    feedback.value = '复制失败';
  }
  clearTimeout(timer);
  timer = setTimeout(() => {
    feedback.value = '';
  }, 1600);
}
onUnmounted(() => clearTimeout(timer));
</script>
<template>
  <button :title="label" :aria-label="feedback || label" @click="copy">
    <component :is="feedback === '已复制' ? Check : Copy" :size="15" />
    <span v-if="!compact || feedback" aria-live="polite">{{ feedback || label }}</span>
  </button>
</template>
