<script setup>
defineProps({ index: { type: Number, required: true }, active: Boolean });
</script>

<template>
  <div class="scene" aria-hidden="true" :class="[`s${index}`, { resting: !active }]">
    <template v-if="index === 0">
      <i class="steam" v-for="i in 3" :key="i" :style="{ animationDelay: `${-i * 1.2}s` }"></i>
      <i
        v-for="i in 15"
        :key="`sun${i}`"
        class="mote"
        :style="{ left: `${(i * 23) % 52}%`, top: `${(i * 17) % 67}%`, animationDelay: `${-i * 0.7}s` }"
      ></i>
    </template>
    <template v-else-if="index === 1">
      <i
        v-for="i in 22"
        :key="i"
        class="rain"
        :style="{
          left: `${62 + ((i * 17) % 38)}%`,
          animationDelay: `${-i * 0.63}s`,
          animationDuration: `${1 + (i % 4) * 0.32}s`,
        }"
      ></i>
      <i class="drop"></i><i class="drop race"></i>
    </template>
    <i v-else-if="index === 2" class="water"></i>
    <template v-else>
      <i class="sunbeam"></i>
      <i class="spark glint"></i>
    </template>
  </div>
</template>
