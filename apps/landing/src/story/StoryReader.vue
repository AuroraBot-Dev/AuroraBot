<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue';

import { AlarmClock, ArrowDown, CloudRain, LaptopMinimal, MailOpen, MoonStar, Plus, Sun, Sunrise } from '@lucide/vue';

import { times } from '../content/copy';
import Conversation from './Conversation.vue';
import Forecast from './Forecast.vue';
import NightPhone from './NightPhone.vue';
import Scene from './Scene.vue';

const props = defineProps({ t: { type: Object, required: true }, reading: Boolean });
defineEmits(['listening']);
const phases = [Sunrise, CloudRain, MoonStar, Sun];
const handoffs = [LaptopMinimal, AlarmClock, Sunrise];
const compact = matchMedia('(max-width: 800px), (max-height: 500px)');
const inline = ref(compact.matches);
const reduce = matchMedia('(prefers-reduced-motion: reduce)');
const reduced = ref(reduce.matches);
const prose = ref();
let header;
const position = ref(0);
const chapter = computed(() => Math.round(position.value));
const forecast = ref(0);
const visible = ref(!document.hidden);
const choice = ref(null);
const awake = ref(false);
const live = computed(() => choice.value === 1 || awake.value);
const route = computed(() => [props.t.offline, props.t.alarm, live.value ? props.t.together : props.t.later]);

function choose(value) {
  choice.value = value;
  awake.value = false;
}

// 以每幕正文的中心为锚点。画框里的插画在两幕之间随滚动上下移动，滚回时沿原路退回。
function update() {
  const focus = (innerHeight + header.offsetHeight) / 2;
  const centers = [...prose.value.children].map((article) => {
    const { top, height } = article.firstElementChild.getBoundingClientRect();
    return top + height / 2;
  });
  const next = centers.findIndex((center) => center > focus);
  if (next === -1) position.value = centers.length - 1;
  else if (next === 0) position.value = 0;
  else position.value = next - 1 + (focus - centers[next - 1]) / (centers[next] - centers[next - 1]);

  const tool = prose.value.querySelector('.forecast').getBoundingClientRect();
  // 查询结果进入视口时，逐小时读到深夜。短屏也能看完最后一格。
  const progress = (innerHeight * 0.72 - tool.top) / (innerHeight * 0.41);
  forecast.value = reduced.value ? 1 : Math.min(1, Math.max(0, progress));
}

const strip = computed(() => {
  if (reduced.value) return chapter.value;
  const index = Math.floor(position.value);
  const fraction = Math.min(1, Math.max(0, (position.value - index - 0.21) / 0.58));
  return index + fraction * fraction * (3 - 2 * fraction);
});

function jump(i) {
  const target = prose.value.children[i]?.firstElementChild ?? document.querySelector('#letter');
  target.scrollIntoView({ block: inline.value || i === times.length ? 'start' : 'center' });
}

function layout() {
  inline.value = compact.matches;
  reduced.value = reduce.matches;
  update();
}
function visibility() {
  visible.value = !document.hidden;
}

const resize = new ResizeObserver(update);
onMounted(() => {
  header = document.querySelector('header');
  reduce.addEventListener('change', layout);
  compact.addEventListener('change', layout);
  document.addEventListener('visibilitychange', visibility);
  window.addEventListener('scroll', update, { passive: true });
  window.addEventListener('resize', update);
  resize.observe(prose.value);
  update();
});
onUnmounted(() => {
  reduce.removeEventListener('change', layout);
  compact.removeEventListener('change', layout);
  document.removeEventListener('visibilitychange', visibility);
  window.removeEventListener('scroll', update);
  window.removeEventListener('resize', update);
  resize.disconnect();
});
</script>

<template>
  <div class="story" :class="{ inline }">
    <div v-if="!inline" class="stage">
      <div class="still">
        <div class="illustration">
          <div class="strip" :style="{ transform: `translateY(${-100 * strip}%)` }">
            <Scene v-for="(_, i) in times" :key="i" :index="i" :active="reading && chapter === i" />
          </div>
        </div>
        <div class="times" role="group" :aria-label="t.tale">
          <button
            v-for="(time, i) in times"
            :key="time"
            @click="jump(i)"
            :aria-current="i === chapter ? 'step' : null"
            :aria-label="`${time} ${t.chapters[i].title}`"
          >
            <component :is="phases[i]" :size="17" />{{ time }}
          </button>
          <i :style="{ '--position': position / (times.length - 1) }"></i>
        </div>
      </div>
    </div>
    <div class="prose" ref="prose">
      <article v-for="(part, i) in t.chapters" :key="i">
        <div class="scene-copy">
          <div class="kicker">
            <component :is="phases[i]" :size="17" />{{ i === 3 ? t.nextDay : '' }} {{ times[i] }}<i></i
            >{{ part.source }}
          </div>
          <h2>{{ part.title }}</h2>
          <div v-if="inline" class="illustration">
            <Scene :index="i" :active="reading && chapter === i" />
          </div>
          <p v-if="i">{{ (live && part.liveLine) || part.line }}</p>
          <Conversation v-if="i === 0" :t="t" :choice="choice" @choose="choose" />
          <Forecast v-else-if="i === 1" :t="t" :progress="forecast" />
          <NightPhone v-else-if="i === 2" v-model:awake="awake" :t="t" :choice="choice" />
          <Conversation
            v-else
            :t="t"
            morning
            :live="live"
            :active="reading && visible && chapter === i"
            @listening="$emit('listening', $event)"
          />
          <div class="chapter-tools">
            <details>
              <summary><Plus :size="16" />{{ t.how }} · {{ part.skill }}</summary>
              <p>{{ part.detail }}</p>
            </details>
            <button class="next" @click="jump(i + 1)">
              <template v-if="i === 3">{{ t.open }}<MailOpen :size="17" /></template>
              <template v-else>{{ t.next }}<ArrowDown :size="16" /></template>
            </button>
          </div>
        </div>
        <div v-if="i < 3" class="handoff">
          <div class="trail">
            <svg viewBox="0 0 72 80"><use href="#little-flame" /></svg>
          </div>
          <component :is="handoffs[i]" :size="18" />{{ route[i] }}
        </div>
      </article>
    </div>
  </div>
</template>
