<script setup lang="ts">
import { KunSwitch } from '@kungal/ui-vue';
import { Check, Monitor, Moon, Sun } from '@lucide/vue';

import { usePreferences } from '../../stores/preferences';
import PixelLandscape from '../PixelLandscape.vue';

const prefs = usePreferences();
const themes = [
  ['light', '浅色', Sun],
  ['dark', '深色', Moon],
  ['system', '跟随系统', Monitor],
] as const;
</script>
<template>
  <h3>主题</h3>
  <div class="themes">
    <button
      v-for="[mode, label, icon] in themes"
      :key="mode"
      @click="prefs.theme = mode"
      :aria-pressed="prefs.theme === mode"
    >
      <div class="swatch" :class="[mode]">
        <PixelLandscape :night="mode !== 'light'" />
        <div class="sample">
          <i></i>
          <i></i>
          <i></i>
        </div>
        <span v-if="prefs.theme === mode"><Check :size="13" /></span>
      </div>
      <span>
        <component :is="icon" :size="14" />
        {{ label }}
      </span>
    </button>
  </div>
  <div class="preference-row">
    <span>侧栏像素风景</span>
    <KunSwitch size="sm" aria-label="侧栏像素风景" v-model="prefs.landscape" />
  </div>
  <div class="preference-row">
    <span>状态值自动换行</span>
    <KunSwitch size="sm" aria-label="状态值自动换行" v-model="prefs.wrap" />
  </div>
  <h3 class="subheading">消息输入</h3>
  <div class="preference-row">
    <span>
      初始高度
      <small>输入时会随内容增高。</small>
    </span>
    <div class="choices">
      <button v-for="value in [2, 3, 4]" :key="value" :aria-pressed="prefs.rows === value" @click="prefs.rows = value">
        {{ value }} 行
      </button>
    </div>
  </div>
  <div class="preference-row">
    <span>
      发送快捷键
      <small>{{ prefs.send === 'enter' ? 'Shift + Enter 换行' : 'Enter 换行' }}</small>
    </span>
    <div class="choices">
      <button :aria-pressed="prefs.send === 'enter'" @click="prefs.send = 'enter'">Enter</button>
      <button :aria-pressed="prefs.send === 'modifier'" @click="prefs.send = 'modifier'">Ctrl / ⌘ + Enter</button>
    </div>
  </div>
</template>

<style scoped>
.themes {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 18px;
  margin-bottom: 8px;
}

.themes button {
  color: var(--sub);
}

.themes button > span {
  display: flex;
  gap: 6px;
  align-items: center;
  justify-content: center;
  padding-block: 9px;
  font-size: 13px;
}

.themes [aria-pressed='true'] {
  color: var(--blue);
}

.themes [aria-pressed='true'] .swatch {
  outline: 2px solid var(--blue);
  outline-offset: 2px;
}

.swatch {
  --sample-paper: #fff;
  --sample-ink: #b1bad0;
  --side: #496cb8;
  --haze: #e0e8fc;
  --far: #d5e0f6;
  --ridge: #b3c8ed;
  --wood: #829edf;
  --pine: #496cb8;

  position: relative;
  height: 90px;
  overflow: hidden;
  background: #edf2fd;
  border-radius: 9px;
}

.swatch.dark,
.swatch.system {
  --sample-paper: #343d53;
  --sample-ink: #717e98;
  --haze: #2a2e3a;
  --far: #394872;
  --ridge: #475a91;
  --wood: #5878bb;
  --pine: #2a3d65;
  --side: #2a3d65;

  background: #222a44;
}

.swatch.system {
  --sample-paper: linear-gradient(105deg, white 0 45%, #343d53 46%);

  background: linear-gradient(105deg, #ebeff9 0 49.8%, #222a44 50%);
}

.swatch .scene {
  position: absolute;
  bottom: 0;
}

.sample {
  position: absolute;
  bottom: -12%;
  left: 22%;
  display: grid;
  gap: 6px;
  align-content: start;
  width: 59%;
  height: 80%;
  padding: 8% 7%;
  background: var(--sample-paper);
  border-radius: 7px;
  box-shadow: 0 2px 16px #14336b22;
}

.sample i {
  height: 4px;
  background: var(--sample-ink);
  border-radius: 2px;
  opacity: 0.58;
}

.sample i:first-child {
  width: 42%;
  margin-bottom: 3px;
  background: #698fec;
  opacity: 1;
}

.sample i:last-child {
  width: 72%;
}

.swatch span {
  position: absolute;
  top: 7px;
  right: 7px;
  display: grid;
  place-items: center;
  width: 18px;
  height: 18px;
  color: white;
  background: #496fd1;
  border-radius: 50%;
}

.choices {
  display: flex;
  padding: 3px;
  background: var(--quiet);
  border-radius: 9px;
}

.choices button {
  min-width: 54px;
  padding: 5px 12px;
  font-size: 13px;
  color: var(--sub);
  border-radius: 7px;
}

.choices button[aria-pressed='true'] {
  color: var(--ink);
  background: var(--paper);
  box-shadow:
    0 1px 4px #13243c18,
    0 0 0 1px #2733480a;
}

@media (width < 760px) {
  .themes {
    gap: 10px;
  }

  .swatch {
    height: 65px;
  }

  .choices button {
    min-width: 44px;
    padding: 6px 8px;
    font-size: 12px;
  }
}

@media (max-width: 360px) {
  .preference-row:has(.choices) {
    flex-direction: column;
    align-items: start;
  }
}
</style>
