<script setup lang="ts">
import { computed } from 'vue';
const props = defineProps<{ term: string; text: string }>();
const parts = computed(() => {
  if (!props.term) return [props.text];
  const needle = props.term.replaceAll(/[.*+?^${}()|[\]\\]/g, String.raw`\$&`);
  return props.text.split(new RegExp(`(${needle})`, 'ig'));
});
</script>
<template>
  <template v-for="(part, index) in parts" :key="index">
    <mark v-if="index % 2">{{ part }}</mark>
    <template v-else>{{ part }}</template>
  </template>
</template>
<style scoped>
mark {
  color: #302814;
  background: #ffe9a4;
  border-radius: 2px;
}

mark.hit {
  color: #241806;
  background: #ffb84f;
}
</style>
