<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watchEffect } from 'vue';

import { Check, ChevronDown, Languages, Menu, Pause, Play, X } from '@lucide/vue';

import { docs, repo, texts } from './content/copy';
import Hero from './home/Hero.vue';
import { atmosphere } from './layout/atmosphere';
import Backdrop from './layout/Backdrop.vue';
import Ending from './layout/Ending.vue';
import { useAudio } from './layout/useAudio';
import Character from './story/Character.vue';
import Postcard from './story/Postcard.vue';
import StoryReader from './story/StoryReader.vue';

const base = import.meta.env.BASE_URL;
const active = ref(0);
const drawer = ref('');
const locale = ref('zh');
const { player: track, playing: music, failed, toggle: audio, onError } = useAudio();
const listening = ref(false);
const song = 'Erik Satie · Gymnopédie No. 1';

const photo = ref(false);
const scrolled = ref(false);
const t = computed(() => texts[locale.value]);
const languages = { zh: '简体中文', en: 'English', ja: '日本語' };
const navs = ['#home', '#story', '#aurore', docs];
const book = ref();
const page = ref();
const reading = ref(false);
let stopSky;

function toggle(menu) {
  drawer.value = drawer.value === menu ? '' : menu;
}

function dismiss() {
  drawer.value = '';
  photo.value = false;
}

function onKeydown(e) {
  if (e.key === 'Escape') dismiss();
}

function position() {
  const center = innerHeight * 0.5;
  scrolled.value = scrollY > 60;
  if (scrolled.value) dismiss();

  const { top, bottom } = book.value.getBoundingClientRect();
  reading.value = top <= center && bottom > center;
  active.value = document.querySelector('#aurore').getBoundingClientRect().top <= center ? 2 : Number(top <= center);
}

onMounted(() => {
  stopSky = atmosphere(page.value, book.value);

  window.addEventListener('keydown', onKeydown);
  window.addEventListener('scroll', position, { passive: true });
  window.addEventListener('resize', position);
  position();
  if (location.hash && navs.slice(0, 3).includes(location.hash))
    nextTick(() => document.querySelector(location.hash).scrollIntoView({ behavior: 'instant' }));
});
onUnmounted(() => {
  stopSky?.();
  window.removeEventListener('keydown', onKeydown);
  window.removeEventListener('scroll', position);
  window.removeEventListener('resize', position);
});
watchEffect(() => {
  document.documentElement.lang = locale.value === 'zh' ? 'zh-CN' : locale.value;
  document.title = `AuroraBot · ${t.value.tale}`;
});
</script>

<template>
  <div ref="page" class="page" :class="[locale, { photo }]" @click="drawer = ''">
    <audio
      ref="track"
      :src="`${base}audio/gymnopedie.mp3`"
      :volume="listening ? 0.12 : 0.65"
      loop
      preload="none"
      @playing="music = true"
      @pause="music = false"
      @error="onError"
    ></audio>
    <header :class="{ solid: scrolled }" :inert="photo">
      <a class="brand" href="#home"><img :src="`${base}logo.svg`" alt="" />AuroraBot</a>
      <nav :class="{ open: drawer === 'nav' }">
        <a
          v-for="(url, i) in navs"
          :href="url"
          :key="url"
          :target="i === 3 ? '_blank' : null"
          rel="noopener"
          :aria-current="active === i ? 'location' : null"
          >{{ t.nav[i] }}</a
        >
      </nav>
      <div class="actions">
        <button v-if="active" class="listen" @click="audio" :aria-label="t.music" :aria-pressed="music" :title="song">
          <Pause v-if="music" :size="16" fill="currentColor" /><Play v-else :size="16" fill="currentColor" />
        </button>
        <div class="langs">
          <button
            class="lang"
            :aria-label="t.lang"
            :title="t.lang"
            @click.stop="toggle('lang')"
            :aria-expanded="drawer === 'lang'"
          >
            <Languages :size="21" /><ChevronDown :size="14" />
          </button>
          <div class="popover" v-if="drawer === 'lang'">
            <button v-for="(name, key) in languages" :key="key" @click="locale = key">
              {{ name }}<Check v-if="locale === key" :size="16" />
            </button>
          </div>
        </div>
        <a class="github" :href="repo" aria-label="GitHub" target="_blank" rel="noopener"
          ><img :src="`${base}github.svg`" alt="" /><span>GitHub</span></a
        >
        <button class="menu" @click.stop="toggle('nav')" :aria-label="t.menu" :aria-expanded="drawer === 'nav'">
          <X v-if="drawer === 'nav'" /><Menu v-else />
        </button>
      </div>
    </header>

    <div v-if="failed" class="audio-error" role="status">{{ t.retry }}</div>

    <Backdrop />
    <main>
      <Hero :t="t" v-model:photo="photo" :music="music" :song="song" @audio="audio" />
      <section id="story" ref="book" :aria-label="t.tale">
        <StoryReader :t="t" :reading="reading" @listening="listening = $event" />
      </section>
      <Postcard :t="t" />
      <Character :t="t" />
      <Ending :t="t" :song="song" />
    </main>
  </div>
</template>
