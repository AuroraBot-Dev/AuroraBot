<script setup>
import { ref } from 'vue';

import { Download, RotateCw } from '@lucide/vue';

defineProps({ t: { type: Object, required: true } });
const base = import.meta.env.BASE_URL;
const flipped = ref(false);
const reply = ref(-1);
</script>

<template>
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
</template>
