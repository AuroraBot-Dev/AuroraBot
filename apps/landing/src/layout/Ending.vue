<script setup>
import { ref } from 'vue';

import {
  ArrowUp,
  ArrowUpRight,
  BookOpenText,
  CodeXml,
  FileText,
  HeartHandshake,
  Info,
  Music,
  Scale,
  X,
} from '@lucide/vue';

import { docs, repo } from '../content/copy';

defineProps({ t: { type: Object, required: true }, song: { type: String, required: true } });
const credits = ref();
const base = import.meta.env.BASE_URL;
</script>

<template>
  <div class="closing">
    <section class="ending">
      <svg class="farewell" viewBox="0 0 70 80" aria-hidden="true" fill="none"><use href="#little-flame" /></svg>
      <h2>{{ t.outro }}</h2>
    </section>
    <footer>
      <a class="brand" href="#home" aria-label="AuroraBot"><img :src="`${base}logo.svg`" alt="" />AuroraBot</a>
      <div class="footer-actions">
        <a :href="docs" target="_blank" rel="noopener" :aria-label="t.doc" :title="t.doc">
          <BookOpenText :size="21" />
        </a>
        <a href="#home" :aria-label="t.top" :title="t.top"><ArrowUp :size="21" /></a>
        <button class="about" :aria-label="t.more" :title="t.more" aria-haspopup="dialog" @click="credits.showModal()">
          <Info :size="21" />
        </button>
      </div>
      <dialog class="credits" ref="credits" @click.self="credits.close()" aria-labelledby="credits-heading">
        <button class="exit" @click="credits.close()" :aria-label="t.close"><X :size="20" /></button>
        <h3 id="credits-heading"><img :src="`${base}logo.svg`" alt="" />{{ t.more }}</h3>
        <div class="credit-links">
          <a :href="repo" target="_blank" rel="noopener"
            ><img :src="`${base}github.svg`" alt="" />GitHub<ArrowUpRight
          /></a>
          <a :href="`${repo}/tree/nightly/apps/landing`" target="_blank" rel="noopener"
            ><CodeXml />{{ t.code }}<ArrowUpRight
          /></a>
          <a :href="`${repo}/blob/main/.github/CONTRIBUTING.md`" target="_blank" rel="noopener"
            ><HeartHandshake />{{ t.contribute }}<ArrowUpRight
          /></a>
          <a :href="`${repo}/blob/main/LICENSE`" target="_blank" rel="noopener"><Scale />Apache 2.0<ArrowUpRight /></a>
          <a :href="`${base}licenses.txt`" target="_blank" rel="noopener"
            ><FileText />{{ t.credits }}<ArrowUpRight
          /></a>
          <a
            class="recording"
            href="https://commons.wikimedia.org/wiki/File:Gymnopedie_No._1..ogg"
            target="_blank"
            rel="noopener"
            ><Music />{{ song }} · CC0<ArrowUpRight
          /></a>
        </div>
      </dialog>
    </footer>
  </div>
</template>
