<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';

import { KunSplitPane } from '@kungal/ui-vue';
import { ArrowLeft, ArrowRight, Braces, FolderOpen, GitFork, LockKeyhole, Puzzle, RefreshCw } from '@lucide/vue';

import Dock from './Dock.vue';
import Explorer from './Explorer.vue';
import Inspector from './Inspector.vue';
import PluginView from './PluginView.vue';
import Relations from './Relations.vue';
import { useWorkspace } from './workspace';

const w = useWorkspace();
const tabs = [
  { key: 'plugin', label: '插件说明', icon: Puzzle },
  { key: 'graph', label: '装配关系', icon: GitFork },
  { key: 'manifest', label: '清单', icon: Braces },
] as const;
const labels: Record<string, string> = {
  default: '正式预设 · default.toml',
  simple: '基础对话 · simple.toml',
  onboarding: '安装助手 · assembly.toml',
  custom: '自选装配',
};
const canGraph = computed(() => w.instance || w.instances.some(([, spec]) => spec.component === w.current.component));
const scroller = ref<HTMLElement>();
watch(
  () => w.current,
  () => {
    if (scroller.value) scroller.value.scrollTop = w.current.scroll;
  },
  { flush: 'post' },
);
onMounted(() => w.load());
</script>
<template>
  <header>
    <img src="./aurora.svg" width="28" alt="" />
    <strong>Aurora Editor</strong>
    <div class="project" :title="w.snapshot?.root"><FolderOpen />{{ w.snapshot?.root.split(/[\\/]/u).at(-1) }}</div>
    <span class="readonly"><LockKeyhole />静态只读</span>
    <select
      aria-label="装配文件"
      :title="w.files[w.file]"
      :value="w.file"
      :disabled="w.loading"
      @change="w.load(($event.target as HTMLSelectElement).value)"
    >
      <option value="catalog">仅浏览插件库</option>
      <option v-for="(path, key) in w.files" :key="key" :value="key">{{ labels[key] ?? path }}</option>
    </select>
    <button aria-label="刷新" title="刷新" :disabled="w.loading" @click="w.load()"><RefreshCw /></button>
  </header>
  <KunSplitPane
    class="work-area"
    :size="236"
    :min-size="176"
    :max-size="350"
    :stack-below="false"
    aria-label="插件库宽度"
  >
    <template #start><Explorer /></template>
    <template #end>
      <KunSplitPane
        class="work-area"
        primary="end"
        :size="310"
        :min-size="232"
        :max-size="460"
        :stack-below="false"
        aria-label="检查器宽度"
      >
        <template #start>
          <main class="column">
            <div class="tabs">
              <button aria-label="后退" title="后退" :disabled="!w.past.length" @click="w.move(true)">
                <ArrowLeft />
              </button>
              <button aria-label="前进" title="前进" :disabled="!w.future.length" @click="w.move(false)">
                <ArrowRight />
              </button>
              <button
                v-for="t in tabs"
                :key="t.key"
                :disabled="t.key === 'graph' && !canGraph"
                :class="{ active: w.current.tab === t.key }"
                @click="w.tab(t.key)"
              >
                <component :is="t.icon" />{{ t.label }}
              </button>
            </div>
            <div ref="scroller" class="scroll document" @scroll="w.current.scroll = scroller?.scrollTop ?? 0">
              <p v-if="w.loading" class="placeholder">正在读取发行目录…</p>
              <p v-else-if="!w.plugin" class="placeholder">无法加载目录，请检查下方诊断并刷新。</p>
              <PluginView v-else-if="w.current.tab === 'plugin'" />
              <Relations v-else-if="w.current.tab === 'graph'" />
              <pre v-else>{{ JSON.stringify(w.plugin.manifest, null, 2) }}</pre>
            </div>
          </main>
        </template>
        <template #end><Inspector /></template>
      </KunSplitPane>
    </template>
  </KunSplitPane>
  <Dock />
</template>
