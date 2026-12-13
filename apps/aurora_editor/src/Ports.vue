<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue';

import { ArrowLeft, ChevronRight, Cpu, Minus, Plus } from '@lucide/vue';

import { serialSlot, slotTargets } from './plan';
import SlotCalls from './SlotCalls.vue';
import { useWorkspace } from './workspace';

const w = useWorkspace();
const owners = computed(() => [...w.index.instances].filter(([, spec]) => spec.slots.length > 0));
const stage = ref<HTMLElement>();
const folded = ref(new Set<string>());
const active = ref('');
const zoom = ref(100);
const rows = computed(() => {
  const ids = w.source ? w.index.instances.get(w.source)?.slots : w.snapshot?.lifecycle;
  return (ids ?? []).map((id) => {
    const targets = slotTargets(w.index.groups, w.source, id);
    const first = targets[0]?.to.name;
    const children = !w.source && targets.length === 1 && first ? serialSlot(w.index.instances.get(first)) : undefined;
    const count = children && first ? w.callsFor(first, children).length : targets.length;
    return { id, title: id.split('/').at(-1), count, targets };
  });
});
function toggle(id: string) {
  if (folded.value.has(id)) folded.value.delete(id);
  else folded.value.add(id);
}
function track() {
  const container = stage.value;
  if (!container || !container.clientHeight) return;
  const start = container.getBoundingClientRect().top + 28;
  const nodes = container.querySelectorAll<HTMLElement>('.call-branch');
  const selected = nodes[rows.value.findIndex((row) => row.id === active.value)];
  if (
    selected &&
    container.scrollHeight - container.clientHeight - container.scrollTop < 1 &&
    selected.getBoundingClientRect().top >= start - 14
  )
    return;
  for (const node of nodes) {
    if (node.getBoundingClientRect().bottom > start) {
      active.value = node.dataset.slot ?? '';
      break;
    }
  }
}
async function jump(id: string) {
  folded.value.delete(id);
  await nextTick();
  const container = stage.value;
  const node = container?.querySelectorAll('.call-branch')[rows.value.findIndex((row) => row.id === id)];
  if (!node || !container) return;
  container.scrollTop += node.getBoundingClientRect().top - container.getBoundingClientRect().top - 16;
  active.value = id;
}
watch(
  () => w.source,
  () => folded.value.clear(),
);
watch(
  () => w.portRequest,
  () => {
    const first = rows.value[0]?.id;
    const start = w.source ? first : rows.value.find((row) => row.title === 'start')?.id;
    void jump(w.portRequest.slot || start || first || '');
  },
  { immediate: true },
);
function scale(value: number) {
  const container = stage.value;
  const ratio = value / zoom.value;
  zoom.value = value;
  if (container)
    void nextTick(() => {
      container.scrollTop *= ratio;
    });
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
      <Cpu />
      <select aria-label="插槽来源" :value="w.source ?? ''" @change="selectOwner">
        <option value="">core · 生命周期</option>
        <option v-for="[name] in owners" :key="name" :value="name">{{ name }}</option>
      </select>
      <button v-if="w.source" @click="w.showPorts()"><ArrowLeft />生命周期</button>
      <span></span>
      <button v-if="folded.size" @click="folded.clear()">全部展开</button>
      <button v-else @click="folded = new Set(rows.map((row) => row.id))">全部收起</button>
      <button :disabled="zoom <= 70" @click="scale(zoom - 10)" aria-label="缩小"><Minus /></button>
      <button @click="scale(100)" title="重置缩放">{{ zoom }}%</button>
      <button :disabled="zoom >= 160" @click="scale(zoom + 10)" aria-label="放大"><Plus /></button>
    </div>
    <div class="phase-nav">
      <button v-for="row in rows" :key="row.id" :aria-current="active === row.id" :title="row.id" @click="jump(row.id)">
        {{ row.title }} <small>{{ row.count }}</small>
      </button>
    </div>
    <div ref="stage" class="stage call-stage" @scroll="track">
      <div class="call-tree" :style="{ zoom: zoom / 100 }">
        <section v-for="row in rows" :key="JSON.stringify([w.source, row.id])" :data-slot="row.id" class="call-branch">
          <button class="phase-node" :title="row.id" :aria-expanded="!folded.has(row.id)" @click="toggle(row.id)">
            <ChevronRight />{{ row.title }}
          </button>
          <div v-if="folded.has(row.id)" class="call-outline">
            <button @click="toggle(row.id)">{{ row.targets.map((t) => t.to.name).join(' · ') || '未接线' }}</button>
          </div>
          <SlotCalls
            v-show="!folded.has(row.id)"
            :slot-id="row.id"
            :source="w.source"
            :targets="row.targets"
            :path="w.source ? [w.source] : []"
          />
        </section>
      </div>
    </div>
    <div class="legend">点击上方槽名定位 · 拖动手柄排序 · 点击数字编辑接线 · Ctrl+Z 撤销</div>
  </div>
</template>
<style src="./calls.css"></style>
