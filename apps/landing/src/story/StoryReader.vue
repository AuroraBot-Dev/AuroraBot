<script setup>
import { onMounted, onUnmounted, ref } from 'vue';

import { ArrowDown, CloudRain, MailOpen, MoonStar, Plus, Sun, Sunrise } from '@lucide/vue';

import { times } from '../content/copy';
import Scene from './Scene.vue';

defineProps({ t: { type: Object, required: true }, reading: Boolean });
defineEmits(['listening']);

const icons = [Sunrise, CloudRain, MoonStar, Sun];
const portraits = [0, 1, 3, 2];
const chapter = ref(0);
const prose = ref();
const compact = matchMedia('(max-width: 800px), (max-height: 500px)');
const inline = ref(compact.matches);
function layout() {
  inline.value = compact.matches;
}

function update() {
  const pages = [...prose.value.children];
  chapter.value = Math.max(
    0,
    pages.findLastIndex((el) => el.getBoundingClientRect().top <= innerHeight / 2),
  );
}

function jump(i) {
  const target = prose.value.children[i] ?? document.querySelector('#letter');
  target.scrollIntoView({ block: inline.value ? 'start' : 'center' });
}

const resize = new ResizeObserver(update);
onMounted(() => {
  compact.addEventListener('change', layout);
  window.addEventListener('scroll', update, { passive: true });
  window.addEventListener('resize', update);
  resize.observe(prose.value);
  update();
});
onUnmounted(() => {
  compact.removeEventListener('change', layout);
  window.removeEventListener('scroll', update);
  window.removeEventListener('resize', update);
  resize.disconnect();
});
</script>

<template>
  <div class="story" :class="{ inline }">
    <div v-if="!inline" class="stage">
      <div class="still">
        <Scene :t="t" :index="chapter" :active="reading" @listening="$emit('listening', $event)" />
        <div class="times">
          <button v-for="(time, i) in times" :key="time" @click="jump(i)" :aria-current="i === chapter ? 'step' : null">
            <component :is="icons[i]" :size="18" />{{ time }}
          </button>
        </div>
      </div>
    </div>
    <div class="prose" ref="prose">
      <article v-for="(part, i) in t.chapters" :key="i">
        <div class="scene-copy">
          <div class="kicker">
            <span class="spark"></span>{{ t.tale }}<i></i>{{ i === 3 ? t.nextDay : '' }} {{ times[i] }}
          </div>
          <h2>{{ part[0] }}</h2>
          <Scene
            v-if="inline"
            :index="i"
            :t="t"
            :active="reading && chapter === i"
            @listening="$emit('listening', $event)"
          />
          <p>{{ part[1] }}</p>
          <p>{{ part[2] }}</p>
          <blockquote>
            <span :class="`face face-${portraits[i]}`" aria-hidden="true"></span>
            {{ part[3] }}
          </blockquote>
          <div class="chapter-tools">
            <details>
              <summary><Plus :size="17" />{{ t.how }} · {{ part[4] }}</summary>
              <p>{{ part[5] }}</p>
            </details>
            <button class="next" @click="jump(i + 1)">
              <template v-if="i === 3"><MailOpen :size="17" />{{ t.open }}</template>
              <template v-else>{{ t.next }}<ArrowDown :size="17" /></template>
            </button>
          </div>
        </div>
      </article>
    </div>
  </div>
</template>
