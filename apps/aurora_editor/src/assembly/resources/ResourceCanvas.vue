<script setup lang="ts">
import type { Connection, Edge, EdgeChangeset, Node } from '@xyflow/vue';

import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue';

import { Maximize, Minus, Plus, Unplug } from '@lucide/vue';
import { Background, MarkerType, setupVueFlow, VueFlow } from '@xyflow/vue';

import { inputs } from '../../shared/draft';
import { useWorkspace } from '../../shared/workspace';
import { usePositions } from '../layout';
import ResourceNode from './ResourceNode.vue';

const w = useWorkspace();
const flow = setupVueFlow();
const layout = usePositions('resources');
const nodes = ref<Node[]>([]);
const selected = ref('');
const links = computed(() =>
  w.index.groups.flatMap(({ kind, from, targets }) => {
    if (kind !== 'resource' || !from || !w.index.instances.get(from.name)?.exports.includes(from.port)) return [];
    return targets.map(({ to }) => ({ from, to }));
  }),
);
const edges = computed<Edge[]>(() => {
  const visible = new Set(nodes.value.map((node) => node.id));
  return links.value
    .filter(({ from, to }) => visible.has(from.name) && visible.has(to.name))
    .map(({ from, to }) => {
      const id = encodeURIComponent(JSON.stringify([to.name, to.port, to.member]));
      const active = selected.value === id;
      const changed = w.changes.some((c) => c.kind === 'bind' && c.name === to.name && c.role === to.port);
      const normal = changed ? '#0b9b77' : 'var(--edge)';
      const color = active ? '#e58933' : normal;
      return {
        id,
        selected: active,
        source: from.name,
        target: to.name,
        sourceHandle: from.port,
        targetHandle: to.member === undefined ? to.port : `map:${to.port}`,
        data: { member: to.member },
        style: { stroke: color, strokeWidth: active ? 3 : 2 },
        markerEnd: { type: MarkerType.ArrowClosed, color },
        interactionWidth: 22,
      };
    });
});
const active = computed(() => edges.value.find((edge) => edge.id === selected.value));

function selectEdge(changes: EdgeChangeset<Edge>) {
  selected.value = changes.getByType('select').find((change) => change.selected)?.id ?? '';
}
function connect(c: Connection) {
  if (!c.sourceHandle || !c.targetHandle) return;
  w.edit({ kind: 'bind', name: c.target, role: c.targetHandle, value: { instance: c.source, export: c.sourceHandle } });
  w.canvas(c.target, false);
  w.dock = 'changes';
  selected.value = '';
}
function detach() {
  const e = active.value;
  if (!e?.targetHandle || e.data?.member !== undefined) return;
  w.edit({ kind: 'bind', name: e.target, role: e.targetHandle, value: null });
  selected.value = '';
  w.dock = w.problems.length > 0 ? 'problems' : 'changes';
}
function remove(event: KeyboardEvent) {
  if (
    !w.ports &&
    !document.querySelector('dialog[open]') &&
    event.key === 'Delete' &&
    active.value &&
    !(event.target as HTMLElement).closest('input,select,textarea')
  )
    detach();
}
function fit() {
  void flow.fitView({ padding: '32px', maxZoom: 1.15 });
}

