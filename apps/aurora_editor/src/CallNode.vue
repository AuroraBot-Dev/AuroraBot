<script setup lang="ts">
import type { Card } from './callGraph';
import type { Frame } from './Rehearsal.vue';

import { computed, ref } from 'vue';

import { Box, Cpu, GitFork, GripHorizontal, ListOrdered } from '@lucide/vue';
import { Handle, Position } from '@xyflow/vue';

import { declaration, serialSlot } from './plan';
import SlotCalls from './SlotCalls.vue';
import { useWorkspace } from './workspace';
const props = defineProps<{ card: Card; frames: Frame[] }>();
const emit = defineEmits<{ focus: [id: string]; result: [frames: Frame[]] }>();
const w = useWorkspace();
const extra = ref(false);
const spec = computed(() => w.index.instances.get(props.card.id));
const plugin = computed(() => spec.value && w.catalog.get(spec.value.plugin));
const title = computed(() => (plugin.value ? declaration(plugin.value).title : '生命周期'));
const serial = computed(() => serialSlot(spec.value));
const unused = computed(() => spec.value?.plugs.filter((id) => !props.card.plugs.has(id)) ?? []);
const plugs = computed(() => {
  const defs = Object.values(plugin.value?.manifest.definitions ?? {});
  return [...props.card.plugs, ...(extra.value ? unused.value : [])].map((id) => {
    const parts = id.split('/');
    const label = parts.at(-1) === 'execute' ? parts.at(-2) : parts.at(-1);
    return { id, label, summary: defs.find((d) => d.id === id)?.summary };
  });
});
function collectionRules(options: Record<string, unknown> = {}) {
  const rows = [];
  if (Array.isArray(options.tools)) {
    for (const tool of options.tools) if (typeof tool?.id === 'string') rows.push(`指定工具 · ${tool.id}`);
  }
  if (Array.isArray(options.include)) for (const pattern of options.include) rows.push(`匹配 · ${pattern}`);
  if (Array.isArray(options.exclude)) for (const pattern of options.exclude) rows.push(`排除 · ${pattern}`);
  return rows;
}

function open(id?: string) {
  if (props.card.name) w.canvas(props.card.name);
  w.showPorts(props.card.name, id);
}
</script>
<template>
  <div
    class="resource-card call-card"
    :class="{ chosen: w.current.instance === card.name, origin: !card.name, emitter: card.slots.length > 0 }"
  >
    <div class="resource-heading">
      <Cpu v-if="!card.name" /><ListOrdered v-else-if="serial" /><Box v-else />
      <div>
        <b :title="card.id">{{ card.name ?? 'aurora_core' }}</b
        ><span>{{ serial ? 'Serial · 串行' : title }}</span>
      </div>
      <div v-if="unused.length || (!card.slots.length && spec?.slots.length)" class="node-ports nodrag nopan">
        <button
          v-if="unused.length"
          title="其他插头"
          aria-label="其他插头"
          :aria-expanded="extra"
          @click.stop="extra = !extra"
        >
          {{ extra ? '−' : '+' }}{{ unused.length }}
        </button>
        <button
          v-if="!card.slots.length && spec?.slots.length"
          :aria-label="`查看 ${card.id} 的插槽`"
          @click.stop="open()"
        >
          <GitFork />{{ spec.slots.length }}
        </button>
      </div>
      <GripHorizontal v-else />
    </div>
    <div v-for="plug in plugs" :key="plug.id" class="socket plug-row" :class="{ filled: card.plugs.has(plug.id) }">
      <Handle :id="plug.id" type="target" :position="Position.Left" :is-connectable="plug.id !== 'pending'" />
      <div v-if="plug.id === 'pending'">
        <b>工具集合 · 准备时确定成员</b>
        <small v-for="(rule, i) in collectionRules(spec?.options)" :key="i">{{ rule }}</small>
      </div>
      <div v-else :title="[plug.id, plug.summary].filter(Boolean).join('\n')">
        <b>{{ plug.label }}</b
        ><small v-if="plug.summary && !serial">{{ plug.summary }}</small>
      </div>
    </div>
    <SlotCalls
      v-for="slot in card.slots"
      :key="slot.id"
      :source="card.name"
      :branch="slot"
      :frames="frames"
      @focus="card.depth ? open($event) : emit('focus', $event)"
      @result="emit('result', $event)"
    />
  </div>
</template>
