<script setup lang="ts">
import type { Call, Endpoint } from './plan';

import { computed, onMounted, ref } from 'vue';

import { Check, Search, X } from '@lucide/vue';

import { useWorkspace } from './workspace';

const props = defineProps<{ index?: number; initial?: Endpoint; owner: string; slotId: string }>();
const emit = defineEmits<{ close: []; connected: [slot: string, plug: Endpoint] }>();
const w = useWorkspace();
const dialog = ref<HTMLDialogElement>();
const owner = ref(props.owner);
const search = ref('');
const lifecycle = computed(() => w.snapshot?.lifecycle.includes(props.slotId));
const calls = computed(() => w.callsFor(owner.value, props.slotId));
const existing = props.index === undefined ? undefined : calls.value[props.index];
const chosen = ref<Endpoint | undefined>(existing?.plug ?? props.initial);
const nextPriority = computed(() => (calls.value.at(-1)?.priority ?? -10) + 10);
const priority = ref(existing?.priority ?? nextPriority.value);
const label = computed(() => (existing ? '修改接线' : '接入插头'));

// 串行组件无条件调用全部子项。只沿连续的串行入口检查必然递归的路径。
const ancestors = computed(() => {
  const visited = new Set<string>();
  const pending = lifecycle.value ? [] : [owner.value];
  while (pending.length > 0) {
    const name = pending.pop();
    if (!name) continue;
    const spec = w.index.instances.get(name);
    if (visited.has(name) || spec?.plugin !== 'aurora_control' || spec.component !== 'serial') continue;
    visited.add(name);
    for (const g of w.index.groups) {
      if (
        g.kind === 'call' &&
        g.from &&
        !w.snapshot?.lifecycle.includes(g.from.port) &&
        g.targets.some((t) => t.to.name === name)
      )
        pending.push(g.from.name);
    }
  }
  return visited;
});
function conflict(plug: Endpoint) {
  if (ancestors.value.has(plug.instance)) return '会形成串行循环';
  if (
    calls.value.some(
      (c, i) => i !== props.index && c.plug.instance === plug.instance && (!lifecycle.value || c.plug.id === plug.id),
    )
  )
    return lifecycle.value ? '已接入' : '该实例已接入';
  return '';
}

const choices = computed(() => {
  const query = search.value.trim().toLowerCase();
  const original = w.snapshot?.plan?.connections.filter(
    ({ slot }) => slot.instance === owner.value && slot.id === props.slotId,
  );
  return [...w.index.instances]
    .flatMap(([instance, spec]) =>
      spec.plugs.flatMap((id) => {
        const definition = Object.values(w.catalog.get(spec.plugin)?.manifest.definitions ?? {}).find(
          (d) => d.id === id,
        );
        const summary = definition?.summary ?? '';
        if (!`${instance} ${spec.plugin} ${id} ${summary}`.toLowerCase().includes(query)) return [];
        const plug = { instance, id };
        const reason = conflict(plug);
        const prior = original?.some((c) => c.plug.id === id && c.plug.instance === instance);
        const current = existing?.plug.id === id && existing.plug.instance === instance;
        let rank = 2;
        if (reason) rank = 3;
        else if (current) rank = 0;
        else if (prior) rank = 1;
        return [{ plug, summary, reason, rank }];
      }),
    )
    .toSorted((a, b) => a.rank - b.rank);
});
function save() {
  const plug = chosen.value;
  if (!plug || !owner.value || conflict(plug) || !Number.isSafeInteger(priority.value)) return;
  const value: Call[] = [...calls.value];
  value.splice(props.index ?? value.length, existing ? 1 : 0, {
    plug: { instance: plug.instance, id: plug.id },
    priority: priority.value,
  });
  w.wire(owner.value, props.slotId, value);
  emit('connected', props.slotId, plug);
  dialog.value?.close();
}
onMounted(() => dialog.value?.showModal());
</script>

<template>
  <dialog ref="dialog" class="preview plug-picker" :aria-label="label" @close="emit('close')">
    <form @submit.prevent="save">
      <div class="tools-row">
        <h2>{{ label }}</h2>
        <button type="button" aria-label="关闭接线" @click="dialog?.close()"><X /></button>
      </div>
      <code>{{ lifecycle ? 'core' : owner }} · {{ slotId }}</code>
      <div class="call-fields">
        <label v-if="lifecycle"
          >槽归属
          <select v-model="owner" :disabled="!!existing" @change="priority = nextPriority">
            <option v-for="name in w.index.instances.keys()" :key="name" :value="name">{{ name }}</option>
          </select>
        </label>
        <label>优先级<input v-model.number="priority" type="number" step="1" required /></label>
        <small>数值小的先执行，同级按列表顺序。</small>
      </div>
      <label class="search">
        <Search /><input
          v-model="search"
          autofocus
          @keydown.esc.prevent="dialog?.close()"
          type="search"
          aria-label="搜索插头"
          placeholder="搜索实例、插件、插头 ID 或说明"
        />
      </label>
      <div class="plug-options">
        <button
          v-for="{ plug, summary, reason } in choices"
          :key="JSON.stringify(plug)"
          type="button"
          :disabled="!!reason"
          :aria-pressed="chosen?.instance === plug.instance && chosen.id === plug.id"
          @click="chosen = plug"
        >
          <div>
            <b>{{ plug.instance }}</b> <span>{{ summary }}</span
            ><code>{{ plug.id }}</code>
          </div>
          <small v-if="reason">{{ reason }}</small>
          <Check v-else-if="chosen?.instance === plug.instance && chosen.id === plug.id" />
        </button>
        <p v-if="choices.length === 0">没有匹配的插头</p>
      </div>
      <div class="tools-row">
        <small>{{ chosen ? `${chosen.instance} · ${chosen.id}` : '仅列出已声明的插头，运行契约需另行核对。' }}</small>
        <button
          class="preview-button"
          type="submit"
          :disabled="!chosen || !!conflict(chosen) || !Number.isSafeInteger(priority)"
        >
          {{ existing ? '应用修改' : '接入' }}
        </button>
      </div>
    </form>
  </dialog>
</template>
