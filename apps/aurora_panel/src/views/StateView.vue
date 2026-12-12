<script setup lang="ts">
import { computed, ref, watch } from 'vue';

import { KunChip, KunInput } from '@kungal/ui-vue';
import { Database, Search } from '@lucide/vue';

import { useWorkbenchStore } from '../stores/workbench';
import { address } from '../utils/state';

const store = useWorkbenchStore();
const collator = new Intl.Collator('zh-CN', { numeric: true });
const filter = ref('');
const allInstances = ref(false);
const selectedAddress = ref('');
const snapshot = computed(() => store.state.records);
const instance = computed(() => store.state.instance);
const entries = computed(() =>
  snapshot.value
    .filter((record) => {
      const owner = record.location.instance_id;
      return allInstances.value || !instance.value || !owner || owner === instance.value;
    })
    .map((record) => ({
      key: address(record),
      location: JSON.stringify(record.location),
      record,
    }))
    .toSorted((left, right) => collator.compare(left.key, right.key)),
);
const query = computed(() => filter.value.trim().toLowerCase());
const records = computed(() =>
  query.value
    ? entries.value.filter((item) => `${item.record.id} ${item.location}`.toLowerCase().includes(query.value))
    : entries.value,
);
const selected = computed(() => records.value.find((item) => item.key === selectedAddress.value) ?? records.value[0]);
const selectedValue = computed(() => selected.value?.record.value);
const formatted = computed(() => JSON.stringify(selectedValue.value, null, 2));
watch(
  () => selected.value?.key,
  (key) => {
    selectedAddress.value = key ?? '';
  },
  { immediate: true },
);

function move(event: KeyboardEvent, offset: number) {
  const button = event.target;
  if (!(button instanceof HTMLButtonElement)) return;
  const next = offset > 0 ? button.nextElementSibling : button.previousElementSibling;
  if (next instanceof HTMLButtonElement) {
    next.focus();
    next.click();
  }
}
</script>

<template>
  <section class="state-page" aria-label="状态工作区">
    <header class="state-heading">
      <h1>公开状态</h1>
      <KunChip variant="flat">只读 · {{ records.length }} / {{ entries.length }} 项</KunChip>
    </header>
    <label v-if="instance" class="state-scope">
      <input v-model="allInstances" type="checkbox" />
      显示所有实例
      <span v-if="!allInstances" class="muted">当前实例与全局状态</span>
    </label>
    <KunInput
      :model-value="filter"
      v-bind="{ id: 'state-filter' }"
      @update:model-value="filter = String($event)"
      aria-label="筛选状态"
      placeholder="按状态 ID 或位置筛选…"
      is-clearable
    >
      <template #prefix><Search :size="17" /></template>
    </KunInput>
    <div v-if="records.length" class="state-browser">
      <div
        class="state-list"
        aria-label="状态列表"
        @keydown.up.prevent="move($event, -1)"
        @keydown.down.prevent="move($event, 1)"
      >
        <button
          v-for="item in records"
          :key="item.key"
          type="button"
          :aria-pressed="selected === item"
          @click="selectedAddress = item.key"
        >
          <Database :size="16" />
          <span>
            <strong>{{ item.record.id }}</strong>
            <small>{{ item.location }}</small>
          </span>
        </button>
      </div>
      <section v-if="selected" :key="selected.key" class="state-detail" aria-label="当前值" tabindex="0">
        <h2>{{ selected.record.id }}</h2>
        <p class="muted">{{ selected.location }}</p>
        <pre>{{ formatted }}</pre>
      </section>
    </div>
    <div v-else class="state-empty">
      <Database :size="30" />
      <h2>{{ query ? '没有匹配的状态' : '暂无状态' }}</h2>
    </div>
  </section>
</template>
