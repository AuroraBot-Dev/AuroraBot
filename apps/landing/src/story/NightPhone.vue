<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue';

import { BatteryFull, BellOff, LockKeyhole, Send, Signal, Wifi } from '@lucide/vue';

import { times } from '../content/copy';

const props = defineProps({
  t: { type: Object, required: true },
  choice: { type: Number, default: null },
});
const awake = defineModel('awake', { type: Boolean, required: true });
const part = computed(() => props.t.chapters[2]);
const notify = computed(() => props.choice === 1 || awake.value);
const reply = computed(() => (props.choice === 1 ? props.t.seen : props.t.stillUp));

const screen = ref();
const active = ref(false);
const observer = new IntersectionObserver(
  ([entry]) => {
    active.value = entry.intersectionRatio >= 0.65;
  },
  { threshold: 0.65 },
);
onMounted(() => observer.observe(screen.value));
onUnmounted(() => observer.disconnect());
const text = computed(() => {
  if (!awake.value) return part.value.live;
  return props.choice === 1 ? props.t.echo : props.t.hurry;
});
</script>

<template>
  <div ref="screen" class="phone" :class="{ active }">
    <div class="status-bar">
      <LockKeyhole :size="14" /><Signal :size="15" /><Wifi :size="15" /><BatteryFull :size="19" />
    </div>
    <time>{{ times[2] }}</time>
    <i v-if="awake" class="comet" aria-hidden="true"></i>
    <span v-if="awake" class="outgoing">{{ reply }}</span>
    <div class="notification" :class="{ silent: !notify }" aria-live="polite">
      <template v-if="notify">
        <span class="face face-3"></span>
        <span
          ><b>Aurore</b><span :key="Number(awake)">{{ text }}</span></span
        >
      </template>
      <template v-else><BellOff :size="20" />{{ t.quiet }}</template>
    </div>
    <button v-if="!awake" class="message" @click="awake = true">{{ reply }}<Send :size="15" /></button>
  </div>
</template>
