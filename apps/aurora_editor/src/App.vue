<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue';

import { KunSplitPane } from '@kungal/ui-vue';
import {
  ArrowLeft,
  ArrowRight,
  Braces,
  FolderOpen,
  GitFork,
  Puzzle,
  Redo2,
  RefreshCw,
  RotateCcw,
  Undo2,
  Workflow,
} from '@lucide/vue';

import Dock from './Dock.vue';
import Explorer from './Explorer.vue';
import Inspector from './Inspector.vue';
import PluginView from './PluginView.vue';
import Preview from './Preview.vue';
import Relations from './Relations.vue';
import ResourceCanvas from './ResourceCanvas.vue';
import { useWorkspace } from './workspace';

const w = useWorkspace();
const tabs = [
  { key: 'canvas', label: '装配画布', icon: Workflow },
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
const confirmation = ref<HTMLDialogElement>();
const pending = ref<string>();
function replace(key?: string) {
  if (w.changes.length > 0) {
    pending.value = key;
    confirmation.value?.showModal();
  } else discard(key);
}
function discard(key?: string) {
  confirmation.value?.close();
  if (key) void w.load(key);
  else w.reset();
}
function shortcut(e: KeyboardEvent) {
  if (document.querySelector('dialog[open]')) return;
  if (!(e.ctrlKey || e.metaKey) || e.isComposing || (e.target as HTMLElement).closest('input,textarea,select')) return;
  const key = e.key.toLowerCase();
  if (key === 'z' || key === 'y') {
    e.preventDefault();
    w.step(key === 'z' && !e.shiftKey);
  }
}
function guard(e: BeforeUnloadEvent) {
  if (w.changes.length > 0) e.preventDefault();
}
onMounted(() => {
  window.addEventListener('keydown', shortcut);
  window.addEventListener('beforeunload', guard);
  void w.load();
});
onUnmounted(() => {
  window.removeEventListener('keydown', shortcut);
  window.removeEventListener('beforeunload', guard);
});
</script>
<template>
  <header>
    <img src="./aurora.svg" width="28" alt="" />
    <strong>Aurora Editor</strong>
    <div class="project" :title="w.snapshot?.root"><FolderOpen />{{ w.snapshot?.root.split(/[\\/]/u).at(-1) }}</div>
    <div class="actions">
      <button aria-label="撤销" title="撤销 Ctrl+Z" :disabled="!w.canUndo" @click="w.step(true)"><Undo2 /></button>
      <button aria-label="重做" title="重做 Ctrl+Y" :disabled="!w.canRedo" @click="w.step(false)"><Redo2 /></button>
      <button title="重置草稿" aria-label="重置草稿" :disabled="!w.canUndo && !w.canRedo" @click="replace()">
        <RotateCcw />
      </button>
      <button class="draft-count" @click="w.dock = 'changes'">
        {{ w.changes.length ? `草稿 · ${w.changes.length} 项修改` : '装配草稿' }}
      </button>
      <Preview />
    </div>
    <select
      aria-label="装配文件"
      :title="w.files[w.file]"
      :value="w.file"
      :disabled="w.loading"
      @change="
        replace(($event.target as HTMLSelectElement).value);
        ($event.target as HTMLSelectElement).value = w.file;
      "
    >
      <option value="catalog">仅浏览插件库</option>
      <option v-for="(path, key) in w.files" :key="key" :value="key">{{ labels[key] ?? path }}</option>
    </select>
    <button aria-label="刷新" title="刷新" :disabled="w.loading" @click="replace(w.file)"><RefreshCw /></button>
  </header>
  <dialog ref="confirmation" class="preview discard" aria-label="放弃装配草稿">
    <h2>放弃当前草稿？</h2>
    <p>有 {{ w.changes.length }} 项改动。继续后将清空这些改动和撤销记录。</p>
    <div class="tools-row">
      <button @click="confirmation?.close()">继续编辑</button
      ><button class="preview-button" @click="discard(pending)">放弃草稿</button>
    </div>
  </dialog>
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
                :disabled="(t.key === 'graph' && !canGraph) || (t.key === 'canvas' && !w.focus)"
                :class="{ active: w.current.tab === t.key }"
                @click="w.tab(t.key)"
              >
                <component :is="t.icon" />{{ t.label }}
              </button>
            </div>
            <div ref="scroller" class="scroll document" @scroll="w.current.scroll = scroller?.scrollTop ?? 0">
              <p v-if="w.loading" class="placeholder">正在读取发行目录…</p>
              <p v-else-if="!w.plugin" class="placeholder">无法加载目录，请检查下方诊断并刷新。</p>
              <ResourceCanvas v-else-if="w.current.tab === 'canvas'" :key="w.canvasKey" />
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
