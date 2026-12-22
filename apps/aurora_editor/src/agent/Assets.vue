<script setup lang="ts">
import type { Agent } from './agents';

import { computed, nextTick, ref, watch } from 'vue';

import { ArrowUpRight, Box, Boxes, ChevronRight, FileText, Search, Users } from '@lucide/vue';

import { inputs } from '../shared/draft';
import Options from '../shared/Options.vue';
import { collectionRules, declaration } from '../shared/plan';
import ResourceSelect from '../shared/ResourceSelect.vue';
import { useWorkspace } from '../shared/workspace';
import { callTitle, describeLocation, shortId } from './agents';
import FileButton from './FileButton.vue';
import { useAgents } from './store';

const props = defineProps<{ agent: Agent }>();
const w = useWorkspace();
const a = useAgents();
const list = ref<HTMLElement>();
const rows = computed(() =>
  [...props.agent.members]
    .flatMap((name) => {
      const spec = w.index.instances.get(name);
      const plugin = spec && w.catalog.get(spec.plugin);
      if (!spec || !plugin) return [];
      const file = w.snapshot?.assets?.[name];
      const users = a.users(name);
      const fileUsers = file && a.fileUsers(file.path);
      const title = file?.ui.fields.system_prompt ? '系统提示词' : (file?.ui.title ?? declaration(plugin).title);
      const detail = file ? file.path.split('/').slice(-1)[0] : (spec.options.profile ?? spec.component);
      return [
        { name, spec, file, users, fileUsers, title, detail, shared: users.length > 1 || (fileUsers?.length ?? 0) > 1 },
      ];
    })
    .toSorted(
      (l, r) =>
        Number(!!r.file?.ui.fields.system_prompt) - Number(!!l.file?.ui.fields.system_prompt) ||
        Number(!!r.file) - Number(!!l.file),
    ),
);
const visible = computed(() =>
  rows.value.filter(
    (item) =>
      (!a.shared || item.shared) &&
      [item.name, item.spec.plugin, item.spec.component, item.title, item.detail, item.file?.path, item.file?.id]
        .join(' ')
        .toLowerCase()
        .includes(a.search.trim().toLowerCase()),
  ),
);
const active = computed(() => visible.value.find((row) => row.name === a.asset) ?? visible.value[0]);
const usedBy = computed(() =>
  w.index.groups.flatMap((g) =>
    g.kind === 'resource' && g.from?.name === active.value?.name ? g.targets.map(({ to }) => to) : [],
  ),
);
const calls = computed(() =>
  w.index.groups.flatMap(({ kind, from, targets }) => {
    if (kind !== 'call' || from?.name !== props.agent.name) return [];
    return targets.filter((t) => t.to.name === active.value?.name).map((t) => ({ slot: from.port, plug: t.to }));
  }),
);
watch(
  () => active.value?.name,
  async () => {
    await nextTick();
    list.value?.querySelector('[aria-pressed="true"]')?.scrollIntoView({ block: 'nearest' });
  },
  { immediate: true },
);
</script>
<template>
  <div class="agent-body">
    <section class="column asset-list">
      <div class="agent-filter">
        <label class="search"
          ><Search /><input aria-label="搜索资产" type="search" v-model="a.search" placeholder="搜索资产、实例或路径"
        /></label>
        <button class="quiet" :aria-pressed="a.shared" @click="a.shared = !a.shared"><Users />共享</button>
      </div>
      <div ref="list" class="scroll row-list">
        <button v-for="item in visible" :key="item.name" :aria-pressed="active === item" @click="a.asset = item.name">
          <FileText v-if="item.file" /><Box v-else />
          <span
            ><strong>{{ item.title }}</strong
            ><code>{{ item.name }} · {{ item.detail }}</code></span
          >
          <small v-if="item.shared">共享{{ item.users.length > 1 ? '实例' : '文件' }}</small>
          <ChevronRight />
        </button>
        <p v-if="!visible.length" class="placeholder muted">
          {{ a.shared ? '没有匹配的跨 Agent 共享资产' : '没有匹配的资产' }}
        </p>
      </div>
    </section>
    <aside v-if="active" :key="active.name" class="scroll agent-detail">
      <div class="detail-block">
        <div class="block-heading">
          <h2>{{ active.title }}</h2>
          <code>{{ active.name }}</code>
        </div>
        <button class="link" @click="w.openPlugin(active.spec.plugin)">
          {{ active.spec.plugin }} · {{ active.spec.component }} <ArrowUpRight />
        </button>
        <p v-if="active.users.length > 1" class="sharing">以下 Agent 共享此实例 · {{ active.users.join('、') }}</p>
        <p v-if="active.fileUsers && active.fileUsers.length > 1" class="sharing">
          以下 Agent 共享此文件 · {{ active.fileUsers.join('、') }}
        </p>
        <template v-if="active.file">
          <FileButton :name="active.name" />
          <code class="file-path">{{ active.file.path }}</code>
        </template>
        <template v-if="active.spec.plugin === 'aurora_tools' && active.spec.component === 'collection'">
          <p>工具成员在宿主准备阶段展开</p>
          <code v-for="rule in collectionRules(active.spec.options)" :key="rule" class="file-path">{{ rule }}</code>
        </template>
      </div>
      <Options :name="active.name" />
      <div v-if="calls.length" class="detail-block">
        <strong>工作流程</strong>
        <div class="point-list">
          <button v-for="{ slot, plug } in calls" :key="slot + plug.port" @click="a.flow(slot, plug)">
            {{ shortId(slot) }} <span>{{ callTitle(plug.port) }} ↗</span>
          </button>
        </div>
      </div>
      <div v-if="inputs(active.spec).length" class="detail-block">
        <div class="block-heading"><strong>资源绑定</strong><small>写入装配草稿</small></div>
        <div class="role" v-for="role in inputs(active.spec)" :key="role">
          <div class="role-title">
            <code>{{ role }}</code
            ><ResourceSelect :name="active.name" :port="role" />
          </div>
          <p>
            {{
              active.spec.contract.role_descriptions?.inputs?.[role] ??
              active.spec.contract.role_descriptions?.optional_inputs?.[role]
            }}
          </p>
        </div>
      </div>
      <div v-if="Object.keys(active.spec.states).length" class="detail-block">
        <strong>绑定状态</strong>
        <div class="point-list">
          <button
            v-for="(address, role) in active.spec.states"
            :key="role"
            @click="a.showId({ name: active.name, port: role, side: 'state' })"
          >
            {{ role }} <small>{{ describeLocation(address) }}</small>
          </button>
        </div>
      </div>
      <div v-if="usedBy.length" class="detail-block">
        <strong>资源使用方</strong>
        <div class="point-list">
          <button v-for="to in usedBy" :key="JSON.stringify(to)" @click="a.showAsset(to.name)">
            {{ to.name }}.{{ to.port }}{{ to.member ? ` · ${to.member}` : '' }} <ArrowUpRight />
          </button>
        </div>
      </div>
      <button class="quiet" @click="w.locate(active.name)"><Boxes />查看项目接线</button>
    </aside>
  </div>
</template>
