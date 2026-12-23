<script setup lang="ts">
import { useId } from 'vue';
defineProps<{ night: boolean }>();
const fir = useId();
const trees: [number, number, number][] = [
  [-2, 25, 2],
  [7, 32, 1.5],
  [16, 38, 1],
  [23, 36, 1.3],
  [31, 41, 0.8],
  [39, 43, 0.7],
  [44, 45, 0.5],
  [52, 46, 0.6],
  [105, 44, 0.9],
  [111, 41, 1.1],
  [118, 36, 1.4],
  [127, 26, 2],
];
const distant: [number, number, number][] = Array.from({ length: 42 }, (_, index) => [
  index * 3,
  Math.round(33 + Math.sin(index / 6) * 4 + index * 0.1),
  0.2 + ((index * 11) % 7) / 20,
]);
</script>
<template>
  <svg viewBox="0 0 128 66" shape-rendering="crispEdges" aria-hidden="true" class="scene" :class="{ night }">
    <defs>
      <path :id="fir" d="M0 0h1v2h1v2h1v1H2v1h1v1h1v1H3v1h1v1h1v1H1v2H0v-2h-4v-1h1V9h1V8h-1V7h1V6h1V5h-1V4h1V2h1z" />
    </defs>
    <g class="daylight">
      <path fill="#f6b94d" d="M84 11h5v1h2v2h1v5h-1v2h-2v1h-5v-1h-2v-2h-1v-5h1v-2h2z" />
      <path fill="var(--haze)" d="M10 18h9v-2h5v-2h8v2h5v1h5v2H10zM74 18h7v-1h5v2H74zM99 11h7v-1h6V9h4v2h6v1H99z" />
      <path fill="var(--wood)" d="M52 12h2v1h2v-1h2v1h-2v1h-2v-1h-2zM62 8h2v1h1V8h2v1h-2v1h-1V9h-2z" />
    </g>
    <g class="moonlight">
      <path fill="#fff1c5" d="M86 9h1v2h-1v4h1v2h2v1h4v-1h2v1h-1v2h-2v1h-2v1h-5v-1h-2v-1h-1v-2h-1v-5h1v-2h2v-1h2z" />
      <path fill="#d8dffb" d="M82 17h1v2h2v1h5v1h-5v-1h-2v-1h-1z" />
      <path
        fill="#a7bfe9"
        d="M6 11h1v1H6zM21 20h1v1h-1zM30 5h1v1h-1zM46 13h1v1h-1zM54 7h1v1h-1zM67 17h1v1h-1zM76 6h1v1h-1zM99 13h1v1h-1zM114 6h1v1h-1zM122 15h1v1h-1z"
      />
      <path
        fill="#f8eccd"
        d="M19 9h1v1h1v1h-1v1h-1v-1h-1v-1h1zM59 15h1v1h1v1h-1v1h-1v-1h-1v-1h1zM105 7h1v1h1v1h-1v1h-1V9h-1V8h1z"
      />
    </g>
    <path
      fill="var(--far)"
      d="M0 19h7v3h6v2h8v2h10v3h9v-2h4v-2h5v-2h6v-2h5v2h5v2h5v3h9v-2h11v-2h6v-2h4v-2h5v-2h4v-2h5v2h4v2h4v3h6v35H0z"
    />
    <path fill="var(--ridge)" d="M0 24h8v2h7v2h10v2h6v2h8v2h13v2h11v2h12v-2h8v-2h6v-2h7v-2h9v-2h8v-2h6v-2h10v38H0z" />
    <g fill="var(--wood)">
      <use
        v-for="([left, top, size], index) in distant"
        :key="index"
        :href="`#${fir}`"
        :transform="`translate(${left} ${top}) scale(${size})`"
      />
      <path d="M0 36h15v3h11v3h20v2h10v2h22v-2h15v-2h16v-3h20v28H0z" />
    </g>
    <path fill="var(--far)" d="M40 46h54v2H78v2H68v2h11v1H53v-2h6v-2H40z" />
    <path class="moonlight" fill="#a5b9ee" d="M77 46h9v1h-9zM70 48h6v1h-6zM65 50h4v1h-4zM69 52h7v1h-7z" />
    <g fill="var(--pine)">
      <use
        v-for="([left, top, size], index) in trees"
        :key="index"
        :href="`#${fir}`"
        :transform="`translate(${left} ${top}) scale(${size})`"
      />
      <path d="M0 45h5v2h9v2h10v1h10v2h11v1h9v1h22v-1h13v-2h7v-2h9v-1h10v-3h13v22H0z" />
    </g>
    <path fill="var(--side)" d="M0 51h8v1h8v2h16v2h16v1h16v-1h18v-1h17v-2h13v-2h16v16H0z" />
  </svg>
</template>
<style scoped>
.scene {
  --haze: #e4e9f2;
  --far: #d5e0f6;
  --ridge: #b3c8ed;
  --wood: #829edf;
  --pine: #496cb8;

  display: block;
  flex: none;
  width: 100%;
  pointer-events: none;
}

.scene.night {
  --haze: #2a2e3a;
  --far: #2c3856;
  --ridge: #374977;
  --wood: #425e99;
  --pine: #213051;
}

.scene.preview {
  --side: var(--pine);
}

.scene.preview:not(.night) {
  --haze: #e0e8fc;
}

.scene.preview.night {
  --far: #394872;
  --ridge: #475a91;
  --wood: #5878bb;
  --pine: #2a3d65;
}

.daylight,
.moonlight {
  transition:
    opacity 0.24s,
    transform 0.36s ease-out;
}

.scene:not(.night) .moonlight,
.night .daylight {
  opacity: 0;
  transform: translateY(6px);
}

.scene.night .moonlight,
.scene:not(.night) .daylight {
  transition-delay: 0.08s;
}
</style>
