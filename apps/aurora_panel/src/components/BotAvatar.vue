<script setup lang="ts">
import { computed } from 'vue';

const props = defineProps<{ index: number }>();
const colors = [
  { ink: '#3059ba', fur: '#6289ee' },
  { ink: '#a85a26', fur: '#efa74c' },
  { ink: '#337061', fur: '#64b099' },
] as const;
const palette = computed(() => colors[props.index % colors.length] ?? colors[0]);
</script>
<template>
  <svg width="36" height="36" viewBox="0 0 20 20" shape-rendering="crispEdges" aria-hidden="true">
    <path :fill="palette.ink" d="M2 2h2v1h2v1h1v1h6V4h1V3h2V2h2v8h1v5h-2v1h-2v1H5v-1H3v-1H1v-5h1z" />
    <path :fill="palette.fur" d="M3 3h1v1h2v1h1v1h6V5h1V4h2V3h1v7h1v4h-2v1h-2v1H6v-1H4v-1H2v-4h1z" />
    <path fill="#c7ddff" d="M4 5h1v1h1v1H4zM16 5v2h-2V6h1V5z" />
    <path fill="#fffdf2" d="M3 10h2V9h3v1h1v1h2v-1h1V9h3v1h2v4h-2v1h-2v1H7v-1H5v-1H3z" />
    <path fill="#203053" d="M6 10h1v3H6zM13 10h1v3h-1zM9 13h2v1H9z" />
    <path fill="#ffb062" d="M4 13h2v1H4zM14 13h2v1h-2z" />
  </svg>
</template>
