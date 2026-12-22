<script setup lang="ts">
import { computed, ref, watch } from 'vue';

import { ChevronDown, ChevronUp, CircleAlert, CornerDownRight, FileDiff, Terminal, X } from '@lucide/vue';

import { useAgents } from '../agent/store';
import { describe } from '../shared/draft';
import { kinds } from '../shared/plan';
import { useWorkspace } from '../shared/workspace';

const w = useWorkspace();
const agents = useAgents();
const footer = ref<HTMLElement>();
const height = ref(Number(localStorage.getItem('editor.height')) || 182);
const dragging = ref(false);
let start = 0;
const tabs = computed(() => [
  { key: 'changes', title: '改动', count: w.changes.length, icon: FileDiff },
  { key: 'problems', title: '问题', count: w.problems.length, icon: CircleAlert },
  ...(agents.visible ? [] : [{ key: 'references', title: '引用', count: w.references.length, icon: CornerDownRight }]),
  { key: 'output', title: '输出', icon: Terminal },
]);
watch(
  () => agents.visible,
  (active) => {
    if (active && w.dock === 'references') w.dock = 'changes';
  },
);
watch(
  () => w.collapsed,
  (v) => localStorage.setItem('editor.collapsed', String(v)),
);
function resize(value: number) {
  height.value = Math.max(104, Math.min(value, window.innerHeight - 420));
  w.collapsed = false;
}
function startResize(event: PointerEvent) {
  if (event.button !== 0) return;
  (event.currentTarget as HTMLElement).setPointerCapture(event.pointerId);
  dragging.value = true;
  start = event.clientY + (footer.value?.offsetHeight ?? 0);
}
function finish() {
  dragging.value = false;
  localStorage.setItem('editor.height', String(height.value));
}
function nudge(by: number) {
  resize(height.value + by);
  finish();
}
function choose(key: string) {
  if (w.dock === key) w.collapsed = !w.collapsed;
  else w.showDock(key);
}
</script>
<template>
  <footer ref="footer" :style="{ height: w.collapsed ? '36px' : `${height}px` }">
    <div
      class="resize-bar"
      role="separator"
      tabindex="0"
      aria-orientation="horizontal"
      aria-label="调整底栏高度"
      :aria-valuenow="w.collapsed ? 36 : height"
      @pointerdown.prevent="startResize"
      @pointermove="dragging && resize(start - $event.clientY)"
      @lostpointercapture="finish"
      @dblclick="w.collapsed = !w.collapsed"
      @keydown.up.prevent="nudge(24)"
      @keydown.down.prevent="nudge(-24)"
      @keydown.enter.prevent="w.collapsed = !w.collapsed"
    ></div>
    <div class="dock-tabs">
      <button
        v-for="tab in tabs"
        :key="tab.key"
        :class="{ active: !w.collapsed && w.dock === tab.key }"
        @click="choose(tab.key)"
      >
        <component :is="tab.icon" />{{ tab.title
        }}<small v-if="tab.count !== undefined" :class="{ error: tab.key === 'problems' && tab.count > 0 }">{{
          tab.count
        }}</small>
      </button>
      <button
        :aria-label="w.collapsed ? '展开底栏' : '收起底栏'"
        :aria-expanded="!w.collapsed"
        @click="w.collapsed = !w.collapsed"
      >
        <ChevronUp v-if="w.collapsed" /><ChevronDown v-else />
      </button>
    </div>
    <div v-if="!w.collapsed" class="scroll console" aria-live="polite">
      <template v-if="w.dock === 'changes'">
        <p v-if="!w.changes.length">当前草稿没有改动。</p>
        <p v-for="(change, i) in w.changes" :key="i">{{ describe(change) }}</p>
      </template>
      <template v-else-if="w.dock === 'problems'">
        <p v-for="problem in w.problems" :key="problem" class="error">{{ problem }}</p>
        <p v-if="!w.problems.length">没有查询或引用问题</p>
      </template>
      <template v-else-if="w.dock === 'references'">
        <button v-if="w.current.point" class="link" @click="w.go({ point: undefined })">
          {{ w.current.point.name }}.{{ w.current.point.port }} <X />
        </button>
        <div v-for="(g, i) in w.references" :key="i" class="refs">
          <b>{{ kinds[g.kind] }}</b>
          <code v-if="g.address"
            >{{ g.address.scope }} · {{ g.address.key }} {{ JSON.stringify(g.address.location) }}</code
          >
          <button
            v-if="g.from"
            class="link"
            :disabled="!w.index.instances.has(g.from.name)"
            @click="g.from.side === 'slot' ? w.inspect(g.from) : w.locate(g.from.name)"
          >
            {{ g.from.name }}{{ g.from.port ? `.${g.from.port}` : '' }}
          </button>
          <span v-for="({ to, priority }, j) in g.targets" :key="j" class="ref-target">
            <span v-if="g.from">→</span>
            <small v-if="priority !== undefined">优先级 {{ priority }}</small>
            <button class="link" :disabled="!w.index.instances.has(to.name)" @click="w.locate(to.name)">
              {{ to.name }}{{ to.port ? `.${to.port}` : '' }}{{ to.member === undefined ? '' : `[${to.member}]` }}
            </button>
          </span>
        </div>
        <p v-if="!w.references.length">没有关联</p>
      </template>
      <template v-else-if="w.snapshot">
        <p>Python · {{ w.snapshot.python }} · 已安装目录 · {{ w.catalog.size }} 个插件</p>
        <p v-if="w.file !== 'catalog'">
          {{ w.snapshot.files[w.file] }} · {{ w.snapshot.plan ? `${w.index.instances.size} 个实例` : '未加载' }}
        </p>
        <p v-else>从顶部选择装配文件，查看实例绑定与连接。</p>
      </template>
    </div>
  </footer>
</template>
