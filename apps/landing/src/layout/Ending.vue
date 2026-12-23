<script setup>
import { ref } from 'vue';

import { KunButton } from '@kungal/ui-vue';
import { BookOpenText, Info, RotateCw, X } from '@lucide/vue';

import { docs, repo } from '../content/copy';

defineProps({ t: { type: Object, required: true }, song: { type: String, required: true } });
const credits = ref();
const base = import.meta.env.BASE_URL;
</script>

<template>
  <section class="ending">
    <svg class="farewell" viewBox="0 0 70 80" aria-hidden="true" fill="none"><use href="#little-flame" /></svg>
    <h2>{{ t.outro }}</h2>

    <div class="ctas">
      <KunButton :href="docs" target="_blank" class="btn primary"><BookOpenText :size="19" />{{ t.doc }}</KunButton
      ><a href="#story" class="reread"><RotateCw :size="18" />{{ t.againStory }}</a>
    </div>
  </section>
  <footer>
    <a class="brand" href="#home" aria-label="AuroraBot"><img :src="`${base}logo.svg`" alt="" />AuroraBot</a>

    <a :href="`${repo}/tree/nightly/apps/landing`" target="_blank" rel="noopener">{{ t.code }}</a>
    <button @click="credits.showModal()">{{ t.more }}<Info :size="16" /></button>
    <dialog ref="credits" @click.self="credits.close()" :aria-label="t.more">
      <div class="credit-links">
        <button class="exit" @click="credits.close()" :aria-label="t.close"><X /></button>
        <h3>{{ t.more }}</h3>
        <a href="https://commons.wikimedia.org/wiki/File:Gymnopedie_No._1..ogg" target="_blank" rel="noopener"
          >♫ {{ song }} · CC0</a
        >
        <a :href="`${repo}/blob/main/LICENSE`" title="AuroraBot" target="_blank" rel="noopener">Apache 2.0</a>
        <a :href="`${base}licenses.txt`" target="_blank" rel="noopener">{{ t.credits }}</a>
        <a :href="`${repo}/`" target="_blank" rel="noopener">GitHub</a>
        <a :href="`${repo}/blob/main/.github/CONTRIBUTING.md`" target="_blank" rel="noopener">{{ t.contribute }}</a>
      </div>
    </dialog>
  </footer>
</template>
