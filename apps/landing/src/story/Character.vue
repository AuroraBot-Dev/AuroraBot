<script setup>
import { ref } from 'vue';

import { Album, Download, X, ZoomIn } from '@lucide/vue';

defineProps({ t: { type: Object, required: true } });
const base = import.meta.env.BASE_URL;
const gallery = ref();
const face = ref(0);
</script>

<template>
  <section id="aurore">
    <div class="gallery">
      <div class="profile">
        <h2>Aurore</h2>
        <h3>{{ t.profile }}</h3>
        <p>{{ t.bio }}</p>

        <a class="booklink" :href="`${base}Aurore.pdf?v=8`" download="Aurore.pdf"><Album :size="19" />{{ t.pdf }}</a>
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
</template>
