<script setup lang="ts">
import type { Agent, Identity } from './agents';

import { computed, nextTick, ref, watch } from 'vue';

import { ArrowUpRight, Check, Copy, Search } from '@lucide/vue';

import { same } from '../shared/plan';
import { useWorkspace } from '../shared/workspace';
import { callTitle, describeLocation, shortId } from './agents';
import FileButton from './FileButton.vue';
import { useAgents } from './store';

defineProps<{ agent: Agent }>();
const a = useAgents();
const w = useWorkspace();
const labels = { state: '状态', slot: '插槽', plug: '插头', config: '配置', definition: '插件声明' };
const type = ref<'' | Identity['type']>('');
const search = ref('');
const copyState = ref('');
const visible = computed(() =>
  a.ids.filter((row) => {
    const text = [
      row.id,
      row.summary,
      row.plugin,
      row.kind,
      row.address?.scope,
      row.address && describeLocation(row.address),
      ...row.points.map((p) => `${p.name}.${p.port}`),
    ];
    return (
      (!type.value || type.value === row.type) &&
      text.join(' ').toLowerCase().includes(search.value.trim().toLowerCase())
    );
  }),
);
function key(row: Identity) {
  return JSON.stringify([row.id, row.address]);
}
const selected = ref('');
const active = computed(() => visible.value.find((row) => key(row) === selected.value) ?? visible.value[0]);
function description(row: Identity) {
  if (row.address) return `${row.address.scope} · ${describeLocation(row.address)}`;
  return row.points.length > 0 ? row.points.map((p) => p.name).join('、') : `${row.kind} · ${row.plugin}`;
}
function select(row: Identity) {
  selected.value = key(row);
}
const list = ref<HTMLElement>();
watch(
  () => a.lookup,
  async (point) => {
    if (!point) return;
    const item = a.ids.find((row) => row.points.some((other) => same(point, other)));
    if (item) {
      search.value = '';
      type.value = '';
      select(item);
      await nextTick();
      list.value?.querySelector('[aria-pressed="true"]')?.scrollIntoView({ block: 'nearest' });
    }
  },
  { immediate: true },
);
watch(active, () => {
  copyState.value = '';
});
async function copy(id: string) {
  try {
    await navigator.clipboard.writeText(id);
    copyState.value = '已复制';
  } catch {
    copyState.value = '请手动复制';
  }
}
function roleDescription(name: string, role: string) {
  const descriptions = w.index.instances.get(name)?.contract.role_descriptions;
  return descriptions?.states?.[role] ?? descriptions?.optional_states?.[role];
}
</script>
<template>
  <div class="agent-body">
    <section class="column">
      <div class="agent-filter">
        <label class="search"
          ><Search /><input
            aria-label="搜索 ID 与状态"
            type="search"
            v-model="search"
            placeholder="查找 ID、定位字段、实例或角色"
        /></label>
        <select aria-label="ID 类型" v-model="type">
          <option value="">全部类型</option>
          <option v-for="(label, k) in labels" :key="k" :value="k">{{ label }}</option>
        </select>
      </div>
      <div ref="list" class="scroll row-list id-list">
        <button v-for="row in visible" :key="key(row)" :aria-pressed="active === row" @click="select(row)">
          <span
            ><code>{{ row.id }}</code
            ><small>{{ description(row) }}</small></span
          ><small>{{ labels[row.type] }}</small>
        </button>
        <p v-if="!visible.length" class="placeholder muted">当前 Agent 没有匹配的 ID</p>
      </div>
    </section>
    <aside v-if="active" :key="key(active)" class="scroll agent-detail">
      <div class="detail-block">
        <div class="block-heading">
          <strong>{{ labels[active.type] }} · {{ active.kind ?? '未找到声明' }}</strong>
          <button class="quiet" @click="copy(active.id)">
            <Check v-if="copyState === '已复制'" /><Copy v-else />{{ copyState || '复制 ID' }}
          </button>
        </div>
        <code class="full-id">{{ active.id }}</code>
        <p>{{ active.summary }}</p>
        <button v-if="active.plugin" class="link" @click="w.openPlugin(active.plugin)">
          {{ active.plugin }} <ArrowUpRight />
        </button>
        <p v-if="active.type === 'definition'">此定义来自关联插件的清单。仅凭声明无法确认当前 Agent 是否使用它。</p>
      </div>
      <div v-if="active.address" class="detail-block">
        <div class="block-heading">
          <strong>状态地址</strong><code>{{ active.address.scope }}</code>
        </div>
        <code class="file-path">{{ describeLocation(active.address) }}</code>
        <p v-if="active.address.scope === 'run'">每次运行按 run_id 隔离。</p>
      </div>
      <div v-if="active.points.length" class="detail-block">
        <strong
          >{{ active.address ? '同地址绑定' : active.type === 'config' ? '配置使用方' : '声明端口的实例' }} ·
          {{ active.points.length }}</strong
        >
        <div v-for="point in active.points" :key="JSON.stringify(point)" class="id-reference">
          <button class="link" @click="a.showAsset(point.name)">
            {{ point.name }}{{ active.address ? `.${point.port}` : '' }} <ArrowUpRight />
          </button>
          <small v-if="!agent.members.has(point.name)">装配中的其他实例</small>
          <p v-if="active.address">{{ roleDescription(point.name, point.port) }}</p>
          <FileButton v-else-if="active.type === 'config'" :name="point.name" />
          <template v-else-if="point.side === 'slot' && point.name === agent.name">
            <button class="quiet" @click="a.flow(point.port)">
              查看 {{ shortId(point.port) }} 阶段 <ArrowUpRight />
            </button>
            <p v-for="call in w.callsFor(point.name, point.port)" :key="JSON.stringify(call)">
              {{ call.priority }} · {{ call.plug.instance }} · {{ callTitle(call.plug.id) }}
            </p>
          </template>
          <template v-else>
            <button v-for="slot in a.stagesFor(point)" :key="slot.port" class="quiet" @click="a.flow(slot.port, point)">
              {{ slot.name }} · {{ shortId(slot.port) }} <ArrowUpRight />
            </button>
            <button
              class="quiet"
              @click="
                w.canvas(point.name);
                w.inspect(point);
              "
            >
              在项目中查引用 <ArrowUpRight />
            </button>
          </template>
        </div>
      </div>
    </aside>
  </div>
</template>
