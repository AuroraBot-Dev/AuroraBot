<script setup lang="ts">
import type { Target } from '../../shared/plan';
import type { Slot } from './callGraph';
import type { Frame } from './Rehearsal.vue';

import { computed, nextTick, ref, shallowRef } from 'vue';

import { ChevronDown, ChevronUp, GripVertical, Pencil, Plus, Unplug } from '@lucide/vue';
import { Handle, Position } from '@xyflow/vue';

import { serialSlot } from '../../shared/plan';
import PlugPicker from '../../shared/PlugPicker.vue';
import { useWorkspace } from '../../shared/workspace';
import { toolSlot } from './callGraph';
import Rehearsal from './Rehearsal.vue';

const props = defineProps<{ branch: Slot; frames: Frame[]; source: null | string }>();
const emit = defineEmits<{ focus: [id: string]; result: [frames: Frame[]] }>();
const w = useWorkspace();
const picker = ref<{ index?: number; owner: string }>();
const dragging = shallowRef<Target>();
const over = shallowRef<Target>();
const counts = computed(() => {
  const map = new Map<string, number>();
  for (const { owner, to } of props.branch.targets) {
    if (to.side === 'plug') map.set(owner, (map.get(owner) ?? 0) + 1);
  }
  return map;
});
function add() {
  const previous = w.snapshot?.plan?.connections.find((c) => c.slot.id === props.branch.id);
  const owner = props.source ?? props.branch.targets[0]?.owner ?? previous?.slot.instance ?? w.focus;
  picker.value = { owner };
}
function position(target: Target) {
  return props.branch.targets.filter((row) => row.owner === target.owner && row.to.side === 'plug').indexOf(target);
}
function remove(target: Target) {
  const calls = w.callsFor(target.owner, props.branch.id);
  const index = position(target);
  if (index >= 0) w.wire(target.owner, props.branch.id, calls.toSpliced(index, 1));
}
function move(target: Target, dest: number) {
  const calls = w.callsFor(target.owner, props.branch.id);
  const prev = position(target);
  const item = calls[prev];
  if (!item || dest === prev || dest < 0 || dest >= calls.length) return;
  const reordered = calls.toSpliced(prev, 1).toSpliced(dest, 0, item);
  w.wire(
    target.owner,
    props.branch.id,
    reordered.map(({ plug, priority }, i) => ({ plug, priority: calls[i]?.priority ?? priority })),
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
const detail = ref<Frame>();
const dialog = ref<HTMLDialogElement>();
async function inspect(frame: Frame) {
  detail.value = frame;
  await nextTick();
  dialog.value?.showModal();
}
const serial = computed(() => props.source && serialSlot(w.index.instances.get(props.source)) === props.branch.id);
const modified = computed(() =>
  w.changes.some(
    (edit) => edit.kind === 'calls' && edit.role === props.branch.id && (!props.source || props.source === edit.name),
  ),
);
const items = computed(() =>
  props.branch.targets.map((target) => ({
    target,
    name: target.to.name,
    frame: props.frames.find((f) => f.parent_execution_id !== null && f.instance_id === target.to.name),
  })),
);
</script>
<template>
  <div class="call-block nodrag nopan" @click.stop :class="{ muted: !branch.visible }">
    <div class="call-heading socket outlet">
      <button :title="branch.id" class="slot-title" @click="emit('focus', branch.id)">
        {{ branch.id.split('/').at(-1) }} <small>{{ branch.targets.length }}</small>
      </button>
      <small v-if="modified">已修改</small>
      <button v-if="branch.id !== toolSlot" title="接入插头" aria-label="接入插头" @click="add"><Plus /></button>
      <Handle :id="branch.id" type="source" :position="Position.Right" :is-connectable="branch.id !== toolSlot" />
    </div>
    <template v-if="branch.visible">
      <Rehearsal
        v-if="source && serial"
        :model-value="frames"
        :owner="source"
        :slot-id="branch.id"
        @inspect="inspect"
        @update:model-value="emit('result', $event)"
      />
      <div
        v-for="({ target, name, frame }, i) in items"
        :key="JSON.stringify([target.owner, target.to])"
        class="call-row"
        :class="{
          active: w.current.instance === name,
          landing: dragging && over === target && dragging !== target,
          after: dragging && position(dragging) < position(target),
        }"
        @dragover.stop="enter($event, target)"
        @drop.prevent.stop="drop(target)"
      >
        <button
          v-if="target.to.side === 'plug' && (counts.get(target.owner) ?? 0) > 1"
          class="call-grip"
          draggable="true"
          :aria-label="`移动 ${name}`"
          title="拖动排序，也可用上下方向键"
          @dragstart.stop="start($event, target)"
          @dragend="finish"
          @keydown.up.prevent="move(target, position(target) - 1)"
          @keydown.down.prevent="move(target, position(target) + 1)"
        >
          <GripVertical />
        </button>
        <small v-if="serial" class="call-step">{{ i + 1 }}</small>
        <button class="call-target" :title="target.to.port" @click="w.canvas(name)">
          <strong>{{ name }}</strong>
          <small v-if="!source && target.owner !== name">槽实例 {{ target.owner }}</small>
        </button>
        <button
          v-if="frame"
          class="trial-result"
          :class="{ error: frame.status === 'failed' }"
          title="查看调用帧"
          @click="inspect(frame)"
        >
          {{ frame.status === 'failed' ? '模拟失败' : '已完成' }}
        </button>
        <small v-else-if="frames.length" class="skipped">未执行</small>
        <template v-if="target.to.side === 'plug'">
          <div class="call-order" v-if="(counts.get(target.owner) ?? 0) > 1">
            <button
              :aria-label="`上移 ${name}`"
              :disabled="position(target) === 0"
              @click="move(target, position(target) - 1)"
            >
              <ChevronUp />
            </button>
            <button
              :aria-label="`下移 ${name}`"
              :disabled="position(target) === (counts.get(target.owner) ?? 0) - 1"
              @click="move(target, position(target) + 1)"
            >
              <ChevronDown />
            </button>
          </div>
          <button
            class="call-edit"
            :aria-label="`修改 ${name} 接线`"
            title="修改插头或优先级"
            @click="picker = { owner: target.owner, index: position(target) }"
          >
            {{ target.priority }}<Pencil />
          </button>
          <button class="call-remove" :aria-label="`断开 ${name}`" title="断开插头" @click="remove(target)">
            <Unplug />
          </button>
        </template>
      </div>
    </template>
    <Teleport to="body">
      <PlugPicker v-if="picker" v-bind="picker" :slot-id="branch.id" @close="picker = undefined" />
      <dialog
        v-if="detail"
        ref="dialog"
        class="preview frame-detail"
        aria-label="试排调用帧"
        @close="detail = undefined"
      >
        <div class="tools-row">
          <h2>{{ detail.instance_id }} · 试排调用帧</h2>
          <button aria-label="关闭调用帧" @click="dialog?.close()">关闭</button>
        </div>
        <pre>{{ JSON.stringify(detail, null, 2) }}</pre>
      </dialog>
    </Teleport>
  </div>
</template>
