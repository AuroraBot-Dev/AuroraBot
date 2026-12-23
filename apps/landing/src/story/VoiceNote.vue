<script setup>
import { onBeforeUnmount, ref, watch } from 'vue';

import { Pause, Play } from '@lucide/vue';

import { useAudio } from '../layout/useAudio';

const props = defineProps({ t: { type: Object, required: true }, active: Boolean });
const emit = defineEmits(['listening']);
const base = import.meta.env.BASE_URL;

const { player, playing, failed, toggle, pause, onError } = useAudio();
const elapsed = ref(0);

watch(playing, (value) => emit('listening', value));
watch(
  () => props.active,
  (active) => {
    if (!active) pause();
  },
);
onBeforeUnmount(() => emit('listening', false));
</script>

<template>
  <audio
    ref="player"
    :src="`${base}audio/coast.mp3`"
    preload="none"
    @playing="playing = true"
    @pause="playing = false"
    @ended="elapsed = 0"
    @timeupdate="elapsed = player.currentTime"
    @error="onError"
  ></audio>
  <button
    class="prompt voice"
    :aria-label="failed ? t.retry : playing ? t.pause : t.actions[3]"
    @click="toggle"
    :aria-pressed="playing"
  >
    <Pause v-if="playing" :size="17" fill="currentColor" /><Play v-else :size="17" fill="currentColor" />
    {{ failed ? t.retry : playing ? t.pause : t.actions[3] }}
    <span v-if="!failed" class="wave" aria-hidden="true">
      <i
        v-for="(height, i) in [4, 9, 15, 11, 6, 14, 19, 9, 5, 10, 8, 16, 21, 12, 6, 9, 14, 20, 11, 7, 4, 8]"
        :key="i"
        :style="{ height: `${height}px`, opacity: i < elapsed * 2 ? 1 : 0.35 }"
      ></i>
    </span>
    <span v-if="!failed">{{ Math.ceil(11 - elapsed) }}″</span>
  </button>
</template>
