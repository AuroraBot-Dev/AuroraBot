<script setup>
import { computed, ref } from 'vue';

import { ChevronRight, CornerDownLeft, Laptop, RotateCcw, Send, Smartphone } from '@lucide/vue';

import VoiceNote from './VoiceNote.vue';

const props = defineProps({
  t: { type: Object, required: true },
  morning: Boolean,
  choice: { type: Number, default: null },
  active: Boolean,
  live: Boolean,
});
defineEmits(['choose', 'listening']);
const base = import.meta.env.BASE_URL;
const asked = ref(false);
const part = computed(() => props.t.chapters[props.morning ? 3 : 0]);
const speech = computed(() => {
  if (props.morning) return props.live ? part.value.live : part.value.say;
  if (props.choice === null) return part.value.say;
  return props.choice ? part.value.wake : part.value.after;
});
</script>

<template>
  <div class="device conversation" :class="morning ? 'panel-chat' : 'terminal'">
    <div class="device-top">
      <Smartphone v-if="morning" :size="16" /><Laptop v-else :size="17" />
      {{ morning ? 'Aurora Panel' : 'Aurora TUI' }}
      <span class="presence">Aurore</span>
    </div>
    <div v-if="!morning" class="prompt-line">
      <ChevronRight :size="18" />{{ choice === null ? part.line : t.prompts[choice] }}
    </div>
    <div class="bot-line" aria-live="polite">
      <span class="face" :class="morning ? 'face-2' : 'face-0'"></span>
      <blockquote :key="speech">{{ speech }}</blockquote>
    </div>
    <template v-if="morning">
      <div class="delivery">
        <a href="#letter" :aria-label="t.open"><img :src="`${base}postcard.webp`" alt="" /></a>
        <VoiceNote :t="t" :active="active" @listening="$emit('listening', $event)" />
      </div>
      <button v-if="!asked" class="message" @click="asked = true">{{ t.ask }}<Send :size="16" /></button>
      <div v-else class="follow-up" aria-live="polite">
        <span>{{ t.ask }}</span>
        <div class="bot-line">
          <span class="face face-4"></span>
          <blockquote>{{ t.answer }}</blockquote>
        </div>
      </div>
    </template>
    <div v-else-if="choice === null" class="replies">
      <button v-for="(reply, i) in t.prompts" :key="i" @click="$emit('choose', i)">
        {{ reply }}<CornerDownLeft :size="15" />
      </button>
    </div>
    <button v-else class="rechoose" @click="$emit('choose', null)"><RotateCcw :size="14" />{{ t.reset }}</button>
  </div>
</template>
