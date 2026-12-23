<script setup>
import { onMounted, onUnmounted, ref } from 'vue';

import { KunButton } from '@kungal/ui-vue';
import { ArrowRight, MailOpen, Minimize, Pause, Play, Scan } from '@lucide/vue';

import { specks } from '../layout/stars';
import { landscape } from './meadow';

defineProps({ t: { type: Object, required: true }, music: Boolean, song: { type: String, required: true } });
defineEmits(['audio']);
const photo = defineModel('photo', { type: Boolean });
const base = import.meta.env.BASE_URL;
const girl = ref();
const meadow = ref();
const sky = ref();
const spirit = ref();
const stage = ref();
const stars = ref();
const night = ref(false);
const meteors = ref([]);
let cooldown = 0;
let serial = 0;
let stop;

function shoot(x, y, delay = 0) {
  meteors.value = [...meteors.value.slice(-16), { id: ++serial, x, y, delay }];
}

function shower() {
  if (performance.now() < cooldown) return;
  cooldown = performance.now() + 500;
  night.value = !night.value;

  for (let i = 0; i < 10; i++) shoot(12 + Math.random() * 81, 16 + Math.random() * 43, i * 0.28);
}

function skyTap(e) {
  if (!photo.value || e.target.closest('button,a')) return;
  const b = stage.value.getBoundingClientRect();
  shoot(((e.clientX - b.left) / b.width) * 100, ((e.clientY - b.top) / b.height) * 100);
}

function endStar(id) {
  meteors.value = meteors.value.filter((m) => m.id !== id);
}

onMounted(() => {
  stop = landscape(stage.value, meadow.value, sky.value, girl.value, spirit.value, stars.value);
});
onUnmounted(() => stop?.());
</script>

<template>
  <section ref="stage" id="home" class="hero" :class="{ night }" @click="skyTap">
    <div class="sky" ref="sky"><img :src="`${base}sky.webp?v=2`" alt="" fetchpriority="high" /></div>
    <div class="dust" ref="stars" aria-hidden="true">
      <i v-for="(s, i) in specks" :key="i" :style="s"></i>
      <b class="streak periodic"></b>
      <b
        class="streak falling"
        v-for="m in meteors"
        :key="`meteor${m.id}`"
        :style="{ left: `${m.x}%`, top: `${m.y}%`, animationDelay: `${m.delay}s` }"
        @animationend="endStar(m.id)"
      ></b>
    </div>
    <img class="girl" ref="girl" alt="" draggable="false" :src="`${base}aurore.webp?v=6`" fetchpriority="high" />
    <canvas class="meadow" ref="meadow" aria-hidden="true"></canvas>
    <div class="ember" ref="spirit">
      <button :title="t.wish" :aria-label="t.wish" :aria-pressed="night" @click="shower">
        <svg viewBox="0 0 70 80" fill="none" aria-hidden="true"><use href="#little-flame" /></svg>
      </button>
    </div>
    <div class="intro" :inert="photo">
      <div class="kicker"><span class="spark"></span>{{ t.desc }}</div>

      <h1>
        {{ t.title[0] }}<em>Bot</em>{{ t.title[1] }}<br /><span
          >{{ t.title[2]
          }}<svg class="stardust" viewBox="0 0 120 52" fill="none" aria-hidden="true">
            <path
              d="M3 46Q41 28 87 36M44 46Q66 39 79 41"
              stroke="currentColor"
              stroke-linecap="round"
              stroke-width="3.5"
            />
            <path
              d="M92 5q5 14 21 15-14 4-14 21-5-14-21-15Q92 21 92 5M111 30q2 7 9 7-6 2-7 10-2-7-9-7 7-3 7-10"
              fill="currentColor"
            /></svg
        ></span>
      </h1>
      <div class="ctas">
        <KunButton class="btn primary" href="#story">
          <MailOpen :size="20" />{{ t.enter }}<ArrowRight :size="18" />
        </KunButton>
      </div>
    </div>
    <div class="utilities">
      <button
        class="sound"
        @click="$emit('audio')"
        :aria-pressed="music"
        :aria-label="t.music"
        :title="song"
        :inert="photo"
      >
        <span class="play"
          ><Pause v-if="music" :size="14" fill="currentColor" /><Play v-else :size="14" fill="currentColor"
        /></span>
        <span class="wave"
          ><i
            v-for="(h, i) in [4, 8, 14, 6, 10, 20, 12, 6, 16, 24, 12, 18, 9, 4, 12, 18, 10, 5, 13, 8, 4]"
            :style="{ height: `${h}px`, animationDelay: `${-i * 0.35}s` }"
            :key="i"
          ></i
        ></span>
      </button>
      <button
        class="scenery"
        @click="photo = !photo"
        :aria-pressed="photo"
        :title="photo ? t.back : t.view"
        :aria-label="photo ? t.back : t.view"
      >
        <Minimize v-if="photo" /><Scan v-else />
      </button>
    </div>
  </section>
</template>
