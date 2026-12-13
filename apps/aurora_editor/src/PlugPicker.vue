<script setup lang="ts">
import type { Call, Endpoint } from './plan';

import { computed, onMounted, ref } from 'vue';

import { Check, Search, X } from '@lucide/vue';

import { useWorkspace } from './workspace';

const props = defineProps<{ index?: number; owner: string; slotId: string }>();
const emit = defineEmits<{ close: [] }>();
const w = useWorkspace();
const dialog = ref<HTMLDialogElement>();
const owner = ref(props.owner);
const search = ref('');
const calls = computed(() => w.callsFor(owner.value, props.slotId));
const existing = props.index === undefined ? undefined : calls.value[props.index];
const chosen = ref<Endpoint | undefined>(existing?.plug);
const nextPriority = computed(() => (calls.value.at(-1)?.priority ?? -10) + 10);
const priority = ref(existing?.priority ?? nextPriority.value);
const label = computed(() => (existing ? '修改接线' : '接入插头'));

function conflict(plug: Endpoint) {
  if (w.source && owner.value === plug.instance) return '不能直接调用自身';
  if (
    calls.value.some(
      (c, i) => i !== props.index && c.plug.instance === plug.instance && (w.source || c.plug.id === plug.id),
    )
  )
    return w.source ? '该实例已接入' : '已接入';
  return '';
}

const choices = computed(() => {
  const query = search.value.trim().toLowerCase();
  return [...w.index.instances]
    .flatMap(([instance, spec]) =>
      spec.plugs.flatMap((id) => {
        const definition = Object.values(w.catalog.get(spec.plugin)?.manifest.definitions ?? {}).find(
          (d) => d.id === id,
        );
        const summary = definition?.summary ?? '';
        if (!`${instance} ${spec.plugin} ${id} ${summary}`.toLowerCase().includes(query)) return [];
        const plug = { instance, id };
        return [{ plug, summary, reason: conflict(plug) }];
      }),
    )
    .sort((a, b) => Number(!!a.reason) - Number(!!b.reason));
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
      <code>{{ w.source ?? 'core' }} · {{ slotId }}</code>
      <div class="call-fields">
        <label v-if="!w.source"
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
