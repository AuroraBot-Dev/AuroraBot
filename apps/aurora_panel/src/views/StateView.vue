<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useRoute } from 'vue-router';

import { KunInput, KunSplitPane } from '@kungal/ui-vue';
import { ArrowLeft, Braces, Search, WrapText } from '@lucide/vue';

import CopyButton from '../components/CopyButton.vue';
import { usePreferences } from '../stores/preferences';
import { useWorkbenchStore } from '../stores/workbench';
import { botDetails, botName } from '../utils/bot';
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
watch(
  () => store.targetKey,
  () => {
    details.value = false;
    filter.value = '';
    allInstances.value = false;
    selectedAddress.value = '';
  },
);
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
    class="min-h-0 flex-1"
    aria-label="状态工作区"
    :size="prefs.narrow ? 280 : 300"
    :min-size="220"
    :max-size="440"
    :stack-below="prefs.narrow ? 'md' : false"
    :show-pane="details ? 'end' : 'start'"
  >
    <template #start>
      <div class="list flex h-full min-h-0 flex-col">
        <div class="px-4.5 pt-5">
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
        <h3 class="muted flex justify-between">
          <label class="state-scope flex cursor-pointer items-center gap-1.5">
            <input v-model="allInstances" type="checkbox" />
            显示所有实例
          </label>
          <span>{{ records.length }} / {{ entries.length }} 项</span>
        </h3>
        <div
          class="state-list overflow-auto px-2.5 pb-4"
          aria-label="状态列表"
          @keydown.up.prevent="move($event, -1)"
          @keydown.down.prevent="move($event, 1)"
        >
          <button
            v-for="item in records"
            :key="item.key"
            class="nav-option gap-3"
            :aria-pressed="selected === item"
            @click="
              selectedAddress = item.key;
              details = true;
            "
          >
            <Braces :size="16" class="muted mt-0.75" />
            <span class="min-w-0 wrap-anywhere">
              {{ item.name }}
              <small>{{ item.namespace }}</small>
              <small v-if="item.location !== '{}'">{{ item.location }}</small>
            </span>
          </button>
          <p v-if="!records.length" class="muted p-7 text-center">{{ query ? '没有匹配的状态' : '暂无状态' }}</p>
        </div>
      </div>
    </template>
    <template #end>
      <section
        class="state-detail h-full min-h-0 overflow-auto"
        :key="`${store.targetKey}/${selected?.key}`"
        aria-label="当前值"
        tabindex="0"
      >
        <button class="back sticky top-0 z-2 w-full" v-if="prefs.narrow" @click="details = false">
          <ArrowLeft :size="15" />
          状态列表
        </button>
        <template v-if="selected">
          <div class="inspect-head flex items-center justify-between">
            <h2 class="min-w-0 wrap-anywhere">{{ selected.name }}</h2>
            <small>只读</small>
          </div>
          <dl class="grid items-center gap-y-3">
            <dt>所属 Bot</dt>
            <dd>{{ botName(store.state) }} · {{ botDetails(store.state) }}</dd>
            <dt>状态 ID</dt>
            <dd>{{ selected.record.id }}</dd>
            <dt>位置</dt>
            <dd>{{ selected.location }}</dd>
          </dl>
          <div class="filebar sticky z-1 flex items-center justify-between gap-4.5">
            <span>JSON</span>
            <span class="flex-1"></span>
            <button :aria-pressed="prefs.wrap" @click="prefs.wrap = !prefs.wrap">
              <WrapText :size="15" />
              自动换行
            </button>
            <CopyButton label="复制" :text="formatted" />
          </div>
          <div v-if="lines.length" class="code" :class="{ wrap: prefs.wrap }">
            <div class="flex" v-for="(line, index) in lines" :key="index">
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
        <p v-else class="muted p-7 text-center">没有可查看的状态</p>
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
  font-size: var(--type-secondary);
  color: var(--sub);
}

.list {
  border-right: 1px solid var(--border);
}

.list h3 {
  padding: 18px 22px 12px;
  font-size: var(--type-caption);
}

.state-scope {
  accent-color: var(--color-primary);
}

.state-list button {
  align-items: flex-start;
  padding: 10px 12px;
  margin-block: 1px;
  font: var(--type-body)/1.5 var(--mono);
}

.state-list button[aria-pressed='true'] svg {
  color: inherit;
}

.state-list small {
  display: block;
  margin-top: 2px;
  font-size: var(--type-caption);
  color: var(--muted);
}

.state-list small:last-child {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.state-detail {
  --back-height: 0px;

  padding: 0 clamp(22px, 3vw, 58px) 34px;
}

.inspect-head {
  margin-top: 34px;
}

.inspect-head h2 {
  font: 600 24px var(--mono);
  letter-spacing: -0.04em;
}

.inspect-head small,
.state-detail dt {
  font-size: var(--type-secondary);
  color: var(--muted);
}

.state-detail dl {
  grid-template-columns: 80px minmax(0, 1fr);
  margin: 26px 0 32px;
}

.state-detail dd {
  font: var(--type-secondary)/1.65 var(--mono);
  overflow-wrap: anywhere;
}

.back {
  height: var(--back-height);
  background: var(--paper);
}

.filebar {
  top: var(--back-height);
  padding: 11px 0;
  font-size: var(--type-caption);
  font-weight: 500;
  color: var(--sub);
  background: var(--paper);
  border-block: 1px solid var(--border);
}

.filebar [aria-pressed='true'],
.filebar button:hover,
.code .key {
  color: var(--accent);
}

.code {
  padding: 19px 0;
  overflow: auto;
  font: var(--type-secondary)/2 var(--mono);
  color: var(--sub);
  white-space: pre;
}

.code.wrap > div > div,
pre.wrap {
  min-width: 0;
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}

.code small {
  flex: none;
  width: 26px;
  margin-right: 22px;
  font-size: var(--type-caption);
  color: var(--muted);
  text-align: right;
  user-select: none;
  opacity: 0.7;
}

.code .string:not(.key) {
  color: var(--syntax-string);
}

.is-narrow .state-detail {
  --back-height: 48px;

  padding: 0 18px 18px;
}

.is-narrow .inspect-head {
  margin-top: 12px;
}

.is-narrow .state-detail dl {
  grid-template-columns: 62px minmax(0, 1fr);
}

.is-narrow .code {
  font-size: var(--type-caption);
}

.is-narrow .code small {
  width: 18px;
  margin-right: 12px;
}
</style>
