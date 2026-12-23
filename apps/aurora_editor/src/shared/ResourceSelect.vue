<script setup lang="ts">
import { computed } from 'vue';

import { binding } from './draft';
import { useWorkspace } from './workspace';
const props = defineProps<{ name: string; port: string }>();
const w = useWorkspace();
const instance = computed(() => w.index.instances.get(props.name));
const providers = computed(() =>
  [...w.index.instances].flatMap(([name, spec]) => spec.exports.map((port) => ({ instance: name, export: port }))),
);
function choose(role: string, event: Event) {
  const raw = (event.target as HTMLSelectElement).value;
  const value = providers.value.find((p) => JSON.stringify(p) === raw) ?? null;
  w.edit({ kind: 'bind', name: props.name, role, value });
  w.dock = w.problems.length > 0 ? 'problems' : 'changes';
}
</script>
<template>
  <select
    v-if="instance"
    class="port-choice"
    :class="{ missing: instance.contract.inputs?.includes(port) && !binding(instance, port) }"
    title="列出已声明的导出，类型兼容性需另行确认"
    :aria-label="`绑定 ${port}`"
    :value="JSON.stringify(binding(instance, port)) ?? ''"
    @change="choose(port, $event)"
  >
    <option value="">{{ instance.contract.inputs?.includes(port) ? '缺少必需输入' : '未绑定' }}</option>
    <option v-for="provider in providers" :key="JSON.stringify(provider)" :value="JSON.stringify(provider)">
      {{ provider.instance }}.{{ provider.export }}
    </option>
  </select>
</template>
