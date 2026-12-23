<script setup lang="ts">
import { computed } from 'vue';

import { optionSchema } from './plan';
import { useWorkspace } from './workspace';
const props = defineProps<{ name: string }>();
const w = useWorkspace();
const instance = computed(() => w.index.instances.get(props.name));
const fields = computed(() => {
  const spec = instance.value;
  if (!spec) return [];
  const schema = optionSchema(spec, w.catalog.get(spec.plugin));
  const keys = new Set([...Object.keys(spec.options), ...(schema?.required ?? [])]);
  return [...keys].map((key) => {
    const value = spec.options[key];
    const type = schema?.properties?.[key]?.type ?? typeof value;
    const input = { string: 'text', integer: 'number', number: 'number', boolean: 'checkbox' }[type];
    return { key, value, input };
  });
});
function update(key: string, event: Event) {
  const target = event.target as HTMLInputElement;
  if (!target.checkValidity()) {
    target.reportValidity();
    target.value = String(instance.value?.options[key] ?? '');
    return;
  }
  let value: boolean | number | string = target.value;
  if (target.type === 'number') value = target.valueAsNumber;
  if (target.type === 'checkbox') value = target.checked;
  w.edit({ kind: 'option', name: props.name, role: key, value });
  w.dock = 'changes';
}
</script>
<template>
  <section v-if="instance && fields.length">
    <h4>实例选项</h4>
    <div v-for="{ key, value, input } in fields" :key="key" class="option">
      <label v-if="input" class="tools-row">
        <code>{{ key }}</code
        ><input
          :aria-label="String(key)"
          :type="input"
          placeholder="必填"
          :checked="value === true"
          :value="value ?? ''"
          :required="input === 'number'"
          step="any"
          @change="update(String(key), $event)"
        />
      </label>
      <code v-else>{{ key }} = {{ JSON.stringify(value) ?? '未填写' }}</code>
    </div>
  </section>
</template>
