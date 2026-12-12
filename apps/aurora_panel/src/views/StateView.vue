<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useRoute } from 'vue-router';

import { KunInput, KunSplitPane } from '@kungal/ui-vue';
import { ArrowLeft, Braces, Search, WrapText } from '@lucide/vue';

import CopyButton from '../components/CopyButton.vue';
import { usePreferences } from '../stores/preferences';
import { useWorkbenchStore } from '../stores/workbench';
import { address } from '../utils/state';

const prefs = usePreferences();
const route = useRoute();
const details = ref(false);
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
      name: record.id.slice(record.id.indexOf('/') + 1),
      namespace: record.id.split(':')[0],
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

watch(
  () => route.query.id,
  (id) => {
    if (typeof id !== 'string') return;
    filter.value = id;
    allInstances.value = false;
    selectedAddress.value = entries.value.find((entry) => entry.record.id === id)?.key ?? '';
    details.value = true;
  },
  { immediate: true },
);
watch(instance, () => {
  details.value = false;
});
const lines = computed(() =>
  formatted.value?.length < 50_000
    ? formatted.value.split('\n').map((line) => line.match(/"(?:[^"\\]|\\.)*"|[^"]+/g) ?? [])
    : [],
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
  <KunSplitPane
    class="browser"
    aria-label="状态工作区"
    :size="prefs.narrow ? 280 : 300"
    :min-size="220"
    :max-size="440"
    :stack-below="prefs.narrow ? 'md' : false"
    :show-pane="details ? 'end' : 'start'"
  >
    <template #start>
      <div class="list">
        <div class="search">
          <KunInput
            :model-value="filter"
            @update:model-value="filter = String($event)"
            size="sm"
            v-bind="{ id: 'state-filter' }"
            aria-label="筛选状态"
            placeholder="筛选 ID 或位置"
            is-clearable
          >
            <template #prefix><Search :size="15" /></template>
          </KunInput>
        </div>
        <h3>
          <label class="state-scope">
            <input v-model="allInstances" type="checkbox" />
            显示所有实例
          </label>
          <span>{{ records.length }} / {{ entries.length }} 项</span>
        </h3>
        <div
          class="state-list"
          aria-label="状态列表"
          @keydown.up.prevent="move($event, -1)"
          @keydown.down.prevent="move($event, 1)"
        >
          <button
            v-for="item in records"
            :key="item.key"
            :class="{ selected: selected === item }"
            :aria-pressed="selected === item"
            @click="
              selectedAddress = item.key;
              details = true;
            "
          >
            <Braces :size="16" />
            <span>
              {{ item.name }}
              <small>{{ item.namespace }}</small>
              <small v-if="item.location !== '{}'">{{ item.location }}</small>
            </span>
          </button>
          <p v-if="!records.length" class="empty">{{ query ? '没有匹配的状态' : '暂无状态' }}</p>
        </div>
      </div>
    </template>
    <template #end>
      <section class="inspect state-detail" :key="selected?.key" aria-label="当前值" tabindex="0">
        <button class="back" v-if="prefs.narrow" @click="details = false">
          <ArrowLeft :size="15" />
          状态列表
        </button>
        <template v-if="selected">
          <div class="inspect-head">
            <h2>{{ selected.name }}</h2>
            <small>只读</small>
          </div>
          <dl>
            <dt>状态 ID</dt>
            <dd>{{ selected.record.id }}</dd>
            <dt>位置</dt>
            <dd>{{ selected.location }}</dd>
          </dl>
          <div class="filebar">
            <span>JSON</span>
            <span class="grow"></span>
            <button :aria-pressed="prefs.wrap" @click="prefs.wrap = !prefs.wrap">
              <WrapText :size="15" />
              自动换行
            </button>
            <CopyButton label="复制" :text="formatted" />
          </div>
          <div v-if="lines.length" class="code" :class="{ wrap: prefs.wrap }">
            <div v-for="(line, index) in lines" :key="index">
              <small aria-hidden="true">{{ index + 1 }}</small>
              <div>
                <span
                  v-for="(token, position) in line"
                  :key="position"
                  :class="{
                    key: token.startsWith('&quot;') && line[position + 1]?.startsWith(':'),
                    string: token.startsWith('&quot;'),
                  }"
                >
                  {{ token }}
                </span>
              </div>
            </div>
          </div>
          <pre v-else class="code" :class="{ wrap: prefs.wrap }">{{ formatted }}</pre>
        </template>
        <p v-else class="empty">没有可查看的状态</p>
      </section>
    </template>
  </KunSplitPane>
