<script setup lang="ts">
import type { Agent } from './agents';

import { computed } from 'vue';

import { Bot, Boxes, ChevronDown, FolderTree, Hash, Library, Puzzle, Workflow } from '@lucide/vue';

import { useWorkspace } from '../shared/workspace';
import AgentFlow from './AgentFlow.vue';
import Assets from './Assets.vue';
import IdBrowser from './IdBrowser.vue';
import { useAgents } from './store';

const props = defineProps<{ agent: Agent }>();
const w = useWorkspace();
const a = useAgents();
const files = computed(() =>
  [...props.agent.members]
    .flatMap((name) => {
      const file = w.snapshot?.assets?.[name];
      return file ? [{ name, file }] : [];
    })
    .toSorted((l, r) => Number(!!r.file.ui.fields.system_prompt) - Number(!!l.file.ui.fields.system_prompt)),
);
</script>

<template>
  <div class="agent-workspace">
    <nav class="agent-nav column" aria-label="Agent 工作区">
      <label class="agent-select">
        <Bot />
        <span
          ><small>当前 Agent</small><b>{{ agent.name }}</b></span
        >
        <ChevronDown />
        <select
          :value="agent.name"
          aria-label="选择 Agent"
          @change="a.choose(($event.target as HTMLSelectElement).value)"
        >
          <option v-for="[name, item] in a.graph.agents" :key="name" :value="name">
            {{ name }}{{ item.owners.length ? ` · ${item.owners.join('、')}` : '' }}
          </option>
        </select>
      </label>
      <div class="scroll">
        <button :aria-current="a.page === 'flow'" @click="a.page = 'flow'"><Workflow />工作流程</button>
        <button :aria-current="a.page === 'assets'" @click="a.page = 'assets'"><Library />资产与配置</button>
        <button :aria-current="a.page === 'ids'" @click="a.showId()"><Hash />ID 与状态</button>

        <template v-if="files.length">
          <p class="nav-heading">配置文件</p>
          <button
            v-for="{ name, file } in files"
            :key="name"
            :title="file.path"
            :class="{ picked: a.page === 'assets' && a.asset === name }"
            @click="a.showAsset(name)"
          >
            <span class="nav-dot"></span>{{ file.ui.fields.system_prompt ? '系统提示词' : file.ui.title }}
            <small v-if="files.filter((f) => f.file.id === file.id).length > 1">{{ name }}</small>
          </button>
        </template>
        <p class="nav-heading">项目</p>
        <button @click="a.assembly('instances')"><Boxes />宿主装配</button>
        <button @click="a.assembly('plugins')"><Puzzle />插件库</button>
      </div>
      <div class="nav-source" :title="w.files[w.file]"><FolderTree />{{ w.files[w.file]?.split(/[\\/]/u).at(-1) }}</div>
    </nav>
    <main class="column">
      <div class="agent-head">
        <div class="agent-trail">
          <code>{{ agent.name }}</code
          ><span>/</span>
          <h1>{{ a.page === 'flow' ? '工作流程' : a.page === 'assets' ? '资产与配置' : 'ID 与状态' }}</h1>
        </div>
        <span v-if="agent.owners.length" class="muted"
          >运行身份 <code>{{ agent.owners.join('、') }}</code></span
        >
        <small v-else>未绑定运行所有者</small>
      </div>
      <AgentFlow v-if="a.page === 'flow'" :agent="agent" />
      <Assets v-else-if="a.page === 'assets'" :agent="agent" />
      <IdBrowser v-else :agent="agent" />
    </main>
  </div>
</template>
<style src="./workspace.css"></style>
