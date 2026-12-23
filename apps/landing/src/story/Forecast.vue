<script setup>
import { computed, ref, watch } from 'vue';

import {
  AlarmClock,
  ArrowDownLeft,
  ArrowUpRight,
  ChartColumn,
  Cloud,
  CloudDrizzle,
  CloudMoon,
  CloudRain,
  CloudRainWind,
  CodeXml,
  MoonStar,
} from '@lucide/vue';

const props = defineProps({
  t: { type: Object, required: true },
  progress: { type: Number, required: true },
});
const icons = [CloudRainWind, CloudRain, CloudDrizzle, Cloud, CloudMoon, MoonStar];
const clouds = [100, 95, 86, 72, 44, 8];
const picked = ref(null);
const raw = ref(false);
const last = icons.length - 1;
const hour = computed(() => picked.value ?? Math.round(props.progress * last));
const part = computed(() => props.t.chapters[1]);
const speech = computed(() => (hour.value === last ? part.value.say : props.t.waiting[Math.floor(hour.value / 2)]));

watch(
  () => props.progress,
  (progress) => {
    if (progress === 0 || progress === 1) picked.value = null;
  },
);
</script>

<template>
  <div class="device forecast">
    <button class="device-top" :aria-pressed="raw" :aria-label="t.inspect" :title="t.inspect" @click="raw = !raw">
      <ArrowUpRight :size="17" /><code>weather.hourly("{{ t.coast }}")</code><b>MCP</b>
      <ChartColumn v-if="raw" :size="16" /><CodeXml v-else :size="17" />
    </button>
    <div v-if="raw" class="trace">
      <code
        ><ArrowUpRight :size="15" />{{ JSON.stringify({ location: t.coast, hours: [18, 19, 20, 21, 22, 23] }) }}</code
      >
      <code><ArrowDownLeft :size="15" />{{ JSON.stringify({ cloud_cover_pct: clouds }) }}</code>
    </div>
    <div v-else class="weather-hours" role="group" :aria-label="t.clouds">
      <button
        v-for="(icon, i) in icons"
        :key="i"
        :aria-pressed="hour === i"
        :aria-label="`${i + 18}:00 · ${t.clouds} ${clouds[i]}%`"
        @click="picked = i"
      >
        <time>{{ i + 18 }}:00</time><component :is="icon" :size="23" />
        <span>{{ clouds[i] }}%</span>
      </button>
    </div>
    <div class="result">
      <ArrowDownLeft :size="17" />{{ t.clouds }} {{ clouds[hour] }}% · {{ t.sky[hour] }}
      <span v-if="hour === last"><AlarmClock :size="15" />23:00</span>
    </div>
    <div class="bot-line" aria-live="polite">
      <span class="face" :class="hour === last ? 'face-5' : 'face-1'"></span>
      <blockquote :key="speech">{{ speech }}</blockquote>
    </div>
  </div>
</template>
