<script setup lang="ts">
import { onMounted, onUnmounted, ref, watch } from 'vue';

import { KunSplitPane } from '@kungal/ui-vue';
import {
  ArrowLeft,
  ArrowRight,
  FolderOpen,
  GitFork,
  Moon,
  Redo2,
  RefreshCw,
  RotateCcw,
  Sun,
  Undo2,
  Workflow,
} from '@lucide/vue';

import AgentWorkspace from './agent/AgentWorkspace.vue';
import { useAgents } from './agent/store';
import Ports from './assembly/calls/Ports.vue';
import Explorer from './assembly/Explorer.vue';
import Inspector from './assembly/Inspector.vue';
import { usePaneWidth } from './assembly/layout';
import PluginView from './assembly/PluginView.vue';
import ResourceCanvas from './assembly/resources/ResourceCanvas.vue';
import { useWorkspace } from './shared/workspace';
import BotLibrary from './shell/BotLibrary.vue';
import Dock from './shell/Dock.vue';
import Preview from './shell/Preview.vue';

const w = useWorkspace();
const agents = useAgents();
const left = usePaneWidth('left', 236, 176, 350);
const right = usePaneWidth('right', 310, 232, 460);
const labels: Record<string, string> = {
  project: '本地项目 · data/config',
  default: '正式预设 · default.toml',
  simple: '基础对话 · simple.toml',
  onboarding: '安装助手 · assembly.toml',
  custom: '自选装配',
};
const info = ref<HTMLDialogElement>();
watch(
  () => w.detail,
  (name) => {
    if (name) info.value?.showModal();
    else info.value?.close();
  },
  { flush: 'post' },
);
watch(
  () => w.dark,
  (dark) => {
    const theme = dark ? 'dark' : 'light';
    document.documentElement.dataset.theme = theme;
    localStorage.setItem('editor.theme', theme);
  },
  { immediate: true },
);
const confirmation = ref<HTMLDialogElement>();
const pending = ref<string>();
function replace(key?: string) {
  if (w.writing || document.querySelector('dialog[open]')) return;
  if (w.changes.length > 0) {
    pending.value = key;
    confirmation.value?.showModal();
  } else discard(key);
}
function discard(key?: string) {
  confirmation.value?.close();
  if (key === undefined) w.reset();
  else void w.load(key);
}
function shortcut(e: KeyboardEvent) {
  if (!w.file || w.writing || document.querySelector('dialog[open]')) return;
  if (!(e.ctrlKey || e.metaKey) || e.isComposing || (e.target as HTMLElement).closest('input,textarea,select')) return;
  const key = e.key.toLowerCase();
  if (key === 'z' || key === 'y') {
    e.preventDefault();
    w.step(key === 'z' && !e.shiftKey);
  }
}
function guard(e: BeforeUnloadEvent) {
  if (w.writing || w.changes.length > 0) e.preventDefault();
}
onMounted(() => {
  window.addEventListener('keydown', shortcut);
  window.addEventListener('beforeunload', guard);
});
onUnmounted(() => {
  window.removeEventListener('keydown', shortcut);
  window.removeEventListener('beforeunload', guard);
});
</script>
<template>
  <header>
    <img src="./aurora.svg" width="28" alt="" />
    <strong v-if="!w.file">Aurora Editor</strong>
    <button v-else :disabled="w.writing" @click="replace('')"><ArrowLeft />我的 Bots</button>
    <div v-if="w.file.startsWith('bot/')" class="bot-identity" :title="w.snapshot?.bot?.displayName">
      <b>{{ w.snapshot?.bot?.displayName ?? 'Bot' }}</b>
      <code>{{ w.file.slice(4) }}</code>
    </div>
    <div v-else-if="w.file" class="project" :title="w.snapshot?.root"><FolderOpen />开发入口</div>
    <button v-if="w.project && agents.current" class="back-agent" @click="w.project = false">
      <ArrowLeft /><span>返回 {{ agents.current.name }}</span>
    </button>
    <div class="actions">
      <small v-if="w.saved && !w.changes.length" role="status">装配已保存</small>
      <template v-if="w.file && (!agents.visible || w.canUndo || w.canRedo)">
        <button aria-label="撤销" title="撤销 Ctrl+Z" :disabled="!w.canUndo" @click="w.step(true)"><Undo2 /></button>
        <button aria-label="重做" title="重做 Ctrl+Y" :disabled="!w.canRedo" @click="w.step(false)"><Redo2 /></button>
        <button title="重置草稿" aria-label="重置草稿" :disabled="!w.canUndo && !w.canRedo" @click="replace()">
          <RotateCcw />
        </button>
        <button class="draft-count" @click="w.showDock('changes')">
          {{ w.changes.length ? `草稿 · ${w.changes.length} 项修改` : '装配草稿' }}
        </button>
        <Preview :key="w.generation" />
      </template>
    </div>
    <select
      v-if="w.file && !w.file.startsWith('bot/')"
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
    <button v-if="w.file" aria-label="刷新" title="刷新" :disabled="w.loading || w.writing" @click="replace(w.file)">
      <RefreshCw />
    </button>
    <button
      :aria-label="w.dark ? '切换浅色模式' : '切换暗色模式'"
      :title="w.dark ? '切换浅色模式' : '切换暗色模式'"
      @click="w.dark = !w.dark"
    >
      <Sun v-if="w.dark" /><Moon v-else />
    </button>
  </header>
  <dialog ref="info" class="preview plugin-dialog" aria-label="插件说明" @close="w.detail = ''">
    <button class="close-info" @click="info?.close()">关闭</button>
    <PluginView v-if="w.detail" :key="w.detail" />
  </dialog>
  <dialog ref="confirmation" class="preview discard" aria-label="放弃装配草稿">
    <h2>放弃当前草稿？</h2>
    <p>
      {{ w.snapshot?.bot?.displayName ?? labels[w.file] ?? w.file }}
      <code v-if="w.snapshot?.bot">{{ w.snapshot.bot.botId }}</code> 有
      {{ w.changes.length }} 项未保存的装配改动。继续后将清空这些改动和撤销记录。
    </p>
    <div class="tools-row">
      <button @click="confirmation?.close()">继续编辑</button
      ><button class="preview-button" @click="discard(pending)">放弃草稿</button>
    </div>
  </dialog>
  <BotLibrary v-if="!w.file" :labels="labels" />
  <AgentWorkspace v-else-if="agents.visible && agents.current" :key="agents.current.name" :agent="agents.current" />
  <KunSplitPane
    v-else
    class="work-area"
    v-model:size="left"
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
        v-model:size="right"
        :min-size="232"
        :max-size="460"
        :stack-below="false"
        aria-label="检查器宽度"
      >
        <template #start>
          <main class="column">
            <p v-if="w.loading" class="placeholder">正在读取发行目录…</p>
            <p v-else-if="!w.plugin" class="placeholder">无法加载目录，请检查下方诊断并刷新。</p>
            <div v-else-if="!w.focus" class="scroll"><PluginView :key="w.current.plugin" /></div>
            <template v-else>
              <div class="blueprint-tools">
                <button aria-label="后退" title="后退" :disabled="!w.past.length" @click="w.move(true)">
                  <ArrowLeft />
                </button>
                <button aria-label="前进" title="前进" :disabled="!w.future.length" @click="w.move(false)">
                  <ArrowRight />
                </button>
                <b>蓝图</b>
                <div class="layers">
                  <button :aria-pressed="!w.ports" @click="w.ports = false"><Workflow />资源接线</button>
                  <button :aria-pressed="w.ports" @click="w.ports = true"><GitFork />插槽与插头</button>
                </div>
              </div>
              <div class="blueprint">
                <ResourceCanvas :key="w.canvasKey" />
                <Ports />
              </div>
            </template>
          </main>
        </template>
        <template #end><Inspector /></template>
      </KunSplitPane>
    </template>
  </KunSplitPane>
  <Dock v-if="w.file" />
</template>
