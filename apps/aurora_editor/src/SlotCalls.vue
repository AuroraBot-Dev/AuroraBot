<script setup lang="ts">
import type { Point } from './plan';

import { computed, ref, shallowRef } from 'vue';

import { ChevronDown, ChevronUp, GripVertical, Pencil, Plug, Unplug } from '@lucide/vue';

import PlugPicker from './PlugPicker.vue';
import { useWorkspace } from './workspace';

interface Target {
  owner: string;
  to: Point;
  priority?: number;
}
const props = defineProps<{ slotId: string; targets: Target[] }>();
const w = useWorkspace();
const picker = ref<{ index?: number; owner: string }>();
const dragging = shallowRef<Target>();
const over = shallowRef<Target>();
const counts = computed(() => {
  const map = new Map<string, number>();
  for (const { owner, to } of props.targets) {
    if (to.side === 'plug') map.set(owner, (map.get(owner) ?? 0) + 1);
  }
  return map;
});
const toolSlot = computed(() => props.slotId === 'org.aurora.tools:components/executor/children');
function add() {
  const previous = w.snapshot?.plan?.connections.find((c) => c.slot.id === props.slotId);
  const owner = w.source ?? props.targets[0]?.owner ?? previous?.slot.instance ?? w.focus;
  picker.value = { owner };
}
function position(target: Target) {
  return w
    .callsFor(target.owner, props.slotId)
    .findIndex(({ plug }) => plug.instance === target.to.name && plug.id === target.to.port);
}
function remove(target: Target) {
  const calls = w.callsFor(target.owner, props.slotId);
  const index = position(target);
  if (index >= 0) w.wire(target.owner, props.slotId, calls.toSpliced(index, 1));
}
function move(target: Target, dest: number) {
  const calls = w.callsFor(target.owner, props.slotId);
  const prev = position(target);
  const item = calls[prev];
  if (!item || dest === prev || dest < 0 || dest >= calls.length) return;
  const reordered = calls.toSpliced(prev, 1).toSpliced(dest, 0, item);
  w.wire(
    target.owner,
    props.slotId,
    reordered.map(({ plug }, i) => ({ plug, priority: calls[i]!.priority })),
  );
}
function start(event: DragEvent, target: Target) {
  if (!event.dataTransfer) return;
  dragging.value = target;
  event.dataTransfer.effectAllowed = 'move';
  event.dataTransfer.setData('application/aurora-call', target.to.port);
}
function enter(event: DragEvent, target: Target) {
  if (target.to.side !== 'plug' || dragging.value?.owner !== target.owner) return;
  event.preventDefault();
  over.value = target;
}
function finish() {
  dragging.value = undefined;
  over.value = undefined;
}
function drop(target: Target) {
  if (target.to.side === 'plug' && target.owner === dragging.value?.owner) move(dragging.value, position(target));
  finish();
}
</script>
<template>
  <div class="call-heading">
    <code :title="slotId">{{ slotId }}</code>
    <button v-if="!toolSlot" @click="add"><Plug />接入插头</button>
  </div>
  <div
    v-for="target in targets"
    :key="JSON.stringify([target.owner, target.to])"
    class="call-row"
    :class="{ active: w.current.instance === target.to.name, landing: over?.to === target.to }"
    @dragover="enter($event, target)"
    @drop.prevent="drop(target)"
  >
    <template v-if="target.to.side === 'plug' && (counts.get(target.owner) ?? 0) > 1">
      <button
        class="call-grip"
        draggable="true"
        :aria-label="`移动 ${target.to.name}`"
        title="拖动排序，也可用上下方向键"
        @dragstart.stop="start($event, target)"
        @dragend="finish"
        @keydown.up.prevent="move(target, position(target) - 1)"
        @keydown.down.prevent="move(target, position(target) + 1)"
      >
        <GripVertical />
      </button>
    </template>
    <button class="call-target" :title="target.to.port" @click="w.canvas(target.to.name)">
      <span
        ><strong>{{ target.to.name }}</strong>
        <template v-if="!w.source && target.owner !== target.to.name"> · 槽实例 {{ target.owner }}</template>
      </span>
      <code>{{ target.to.port }}</code>
      <code v-if="target.to.side === 'collection'"
        >待展开 · 成员未知 {{ JSON.stringify(w.index.instances.get(target.to.name)?.options) }}</code
      >
    </button>
    <template v-if="target.to.side === 'plug'">
      <div class="call-order" v-if="(counts.get(target.owner) ?? 0) > 1">
        <button
          :aria-label="`上移 ${target.to.name}`"
          :disabled="position(target) === 0"
          @click="move(target, position(target) - 1)"
        >
          <ChevronUp />
        </button>
        <button
          :aria-label="`下移 ${target.to.name}`"
          :disabled="position(target) === (counts.get(target.owner) ?? 0) - 1"
          @click="move(target, position(target) + 1)"
        >
          <ChevronDown />
        </button>
      </div>
      <button
        class="call-edit"
        :aria-label="`修改 ${target.to.name} 接线`"
        title="修改插头或优先级"
        @click="picker = { owner: target.owner, index: position(target) }"
      >
        {{ target.priority }}<Pencil />
      </button>
      <button class="call-remove" :aria-label="`断开 ${target.to.name}`" title="断开插头" @click="remove(target)">
        <Unplug />
      </button>
    </template>
  </div>
  <p v-if="!targets.length" class="empty-call">
    {{ toolSlot ? '工具成员由工具集合在准备时接入。' : '此槽还没有连接，接入插头开始编排。' }}
  </p>
  <Teleport to="body">
    <PlugPicker v-if="picker" v-bind="picker" :slot-id="slotId" @close="picker = undefined" />
  </Teleport>
</template>
