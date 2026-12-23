<script setup>
import { computed, ref, watch } from 'vue';

import { BookHeart, Camera, Cloud, CloudMoon, CloudRain, MapPin, MoonStar, Star, X } from '@lucide/vue';

import VoiceNote from './VoiceNote.vue';

const props = defineProps({
  t: { type: Object, required: true },
  index: { type: Number, required: true },
  active: Boolean,
});
defineEmits(['listening']);
const base = import.meta.env.BASE_URL;
const panel = ref('');
const firstPanel = ['note', 'forecast', 'outtake'];
const label = computed(() => {
  if (panel.value === 'outtake') return props.t.retake;
  return panel.value ? props.t.close : props.t.actions[props.index];
});
function interact() {
  if (panel.value === 'outtake') panel.value = 'frame';
  else panel.value = panel.value ? '' : firstPanel[props.index];
}

const tools = [BookHeart, CloudMoon, Camera];
const forecast = [CloudRain, Cloud, MoonStar];
watch(
  () => props.index,
  () => {
    panel.value = '';
  },
);
</script>

<template>
  <div class="illustration" :class="`act-${index}`" @keydown.esc="panel = ''">
    <Transition name="dissolve">
      <div :key="index" class="scene" :class="`s${index}`" aria-hidden="true">
        <template v-if="index === 1">
          <i
            v-for="n in 24"
            :key="n"
            class="rain"
            :style="{
              left: `${(n * 23.8) % 100}%`,
              animationDelay: `${-n * 0.63}s`,
              animationDuration: `${1 + (n % 4) * 0.32}s`,
            }"
          ></i>
        </template>
        <template v-if="index === 2">
          <i class="comet"></i>
          <span class="finder"></span>
        </template>
      </div>
    </Transition>
    <VoiceNote v-if="index === 3" :t="t" :active="active" @listening="$emit('listening', $event)" />
    <template v-else>
      <div aria-live="polite" aria-atomic="true">
        <div v-if="panel" class="reveal" :key="panel">
          <span v-if="panel === 'note'" class="note">
            <b><Star fill="#ffcf58" :size="22" />{{ t.note[0] }}</b>
            <span>{{ t.note[1] }}</span>
            <span>{{ t.note[2] }}</span>
          </span>
          <span v-else-if="panel === 'forecast'" class="forecast">
            <b><MapPin :size="16" />{{ t.coast }}</b>
            <span v-for="(icon, i) in forecast" :key="i">
              {{ [18, 21, 23][i] }}:00 <component :is="icon" :size="26" />{{ t.weather[i] }}
            </span>
          </span>

          <span v-else class="snapshot">
            <span v-if="panel === 'outtake'" class="photobomb" aria-hidden="true">
              <svg viewBox="0 0 70 80" fill="none"><use href="#little-flame" /></svg>
            </span>
            <img v-else :src="`${base}postcard.webp`" alt="" />
            {{ panel === 'outtake' ? t.outtake : t.frame }}
          </span>
        </div>
      </div>
      <button class="inspect" :aria-expanded="!!panel" @click="interact">
        <span class="prompt">
          <component :is="panel && panel !== 'outtake' ? X : tools[index]" :size="19" />
          {{ label }}
        </span>
      </button>
    </template>
  </div>
</template>
