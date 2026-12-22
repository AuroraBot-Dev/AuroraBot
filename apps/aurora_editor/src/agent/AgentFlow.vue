<script setup lang="ts">
import type { Agent } from './agents';

import { computed, ref } from 'vue';

import {
  ArrowUpRight,
  Check,
  ChevronRight,
  CircleAlert,
  CornerDownRight,
  GitFork,
  Layers,
  ListChecks,
  Pencil,
  Plus,
  Repeat2,
  Sparkles,
  Unplug,
  Wrench,
} from '@lucide/vue';

import { same } from '../shared/plan';
import PlugPicker from '../shared/PlugPicker.vue';
import { useWorkspace } from '../shared/workspace';
import { callTitle, shortId } from './agents';
import FileButton from './FileButton.vue';
import { useAgents } from './store';

const props = defineProps<{ agent: Agent }>();
const a = useAgents();
const w = useWorkspace();
const phases: Record<string, { hint: string; icon: typeof Layers; title: string }> = {
  prepare: { title: '准备', icon: Layers, hint: '接纳引导' },
  infer: { title: '推理', icon: Sparkles, hint: '决定下一步' },
  act: { title: '行动', icon: Wrench, hint: '决策为 act' },
  observe: { title: '观察', icon: ListChecks, hint: '行动后执行' },
  finish: { title: '结束', icon: Check, hint: '正常收尾' },
  error: { title: '异常', icon: CircleAlert, hint: '执行出错时' },
};
const slots = computed(() =>
  props.agent.spec.slots.map((id) => {
    const key = shortId(id);
    const calls = w.callsFor(props.agent.name, id).map(({ plug, priority }) => ({
      name: plug.instance,
      port: plug.id,
      side: 'plug' as const,
      priority,
    }));
    return { id, key, calls, ...(phases[key] ?? { title: key, icon: GitFork, hint: '' }) };
  }),
);
const selected = computed(() => slots.value.find((s) => s.id === a.stage) ?? slots.value[0]);
const active = computed(() => selected.value?.calls.find((c) => a.plug && same(c, a.plug)) ?? selected.value?.calls[0]);
const instance = computed(() => active.value?.name ?? props.agent.name);
const spec = computed(() => w.index.instances.get(instance.value));
const picker = ref<{ index?: number; slotId: string }>();
function definition(name: string, id: string) {
  const plugin = w.index.instances.get(name)?.plugin;
  return plugin && Object.values(w.catalog.get(plugin)?.manifest.definitions ?? {}).find((d) => d.id === id)?.summary;
}
function change(slotId: string, index?: number) {
  picker.value = { slotId, index };
}
function remove() {
  const slot = selected.value;
  const point = active.value;
  if (!slot || !point) return;
  w.wire(props.agent.name, slot.id, w.callsFor(props.agent.name, slot.id).toSpliced(slot.calls.indexOf(point), 1));
  a.flow(slot.id);
}
</script>
<template>
  <div class="agent-body">
    <section class="scroll flow-list" aria-label="ReAct 工作流程">
      <div class="flow-head">
        <strong>ReAct 循环</strong>
        <button class="quiet" @click="a.assembly('instances', agent.name, selected?.id)">
          <GitFork />在蓝图中打开
        </button>
      </div>
      <template v-for="slot in slots" :key="slot.id">
        <div v-if="slot.key === 'act'" class="flow-branch">
          <CornerDownRight />act 执行行动，continue 开始下一轮，finish 在没有待接纳引导时结束
        </div>
        <div v-if="slot.key === 'finish'" class="flow-branch"><Repeat2 />观察后回到准备，收到结束请求时收尾</div>
        <div class="flow-phase" :class="[slot.key, { selected: selected === slot }]">
          <button class="phase-name" :title="slot.id" :aria-label="`选择阶段 ${slot.key}`" @click="a.flow(slot.id)">
            <span class="phase-icon"><component :is="slot.icon" /></span>
            <span
              ><b>{{ slot.title }}</b
              ><small>{{ slot.key }}</small></span
            >
          </button>
          <div class="phase-actions">
            <button
              v-for="(call, i) in slot.calls"
              :key="JSON.stringify([call.name, call.port])"
              :aria-pressed="active === call"
              :title="definition(call.name, call.port) || call.port"
              class="step-link"
              @click="a.flow(slot.id, call)"
            >
              <small v-if="slot.calls.length > 1">{{ i + 1 }}</small>
              <strong>{{ callTitle(call.port) }}</strong>
              <code>{{ call.name }}</code
              ><ChevronRight />
            </button>
            <button
              v-if="!slot.calls.length"
              class="empty-call"
              :class="{ error: ['prepare', 'infer'].includes(slot.key) }"
              @click="a.flow(slot.id)"
            >
              {{ slot.hint }} ·
              {{
                ['prepare', 'infer'].includes(slot.key)
                  ? '缺少必需调用'
                  : ['act', 'observe'].includes(slot.key)
                    ? '执行行动时必需'
                    : '未接入'
              }}
            </button>
          </div>
          <button class="add-step" :aria-label="`接入 ${slot.key}`" title="接入插头" @click="change(slot.id)">
            <Plus />
          </button>
        </div>
      </template>
    </section>
    <aside v-if="selected" class="scroll agent-detail" :key="JSON.stringify([selected.id, active?.port, instance])">
      <div class="detail-block">
        <small>{{ selected.title }} · {{ selected.key }}</small>
        <h2>{{ active ? callTitle(active.port) : selected.title }}</h2>
        <p>{{ definition(agent.name, selected.id) }}</p>
        <button class="link" @click="a.showId({ name: agent.name, side: 'slot', port: selected.id })">
          {{ selected.id }} <ArrowUpRight />
        </button>
      </div>
      <div v-if="active" class="detail-block">
        <div class="block-heading">
          <strong>调用插头</strong><small>优先级 {{ active.priority }}</small>
        </div>
        <p>{{ definition(instance, active.port) }}</p>
        <button class="link" @click="a.showId(active)">{{ active.port }} <ArrowUpRight /></button>
        <div class="step-tools">
          <button class="quiet" @click="change(selected.id, selected.calls.indexOf(active))">
            <Pencil />改接或调整优先级
          </button>
          <button class="quiet" @click="remove"><Unplug />断开</button>
        </div>
      </div>
      <button v-else class="quiet" @click="change(selected.id)"><Plus />接入插头</button>
      <div class="detail-block" v-if="spec">
        <div class="block-heading">
          <strong>实例资产</strong
          ><button class="link" @click="a.showAsset(instance)">{{ instance }} <ArrowUpRight /></button>
        </div>
        <FileButton v-if="w.snapshot?.assets?.[instance]" :name="instance" />
        <div class="point-list">
          <button
            v-for="(resource, role) of spec.resources"
            :key="role"
            v-show="typeof resource.instance === 'string'"
            @click="typeof resource.instance === 'string' && a.showAsset(resource.instance)"
          >
            {{ role }} <span>{{ typeof resource.instance === 'string' ? resource.instance : '' }}</span>
          </button>
        </div>
      </div>
      <div v-if="spec && Object.keys(spec.states).length" class="detail-block">
        <strong>实例状态</strong>
        <div class="point-list">
          <button
            v-for="(address, role) in spec.states"
            :key="role"
            :title="address.key"
            @click="a.showId({ name: instance, side: 'state', port: role })"
          >
            {{ role }} <small>{{ address.scope }}</small>
          </button>
        </div>
      </div>
    </aside>
    <Teleport to="body">
      <PlugPicker
        v-if="picker"
        v-bind="picker"
        :owner="agent.name"
        @connected="(slot, plug) => a.flow(slot, { name: plug.instance, port: plug.id, side: 'plug' })"
        @close="picker = undefined"
      />
    </Teleport>
  </div>
</template>
