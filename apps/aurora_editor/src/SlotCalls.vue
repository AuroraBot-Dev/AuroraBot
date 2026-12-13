<script setup lang="ts">
import type { Target } from './plan';
import type { Frame } from './Rehearsal.vue';

import { computed, nextTick, ref, shallowRef } from 'vue';

import { ChevronDown, ChevronUp, GitFork, GripVertical, Pencil, Plug, Unplug } from '@lucide/vue';

import { serialSlot, slotTargets } from './plan';
import PlugPicker from './PlugPicker.vue';
import Rehearsal from './Rehearsal.vue';
import { useWorkspace } from './workspace';

const props = defineProps<{ path: string[]; slotId: string; source: null | string; targets: Target[] }>();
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
  const owner = props.source ?? props.targets[0]?.owner ?? previous?.slot.instance ?? w.focus;
  picker.value = { owner };
}
function position(target: Target) {
  return props.targets.filter((row) => row.owner === target.owner && row.to.side === 'plug').indexOf(target);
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
const frames = ref<Frame[]>([]);
const detail = ref<Frame>();
const dialog = ref<HTMLDialogElement>();
async function inspect(frame: Frame) {
  detail.value = frame;
  await nextTick();
  dialog.value?.showModal();
}
const serial = computed(() => props.source && serialSlot(w.index.instances.get(props.source)) === props.slotId);
const modified = computed(() =>
  w.changes.some(
    (edit) => edit.kind === 'calls' && edit.role === props.slotId && (!props.source || props.source === edit.name),
  ),
);
function collectionRules(options: Record<string, unknown> = {}) {
  const rows = [];
  if (Array.isArray(options.tools)) {
    for (const tool of options.tools) if (typeof tool?.id === 'string') rows.push(`指定工具 · ${tool.id}`);
  }
  if (Array.isArray(options.include)) for (const pattern of options.include) rows.push(`匹配 · ${pattern}`);
  if (Array.isArray(options.exclude)) for (const pattern of options.exclude) rows.push(`排除 · ${pattern}`);
  return rows;
}
const items = computed(() =>
  props.targets.map((target) => {
    const { name, port } = target.to;
    const spec = w.index.instances.get(name);
    const defs = spec && w.catalog.get(spec.plugin)?.manifest.definitions;
    const summary = Object.values(defs ?? {}).find((d) => d.id === port)?.summary;
    const parts = port.split('/');
    const rules = target.to.side === 'collection' ? collectionRules(spec?.options) : undefined;
    const label = parts.at(-1) === 'execute' ? parts.at(-2) : parts.at(-1);
    const slot = serialSlot(spec);
    const nested =
      slot && props.path.length < 2 && !props.path.includes(name)
        ? { slot, targets: slotTargets(w.index.groups, name, slot) }
        : undefined;
    const frame = frames.value.find((f) => f.parent_execution_id !== null && f.instance_id === name);
    return { target, name, port, label, rules, summary, nested, frame, slots: spec?.slots.length ?? 0 };
  }),
);
function follow(name: string) {
  w.canvas(name);
  w.showPorts(name);
}
</script>
<template>
  <div class="call-block">
    <div class="call-heading">
      <code :title="slotId">{{ source ?? 'core' }} · {{ slotId.split('/').at(-1) }}</code>
      <small v-if="modified">已修改</small>
      <button v-if="!toolSlot" @click="add"><Plug />接入插头</button>
    </div>
    <Rehearsal v-if="source && serial" v-model="frames" :owner="source" :slot-id="slotId" @inspect="inspect" />
    <div
      v-for="({ target, name, port, label, rules, summary, nested, frame, slots }, i) in items"
      :key="JSON.stringify([target.owner, target.to])"
      class="call-item"
    >
      <div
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
        <button class="call-target" :title="[port, summary].filter(Boolean).join('\n')" @click="w.canvas(name)">
          <span
            ><strong>{{ name }}</strong
            ><code>{{ nested ? 'Serial' : label }}</code>
            <template v-if="!source && target.owner !== name"> · 槽实例 {{ target.owner }}</template>
          </span>
          <template v-if="rules">
            <small class="collection-rule">工具集合 · 成员在准备阶段确定</small>
            <small v-for="(rule, index) in rules" :key="index" class="collection-rule">{{ rule }}</small>
          </template>
          <small v-else-if="summary && !nested">{{ summary }}</small>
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
        <button
          v-if="slots && !nested"
          class="call-follow"
          :aria-label="`查看 ${name} 的插槽`"
          title="查看实例的全部插槽"
          @click="follow(name)"
        >
          <GitFork />{{ slots }}
        </button>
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
      <SlotCalls
        v-if="nested"
        :slot-id="nested.slot"
        :source="name"
        :targets="nested.targets"
        :path="[...path, name]"
      />
    </div>
    <p v-if="!targets.length" class="empty-call">{{ toolSlot ? '工具成员由工具集合在准备时接入。' : '尚未接线' }}</p>
    <Teleport to="body">
      <PlugPicker v-if="picker" v-bind="picker" :slot-id="slotId" @close="picker = undefined" />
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
