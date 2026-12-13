<script setup lang="ts">
import type { Edge, Node } from '@xyflow/vue';

import { computed, nextTick, ref, watch } from 'vue';

import { ChevronDown, Cpu, Maximize, Minus, Plus } from '@lucide/vue';
import { Background, Handle, MarkerType, Position, setupVueFlow, VueFlow } from '@xyflow/vue';

import { useWorkspace } from './workspace';

const w = useWorkspace();
const flow = setupVueFlow();
const nodes = ref<Node[]>([]);
const owners = computed(() => [...w.index.instances].filter(([, spec]) => spec.slots.length > 0));
const phases = computed(() => w.snapshot?.lifecycle ?? []);
const rows = computed(() => {
  const lifecycle = w.source === null;
  const ids = lifecycle ? phases.value : (w.index.instances.get(w.source ?? '')?.slots ?? []);
  return ids.map((id, i) => {
    const groups = w.index.groups.filter(
      (g) =>
        (g.kind === 'call' || g.kind === 'collection') &&
        g.from?.port === id &&
        (lifecycle || g.from.name === w.source),
    );
    const attached = groups.flatMap((g) =>
      g.targets.map(({ to, priority }) => ({ to, priority, owner: g.from?.name })),
    );
    const targets = lifecycle ? attached : attached.toSorted((a, b) => (a.priority ?? 0) - (b.priority ?? 0));
    const names = targets.map((t) => t.to.name);
    const summary = names.length > 2 ? `${names.slice(0, 2).join(' · ')}  +${names.length - 2}` : names.join(' · ');
    const title = id.split('/').at(-1);
    return { key: String(i), id, title, targets, summary };
  });
});
const edges = computed<Edge[]>(() =>
  rows.value
    .filter((row) => row.targets.length > 0)
    .map((row) => ({
      id: `wire-${row.key}`,
      source: 'origin',
      sourceHandle: row.key,
      target: row.key,
      selectable: false,
      style: { stroke: w.slot === row.id ? 'var(--teal)' : 'var(--edge)', strokeWidth: 2 },
      markerEnd: { type: MarkerType.ArrowClosed, color: 'var(--edge)' },
    })),
);
const overview = { padding: '24px', maxZoom: 1.15 } as const;
const framing = computed(() => {
  const branch = rows.value.find((row) => row.id === w.slot);
  return branch ? { ...overview, nodes: [{ id: 'origin' }, { id: branch.key }] } : overview;
});
function arrange() {
  const selected = rows.value.findIndex((row) => row.id === w.slot);
  let y = selected === -1 ? -rows.value.length * 45 : -120 - selected * 90;
  nodes.value = [{ id: 'origin', type: 'origin', position: { x: 0, y: -rows.value.length * 21 - 33 }, data: {} }];
  for (const row of rows.value) {
    nodes.value.push({ id: row.key, type: 'branch', position: { x: 316, y }, data: {} });
    y += row.id === w.slot ? 266 : 90;
  }
  void nextTick(() => requestAnimationFrame(() => flow.fitView(framing.value)));
}
watch([rows, () => w.slot], arrange, { immediate: true });
function toggle(id: string) {
  w.slot = w.slot === id ? '' : id;
}
function selectOwner(event: Event) {
  const name = (event.target as HTMLSelectElement).value;
  w.showPorts(name || null);
  if (name) w.canvas(name);
}
</script>
<template>
  <div class="board port-board">
    <div class="board-tools">
      <label>插槽来源</label>
      <select aria-label="插槽来源" :value="w.source ?? ''" @change="selectOwner">
        <option value="">core · 生命周期</option>
        <option v-for="[name] in owners" :key="name" :value="name">{{ name }}</option>
      </select>
      <span></span>
      <button @click="flow.zoomOut()" aria-label="缩小"><Minus /></button>
      <button @click="flow.zoomIn()" aria-label="放大"><Plus /></button>
      <button @click="flow.fitView(overview)" aria-label="适应画布"><Maximize /></button>
    </div>
    <div class="stage">
      <VueFlow
        v-model:nodes="nodes"
        :edges="edges"
        :delete-key-code="null"
        :nodes-connectable="false"
        :elements-selectable="false"
        :min-zoom="0.12"
        :max-zoom="2"
        :fit-view-options="framing"
        fit-view
      >
        <Background :gap="18" color="var(--dot)" bg-color="var(--canvas)" />
        <template #node-origin>
          <div class="resource-card port-root">
            <div class="resource-heading">
              <Cpu />
              <div>
                <b>{{ w.source ?? 'aurora_core' }}</b
                ><span>{{ w.source ? '实例插槽' : '宿主生命周期' }}</span>
              </div>
            </div>
            <button
              v-for="row in rows"
              :key="row.key"
              class="port-row nodrag"
              :title="row.id"
              :class="{ active: row.id === w.slot }"
              @click="toggle(row.id)"
            >
              {{ row.title }} <small>{{ row.targets.length }}</small>
              <Handle :id="row.key" type="source" :position="Position.Right" />
            </button>
          </div>
        </template>
        <template #node-branch="{ id }">
          <div
            v-for="row in rows.filter((r) => r.key === id)"
            :key="row.key"
            class="resource-card branch-card"
            :class="{ chosen: w.slot === row.id }"
          >
            <Handle type="target" :position="Position.Left" />
            <button class="nodrag branch-name" :aria-expanded="w.slot === row.id" @click="toggle(row.id)">
              <b>{{ row.title }}</b>
              <span>{{ row.summary || '未接线' }}</span
              ><ChevronDown />
            </button>
            <div v-if="w.slot === row.id" class="target-list nodrag nowheel nopan">
              <code>{{ row.id }}</code>
              <button
                v-for="({ to, owner, priority }, i) in row.targets"
                :key="i"
                :class="{ active: w.current.instance === to.name }"
                @click="w.canvas(to.name)"
              >
                <span
                  ><strong>{{ to.name }}</strong
                  ><template v-if="owner !== to.name"> · 槽实例 {{ owner }}</template>
                  <small>优先级 {{ priority }}</small></span
                >
                <code>{{ to.port }}</code>
                <code v-if="to.side === 'collection'"
                  >待展开 · 成员未知 {{ JSON.stringify(w.index.instances.get(to.name)?.options) }}</code
                >
              </button>
            </div>
          </div>
        </template>
      </VueFlow>
    </div>
    <div class="legend">
      {{
        w.source ? '同一插槽按优先级排列，点击插头检查实例。' : '按槽实例分组。启动时依赖先行，停止与清理时顺序相反。'
      }}
    </div>
  </div>
</template>
