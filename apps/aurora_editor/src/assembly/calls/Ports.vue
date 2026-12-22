<script setup lang="ts">
import type { Connection, Edge, Node } from '@xyflow/vue';

import type { Endpoint } from '../../shared/plan';
import type { Frame } from './Rehearsal.vue';

import { computed, nextTick, ref, watch, watchEffect } from 'vue';

import { ArrowLeft, Cpu, Maximize, Minus, Plus } from '@lucide/vue';
import { Background, MarkerType, setupVueFlow, VueFlow } from '@xyflow/vue';

import { serialSlot } from '../../shared/plan';
import PlugPicker from '../../shared/PlugPicker.vue';
import { useWorkspace } from '../../shared/workspace';
import { usePositions } from '../layout';
import { arrangeCalls, callGraph, coreId, toolSlot } from './callGraph';
import CallNode from './CallNode.vue';

const w = useWorkspace();
const flow = setupVueFlow();
const layout = usePositions('calls');
const owners = computed(() => [...w.index.instances].filter(([, spec]) => spec.slots.length > 0));
const ids = computed(() => (w.source ? w.index.instances.get(w.source)?.slots : w.snapshot?.lifecycle) ?? []);
const active = ref('');
const graph = computed(() => callGraph(w.index.groups, w.index.instances, w.source, ids.value, active.value));
const root = computed(() => graph.value.cards.get(w.source ?? coreId));
const nodes = ref<Node[]>([]);
const results = ref(new Map<string, Frame[]>());
const picker = ref<{ index?: number; initial?: Endpoint; owner: string; slotId: string }>();
function count(id: string) {
  const targets = root.value?.slots.find((s) => s.id === id)?.targets ?? [];
  const first = targets[0]?.to.name;
  if (!w.source && first && targets.length === 1) {
    const slot = serialSlot(w.index.instances.get(first));
    if (slot) return w.callsFor(first, slot).length;
  }
  return targets.length;
}
const edges = ref<Edge[]>([]);
function connect(c: Connection) {
  if (!c.sourceHandle || !c.targetHandle || c.sourceHandle === toolSlot || c.targetHandle === 'pending') return;
  const owner = c.source === coreId ? c.target : c.source;
  picker.value = { owner, slotId: c.sourceHandle, initial: { instance: c.target, id: c.targetHandle } };
}
function editEdge(edge: Edge) {
  const owner = edge.data?.owner;
  const slotId = edge.sourceHandle;
  if (typeof owner !== 'string' || !slotId || slotId === toolSlot) return;
  const index = w
    .callsFor(owner, slotId)
    .findIndex((c) => c.plug.instance === edge.target && c.plug.id === edge.targetHandle);
  if (index !== -1) picker.value = { owner, slotId, index };
}
const fitOptions = { padding: '22px', maxZoom: 1.15 } as const;
function fit() {
  void flow.fitView(fitOptions);
}
function arrange() {
  const positions = arrangeCalls(graph.value.cards);
  nodes.value = [...positions].map(([id, pos]) => ({ id, type: 'call', position: layout.position(id, pos), data: {} }));
  void nextTick(() => flow.updateNodeInternals([...positions.keys()]));
}
function reset() {
  layout.reset(nodes.value);
  arrange();
  void nextTick(fit);
}
function focus(id: string) {
  if (active.value !== id) results.value.clear();
  active.value = id;
  void nextTick(() => requestAnimationFrame(fit));
}
watch(
  () => w.portRequest,
  () => {
    results.value.clear();
    const first = w.source ? '' : ids.value.find((id) => id.endsWith('/start'));
    focus(w.portRequest.slot || first || '');
  },
  { immediate: true },
);
watch(graph, arrange, { immediate: true });
watch(
  () => w.changes,
  () => results.value.clear(),
);
watchEffect(() => {
  edges.value = graph.value.links.map(({ source, slot, target }) => {
    const { name, port } = target.to;
    const frames = results.value.get(source);
    const frame = frames?.find((f) => f.parent_execution_id !== null && f.instance_id === name);
    const changed = w.changes.some((c) => c.kind === 'calls' && c.name === target.owner && c.role === slot);
    let color = changed ? 'var(--teal)' : 'var(--edge)';
    if (frames?.length) color = 'var(--hint)';
    if (frame) color = frame.status === 'failed' ? 'var(--danger)' : 'var(--teal)';
    return {
      id: encodeURIComponent(JSON.stringify([source, slot, target.owner, name, port])),
      source,
      sourceHandle: slot,
      target: name,
      targetHandle: port,
      data: { owner: target.owner },
      interactionWidth: 18,
      style: {
        stroke: color,
        strokeWidth: frame ? 3 : 2,
        strokeDasharray: frames?.length && !frame ? '5 5' : undefined,
      },
      markerEnd: { type: MarkerType.ArrowClosed, color },
    };
  });
});

function selectOwner(event: Event) {
  const name = (event.target as HTMLSelectElement).value;
  w.showPorts(name || null);
  if (name) w.canvas(name);
}
</script>
<template>
  <div class="board port-board" :inert="!w.ports" :class="{ covered: !w.ports }">
    <div class="board-tools">
      <Cpu />
      <select aria-label="插槽来源" :value="w.source ?? ''" @change="selectOwner">
        <option value="">core · 生命周期</option>
        <option v-for="[name] in owners" :key="name" :value="name">{{ name }}</option>
      </select>
      <button v-if="w.source" @click="w.showPorts()"><ArrowLeft />生命周期</button>
      <span></span>
      <button @click="reset" title="清除可见节点的手动位置并重新排列">自动排列</button>
      <button @click="flow.zoomOut()" aria-label="缩小"><Minus /></button>
      <button @click="flow.zoomIn()" aria-label="放大"><Plus /></button>
      <button @click="fit" aria-label="适应画布"><Maximize /></button>
    </div>
    <div class="phase-nav">
      <button :aria-current="!active" @click="focus('')">全部</button>
      <button v-for="id in ids" :key="id" :aria-current="active === id" :title="id" @click="focus(id)">
        {{ id.split('/').at(-1) }} <small>{{ count(id) }}</small>
      </button>
    </div>
    <div class="stage">
      <VueFlow
        v-model:nodes="nodes"
        v-model:edges="edges"
        :delete-key-code="null"
        :min-zoom="0.08"
        :max-zoom="2"
        :edges-reconnectable="false"
        :fit-view-options="fitOptions"
        fit-view
        @nodes-change="layout.remember"
        @connect="connect"
        @edge-click="editEdge($event.edge)"
        @node-click="$event.node.id !== coreId && w.canvas($event.node.id)"
      >
        <Background :gap="18" color="var(--dot)" bg-color="var(--canvas)" />
        <template #node-call="{ id }">
          <CallNode
            v-if="graph.cards.get(id)"
            :card="graph.cards.get(id)!"
            :frames="results.get(id) ?? []"
            @focus="focus"
            @result="results.set(id, $event)"
          />
        </template>
      </VueFlow>
    </div>
    <div class="legend">拖动标题布局 · 从右侧插槽连到左侧插头 · 点线改接 · 拖动手柄排序</div>
    <Teleport to="body"><PlugPicker v-if="picker" v-bind="picker" @close="picker = undefined" /></Teleport>
  </div>
</template>
<style src="./calls.css"></style>
