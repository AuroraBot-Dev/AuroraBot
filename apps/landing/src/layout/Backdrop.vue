<script setup>
import { specks } from './stars';
</script>

<template>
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
</template>