// 局部视图同时给出同名导出候选，连线只取实际绑定。
function arrange() {
  const focus = w.index.instances.get(w.focus);
  if (!focus) return;
  const names = new Set([w.focus]);
  const candidates = new Set<string>();
  for (const { from, to } of links.value) {
    if (from.name === w.focus) names.add(to.name);
    if (to.name === w.focus) names.add(from.name);
  }
  for (const [id, spec] of w.index.instances) {
    if (!w.all && id !== w.focus && spec.exports.some((role) => inputs(focus).includes(role))) {
      candidates.add(id);
      names.add(id);
    }
    if (w.all) names.add(id);
  }
  const remaining = new Set(names);
  const columns: string[][] = [];
  while (remaining.size > 0) {
    const free = [...remaining].filter(
      (id) =>
        !(id === w.focus && [...candidates].some((other) => remaining.has(other))) &&
        !links.value.some(({ from, to }) => to.name === id && remaining.has(from.name)),
    );
    if (free.length === 0) free.push(...[...remaining].slice(0, 1));
    const rank = (id: string) =>
      inputs(focus).findIndex((role) =>
        links.value.some(({ from, to }) => from.name === id && to.name === w.focus && to.port === role),
      );
    columns.push(free.toSorted((a, b) => rank(a) - rank(b)));
    for (const id of free) remaining.delete(id);
  }
  const height = (id: string) => {
    const spec = w.index.instances.get(id);
    return spec
      ? Math.max(1, inputs(spec).length + (spec.contract.resource_maps?.length ?? 0), spec.exports.length) * 29 + 118
      : 0;
  };
  nodes.value = columns.flatMap((col, i) => {
    let y = -col.reduce((sum, id) => sum + height(id), 0) / 2;
    // 跨过一列的连线从上方经过，避免被居中的候选卡片盖住。
    if (
      !w.all &&
      col.length === 1 &&
      links.value.some(
        ({ from, to }) =>
          columns.slice(0, i).some((ids) => ids.includes(from.name)) &&
          columns.slice(i + 1).some((ids) => ids.includes(to.name)),
      )
    )
      y = 108;
    return col.map((id) => {
      const node = {
        id,
        type: 'instance',
        data: {},
        position: layout.position(id, w.addedAt.get(id) ?? { x: i * 306, y }),
      };
      y += height(id);
      return node;
    });
  });
  selected.value = '';
  void nextTick(() => requestAnimationFrame(fit));
}
watch([() => w.focus, () => w.all], arrange, { immediate: true });
watch(
  () => w.index,
  () => {
    const visible = nodes.value.filter((n) => w.index.instances.has(n.id));
    const seen = new Set(visible.map((n) => n.id));
    for (const id of w.index.instances.keys()) {
      if (seen.has(id)) continue;
      const pos = w.addedAt.get(id);
      if (pos) visible.push({ id, type: 'instance', data: {}, position: layout.position(id, pos) });
      else if (w.all || w.current.instance === id) {
        arrange();
        return;
      }
    }
    if (
      !w.all &&
      links.value.some(({ from, to }) => to.name === w.current.instance && !visible.some((n) => n.id === from.name))
    ) {
      if (w.focus === w.current.instance) arrange();
      else w.focus = w.current.instance;
      return;
    }
    nodes.value = visible;
    selected.value = '';
  },
);
function resetLayout() {
  layout.reset(nodes.value);
  for (const node of nodes.value) w.addedAt.delete(node.id);
  arrange();
}
function drop(event: DragEvent) {
  w.dragging = '';
  const asset = event.dataTransfer?.getData('application/aurora-component');
  if (!asset) return;
  const [plugin, component] = asset.split('/');
  if (!plugin || !component) return;
  const { x, y } = flow.screenToFlowPosition({ x: event.clientX, y: event.clientY });
  w.add(plugin, component, { x: x - 105, y: y - 28 });
}
onMounted(() => window.addEventListener('keydown', remove));
onUnmounted(() => window.removeEventListener('keydown', remove));
</script>
<template>
  <div class="board" :inert="w.ports" :class="{ covered: w.ports }">
    <div class="board-tools">
      <button
        :class="{ active: !w.all }"
        @click="
          w.all = false;
          w.focus = w.current.instance;
          arrange();
        "
      >
        局部
      </button>
      <button :class="{ active: w.all }" @click="w.all = true">全部 {{ w.index.instances.size }}</button>
      <span></span>
      <button @click="resetLayout" title="清除可见节点的手动位置并重新排列">自动排列</button>
      <button aria-label="缩小" @click="flow.zoomOut()"><Minus /></button>
      <button aria-label="放大" @click="flow.zoomIn()"><Plus /></button>
      <button aria-label="适应画布" @click="fit"><Maximize /></button>
    </div>
    <div class="stage" :class="{ dropping: !!w.dragging }" @dragover.prevent @drop.prevent="drop">
      <div v-if="w.dragging" class="drop-hint">松开创建 {{ w.dragging }}</div>
      <VueFlow
        v-model:nodes="nodes"
        :edges="edges"
        :delete-key-code="null"
        :min-zoom="0.12"
        :max-zoom="2"
        :edges-reconnectable="false"
        :fit-view-options="{ padding: '32px', maxZoom: 1.15 }"
        fit-view
        @nodes-change="layout.remember"
        @connect="connect"
        @edges-change="selectEdge"
        @pane-click="selected = ''"
        @node-click="
          selected = '';
          w.canvas($event.node.id, false);
        "
      >
        <Background :gap="18" color="var(--dot)" bg-color="var(--canvas)" />
        <template #node-instance="{ id }"><ResourceNode :name="id" /></template>
      </VueFlow>
      <div v-if="active" class="wire-actions">
        {{ active.source }}.{{ active.sourceHandle }} → {{ active.target }}.{{ active.targetHandle }}
        <button v-if="active.data?.member === undefined" @click="detach"><Unplug />断开</button>
        <span v-else>映射只读</span>
      </div>
    </div>
    <div class="legend">
      <i></i> 导出 <i></i> 输入 <i></i> 缺少必需输入 <span>从右侧导出拖到左侧输入 · 选线后 Delete 断开</span>
    </div>
  </div>
</template>
