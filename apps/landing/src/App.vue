<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watchEffect } from 'vue';

import { KunButton } from '@kungal/ui-vue';
import {
  Album,
  BookOpen,
  BookOpenText,
  Check,
  ChevronDown,
  CloudRain,
  Download,
  Languages,
  Menu,
  Minimize,
  MoonStar,
  Orbit,
  Pause,
  Play,
  Plus,
  RotateCw,
  Scan,
  Sun,
  Sunrise,
  X,
  ZoomIn,
} from '@lucide/vue';

import { atmosphere } from './atmosphere';
import { docs, repo, texts, times } from './copy';
import { landscape } from './meadow';

const base = import.meta.env.BASE_URL;
const active = ref(0);
const drawer = ref('');
const locale = ref('zh');
const music = ref(false);
const photo = ref(false);
const scrolled = ref(false);
const t = computed(() => texts[locale.value]);
const languages = { zh: '简体中文', en: 'English', ja: '日本語' };
const icons = [Sunrise, CloudRain, MoonStar, Sun];
const navs = ['#home', '#story', '#aurore', docs];
const book = ref();
const gallery = ref();
const girl = ref();
const meadow = ref();
const profile = ref();
const sky = ref();
const spirit = ref();
const stage = ref();
const stars = ref();
const chapter = ref(0);
const flipped = ref(false);
const reply = ref(-1);
const face = ref(0);
const night = ref(false);
const meteors = ref([]);
const guided = ref(true);
let cooldown = 0;
let serial = 0;
let stop;
let stopSky;
const page = ref();
const specks = Array.from({ length: 45 }, (_, i) => ({
  left: `${(i * 79.73 + 11) % 100}%`,
  top: `${(i * 47.34 + 7) % 85}%`,
  animationDelay: `${-i * 0.72}s`,
}));
function toggle(s) {
  drawer.value = drawer.value === s ? '' : s;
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
  const atProfile =
    profile.value.getBoundingClientRect().top <= center ||
    scrollY + innerHeight >= document.documentElement.scrollHeight - 3;
  const inStory = book.value.getBoundingClientRect().top <= center;
  active.value = atProfile ? 2 : Number(inStory);
  const pages = book.value.querySelectorAll('article');
  let current = 0;
  pages.forEach((p, i) => {
    if (p.getBoundingClientRect().top < center) current = i;
  });
  chapter.value = current;
}
function jump(i) {
  const page = book.value.querySelectorAll('article')[i];
  page.scrollIntoView({ block: 'center' });
}
function shoot(x, y, delay = 0) {
  meteors.value = [...meteors.value.slice(-16), { id: ++serial, x, y, delay }];
}
function shower() {
  if (performance.now() < cooldown) return;
  cooldown = performance.now() + 500;
  night.value = !night.value;
  guided.value = false;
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
function reveal() {
  photo.value = !photo.value;
  if (photo.value) guided.value = false;
}
onMounted(() => {
  stopSky = atmosphere(page.value, book.value);
  stop = landscape(stage.value, meadow.value, sky.value, girl.value, spirit.value, stars.value);
  window.addEventListener('keydown', onKeydown);
  window.addEventListener('scroll', position, { passive: true });
  window.addEventListener('resize', position);
  position();
  if (location.hash && navs.slice(0, 3).includes(location.hash))
    nextTick(() => document.querySelector(location.hash).scrollIntoView({ behavior: 'instant' }));
});
onUnmounted(() => {
  stop?.();
  stopSky?.();
  window.removeEventListener('keydown', onKeydown);
  window.removeEventListener('scroll', position);
  window.removeEventListener('resize', position);
});
watchEffect(() => {
  document.documentElement.lang = locale.value === 'zh' ? 'zh-CN' : locale.value;
  document.title = `AuroraBot · ${t.value.tale}`;
});
const failed = ref(false);
const track = ref();
const song = 'Erik Satie · Gymnopédie No. 1';
async function audio() {
  const player = track.value;
  if (!player.paused) {
    player.pause();
    return;
  }
  if (failed.value) {
    player.load();
    failed.value = false;
  }
  player.volume = 0.65;
  try {
    await player.play();
  } catch (error) {
    if (error.name !== 'AbortError') failed.value = true;
  }
}
</script>
<template>
  <div ref="page" class="page" :class="[locale, { photo }]" @click="drawer = ''">
    <audio
      ref="track"
      :src="`${base}gymnopedie.mp3`"
      loop
      preload="none"
      @playing="music = true"
      @pause="music = false"
      @error="
        music = false;
        failed = true;
      "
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
    <div class="atmosphere" aria-hidden="true">
      <div class="afterglow"></div>
      <div class="sky-grain">
        <i v-for="(s, i) in specks" :key="i" :style="s"></i>
        <svg class="arc" viewBox="0 0 560 220" fill="none">
          <defs>
            <g id="little-flame">
              <path
                d="M42 72C19 74 12 56 16 43c.4 7 5 8 7 8-9-14 2-21-10-37C32 26 29 30 36 34c6 4 7-4 5-10 25 16 29 45 1 48Z"
                fill="#65ffe8"
              />
              <path d="M38 69C24 68 23 57 27 50c4-7 10-8 8-14 19 10 24 32 3 33Z" fill="#eaffff" />
              <g fill="#298db7" class="eyes">
                <ellipse cx="38" cy="55" rx="1.65" ry="3" />
                <ellipse cx="48" cy="54" rx="1.5" ry="2.8" />
              </g>
              <path d="M14 47C4 38 9 30 3 22m49 7q8 4 11 15" stroke="#88fffa" stroke-width="2" stroke-linecap="round" />
            </g>
          </defs>
          <path class="orbit" d="M12 202 Q182 12 520 54" pathLength="1" />
          <g
            v-for="i in 8"
            :key="i"
            :transform="`translate(${12 + (340 * (i - 1)) / 8 + 168 * ((i - 1) / 8) ** 2} ${
              202 - (380 * (i - 1)) / 8 + 232 * ((i - 1) / 8) ** 2
            })`"
          >
            <path
              class="orbit-star"
              d="M0 -5 Q.5 -.5 5 0 Q.5 .5 0 5 Q-.5 .5 -5 0 Q-.5 -.5 0 -5"
              fill="white"
              :style="{ '--index': i - 1 }"
            />
          </g>
          <g transform="translate(494 23) scale(.74)"><use class="ninth" href="#little-flame" /></g>
        </svg>
      </div>
    </div>
    <main>
      <section ref="stage" id="home" class="hero" :class="[{ night }]" @click="skyTap">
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
        <img class="girl" ref="girl" alt="" draggable="false" :src="`${base}aurore.webp?v=4`" fetchpriority="high" />
        <canvas class="meadow" ref="meadow" aria-hidden="true"></canvas>
        <div class="ember" ref="spirit">
          <button :title="t.wish" :aria-label="t.wish" :aria-pressed="night" @click="shower">
            <svg viewBox="0 0 70 80" fill="none" aria-hidden="true"><use href="#little-flame" /></svg>
          </button>
          <small v-if="guided && !photo">{{ t.hint }}</small>
        </div>
        <div class="intro" :inert="photo">
          <div class="kicker"><span class="spark"></span>Open Source Agent Framework</div>
          <h1>{{ t.title[0] }}<em>Bot</em>{{ t.title[1] }}<br />{{ t.title[2] }}</h1>
          <p>
            {{ t.desc[0] }}<br /><span>{{ t.desc[1] }}</span>
          </p>
          <div class="ctas">
            <KunButton class="btn primary" href="#story"><Orbit :size="20" />{{ t.enter }}</KunButton>
            <KunButton class="btn secondary" :href="docs" target="_blank"><BookOpen :size="19" />{{ t.doc }}</KunButton>
          </div>
        </div>

        <div class="utilities">
          <button class="sound" @click="audio" :aria-pressed="music" :aria-label="t.music" :title="song" :inert="photo">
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
          <a class="scroll" href="#story" :inert="photo">SCROLL<span></span></a>
          <button
            class="scenery"
            @click="reveal"
            :aria-pressed="photo"
            :title="photo ? t.back : t.view"
            :aria-label="photo ? t.back : t.view"
          >
            <Minimize v-if="photo" /><Scan v-else />
          </button>
        </div>
      </section>

      <section id="story" ref="book" class="story">
        <div class="stage">
          <div class="still">
            <div class="images" aria-hidden="true">
              <div v-for="(_, i) in times" :key="i" class="scene" :class="[`s${i}`, { present: chapter >= i }]"></div>
            </div>
            <div class="times">
              <button
                v-for="(time, i) in times"
                :key="time"
                @click="jump(i)"
                :aria-current="i === chapter ? 'step' : null"
              >
                <component :is="icons[i]" :size="17" />{{ time }}
              </button>
            </div>
          </div>
        </div>
        <div class="prose">
          <article v-for="(part, i) in t.chapters" :key="i">
            <div class="scene-copy">
              <div class="kicker">
                <span class="spark"></span>{{ t.tale }}<i></i>{{ i === 3 ? t.nextDay : '' }} {{ times[i] }}
              </div>
              <h2>{{ part[0] }}</h2>
              <div class="inline-scene"><div class="scene" :class="[`s${i}`]" aria-hidden="true"></div></div>
              <p>{{ part[1] }}</p>
              <p>{{ part[2] }}</p>
              <blockquote>{{ part[3] }}</blockquote>
              <details>
                <summary><Plus :size="17" />{{ t.how }} · {{ part[4] }}</summary>
                <p>{{ part[5] }}</p>
              </details>
            </div>
          </article>
        </div>
      </section>
      <section id="letter" class="letter">
        <div class="letter-inner">
          <div class="paper">
            <button
              class="postcard"
              :class="{ flipped }"
              :aria-label="flipped ? t.again : t.flip"
              @click="flipped = !flipped"
            >
              <span class="side front"
                ><img :src="`${base}postcard.webp`" loading="lazy" alt="" /><span
                  >23:17 &nbsp; · &nbsp; Aurore<span class="spark"></span></span
              ></span>
              <span class="side reverse"
                ><span>{{ t.sign }}</span
                ><b>{{ t.wishText }}</b
                ><em>Aurore</em></span
              >
            </button>
            <div class="card-tools">
              <button @click="flipped = !flipped"><RotateCw :size="16" />{{ flipped ? t.again : t.flip }}</button
              ><a :href="`${base}postcard.webp`" download="Aurore-2317.webp"><Download :size="16" />{{ t.save }}</a>
            </div>
          </div>
          <div class="letter-copy">
            <div class="kicker"><span class="spark"></span>Postscript</div>
            <h2>{{ t.letter }}</h2>
            <p>{{ t.letterLead }}</p>
            <div v-if="reply < 0" class="choices">
              <h3>{{ t.reply }}</h3>
              <button
                v-for="(item, i) in t.replies"
                :key="i"
                @click="
                  reply = i;
                  flipped = true;
                "
              >
                {{ item }}
              </button>
              <small>{{ t.small }}</small>
            </div>
            <div class="answer" v-else aria-live="polite">
              <small>{{ t.replies[reply] }}</small>
              <p><b>Aurore</b>{{ t.answers[reply] }}</p>
              <button @click="reply = -1"><RotateCw :size="15" />{{ t.reset }}</button>
            </div>
          </div>
        </div>
      </section>
      <section id="aurore" ref="profile">
        <div class="gallery">
          <div class="profile">
            <div class="kicker"><span class="spark"></span>Character Design</div>
            <h2>Aurore</h2>
            <h3>{{ t.profile }}</h3>
            <p>{{ t.bio }}</p>
            <p>{{ t.bio2 }}</p>
            <a class="booklink" :href="`${base}Aurore.pdf?v=5`" download="Aurore.pdf"
              ><Album :size="19" />{{ t.pdf }}</a
            >
          </div>
          <div class="expression" role="group" :aria-label="t.art">
            <div class="portraits">
              <button class="portrait" @click="gallery.showModal()" :aria-label="t.zoom">
                <span :class="`face face-${face}`" :key="face"></span>
              </button>
              <div class="mood" aria-live="polite">
                <span>{{ t.faces[face] }}</span>
                <blockquote :key="face">{{ t.lines[face] }}</blockquote>
              </div>
            </div>
            <div class="thumbnails">
              <button
                v-for="(m, i) in t.faces"
                :key="m"
                :aria-pressed="i === face"
                @click="face = i"
                :aria-label="m"
                :title="m"
              >
                <span :class="`face face-${i}`"></span>
              </button>
            </div>
            <button class="zoom" @click="gallery.showModal()"><ZoomIn :size="18" />{{ t.full }}</button>
          </div>
        </div>
        <dialog ref="gallery" @click.self="gallery.close()" :aria-label="t.art">
          <div class="dialog-inner">
            <button class="exit" @click="gallery.close()" :aria-label="t.close"><X /></button>
            <img :src="`${base}faces.webp`" :alt="t.art" />
            <a :href="`${base}faces.webp`" download><Download :size="18" />{{ t.art }}</a>
          </div>
        </dialog>
      </section>
      <section class="ending">
        <div class="spark"></div>
        <h2>{{ t.outro }}</h2>
        <p>{{ t.outtext }}</p>
        <div class="ctas">
          <KunButton :href="docs" target="_blank" class="btn primary"><BookOpenText :size="19" />{{ t.doc }}</KunButton
          ><a href="#story" class="btn secondary"><RotateCw :size="18" />{{ t.againStory }}</a>
        </div>
      </section>
    </main>

    <footer>
      <a class="brand" href="#home"><img :src="`${base}logo.svg`" alt="" />AuroraBot</a>
      <a href="https://commons.wikimedia.org/wiki/File:Gymnopedie_No._1..ogg" target="_blank" rel="noopener"
        >♫ {{ song }} · CC0</a
      >
      <a :href="`${repo}/blob/main/LICENSE`" title="AuroraBot" target="_blank" rel="noopener">Apache 2.0</a>
      <a :href="`${base}licenses.txt`" target="_blank" rel="noopener">{{ t.credits }}</a>
      <a :href="`${repo}/`" target="_blank" rel="noopener">GitHub</a>
      <a :href="`${repo}/blob/main/.github/CONTRIBUTING.md`" target="_blank" rel="noopener">{{ t.contribute }}</a>
      <a :href="`${repo}/tree/nightly/apps/landing`" target="_blank" rel="noopener">{{ t.code }}</a>
    </footer>
  </div>
</template>