</template>
<style scoped>
.filebar button,
.back {
  display: flex;
  gap: 8px;
  align-items: center;
  font-size: 13px;
  color: var(--sub);
}

.browser {
  flex: 1;
  min-height: 0;
}

.list,
.inspect {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}

.list {
  border-right: 1px solid var(--border);
}

.search {
  padding: 20px 18px 0;
}

.list h3 {
  display: flex;
  justify-content: space-between;
  padding: 18px 22px 12px;
  font-size: 12px;
  color: var(--muted);
}

.state-list {
  padding: 0 10px 16px;
  overflow: auto;
}

.state-list button {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  width: 100%;
  padding: 10px 12px;
  margin: 1px 0;
  font: 14px/1.5 var(--mono);
  text-align: left;
  border-radius: 7px;
}

.state-list svg {
  margin-top: 3px;
  color: var(--muted);
}

.state-list .selected svg {
  color: var(--blue);
}

.state-list small {
  display: block;
  margin-top: 2px;
  font-size: 12px;
  color: var(--muted);
}

.inspect {
  display: block;
  padding: 0 clamp(22px, 3vw, 58px) 34px;
  overflow: auto;
}

.inspect-head {
  margin-top: 34px;
}

.inspect-head,
.filebar {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.inspect-head h2 {
  font: 600 24px var(--mono);
  letter-spacing: -0.04em;
}

.inspect-head small,
.inspect dt {
  font-size: 13px;
  color: var(--muted);
}

.inspect dl {
  display: grid;
  grid-template-columns: 80px minmax(0, 1fr);
  row-gap: 12px;
  align-items: center;
  margin: 26px 0 32px;
}

.inspect dd {
  font: 13px/1.65 var(--mono);
  overflow-wrap: anywhere;
}

.filebar {
  position: sticky;
  top: 0;
  z-index: 1;
  gap: 18px;
  padding: 11px 0;
  font-size: 12px;
  font-weight: 500;
  color: var(--sub);
  background: var(--paper);
  border-block: 1px solid var(--border);
}

.filebar [aria-pressed='true'] {
  color: var(--blue);
}

.code {
  padding: 19px 0;
  overflow: auto;
  font: 13px/2 var(--mono);
  color: var(--sub);
  white-space: pre;
}

.code > div {
  display: flex;
}

.code.wrap > div > div,
pre.wrap {
  min-width: 0;
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}

.code small {
  display: inline-block;
  flex: none;
  width: 26px;
  margin-right: 22px;
  font-size: 12px;
  color: var(--muted);
  text-align: right;
  user-select: none;
  opacity: 0.7;
}

.code .string {
  color: var(--str);
}

.code .key {
  color: var(--blue);
}

.empty {
  padding: 28px;
  color: var(--muted);
  text-align: center;
}

.state-list button:hover {
  background: var(--hover);
}

.state-list button.selected {
  color: var(--blue);
  background: var(--active);
}

.state-list span,
.inspect-head h2 {
  min-width: 0;
  overflow-wrap: anywhere;
}

.state-list small:last-child {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.state-scope {
  display: flex;
  gap: 6px;
  align-items: center;
  accent-color: var(--color-primary);
  cursor: pointer;
}

.filebar button:hover {
  color: var(--blue);
}

@media (width<760px) {
  .back {
    position: sticky;
    top: 0;
    z-index: 2;
    width: 100%;
    height: 48px;
    background: var(--paper);
  }

  .filebar {
    top: 48px;
  }

  .inspect {
    padding: 0 18px 18px;
  }

  .inspect-head {
    margin-top: 12px;
  }

  .inspect dl {
    grid-template-columns: 62px 1fr;
  }

  .code {
    font-size: 12px;
  }

  .code small {
    width: 18px;
    margin-right: 12px;
  }
}
</style>
