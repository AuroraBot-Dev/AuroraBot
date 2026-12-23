<script setup lang="ts">
import { computed } from 'vue';

import { ArrowUpRight, Box, FileCode2, Puzzle } from '@lucide/vue';

import { declaration } from '../shared/plan';
import { useWorkspace } from '../shared/workspace';
const w = useWorkspace();
const plugin = computed(() => w.catalog.get(w.detail) ?? w.plugin);
const instances = computed(() => [...w.index.instances].filter(([, s]) => s.plugin === plugin.value?.name));
const info = computed(() => plugin.value && declaration(plugin.value));
</script>
<template>
  <article v-if="plugin && info" class="plugin">
    <div class="identity">
      <div class="mark"><Puzzle /></div>
      <div>
        <h1>{{ info.title || plugin.name }}</h1>
        <code>{{ plugin.name }}</code>
      </div>
      <span class="badge" :class="{ enabled: w.snapshot?.plan?.plugins.includes(plugin.name) }">{{
        w.snapshot?.plan ? (w.snapshot.plan.plugins.includes(plugin.name) ? '已启用' : '未启用') : '目录可见'
      }}</span>
    </div>
    <p>{{ info.summary }}</p>
    <p class="muted">{{ plugin.distribution.name }} · {{ plugin.distribution.version }} · {{ plugin.source }}</p>
    <div class="chips" v-if="info.requires?.length">
      <span>依赖</span>
      <button v-for="name in info.requires" :key="name" :disabled="!w.catalog.has(name)" @click="w.openPlugin(name)">
        {{ name }}
      </button>
    </div>

    <h2>
      组件 <small>{{ Object.keys(plugin.manifest.components ?? {}).length }}</small>
    </h2>
    <section
      v-for="(c, key) in plugin.manifest.components"
      :key="key"
      class="component"
      :class="{ picked: w.current.component === key }"
    >
      <button v-if="!w.detail" class="component-name" @click="w.openPlugin(plugin.name, String(key))">
        <Box />{{ key }} <small>检查角色 →</small>
      </button>
      <strong v-else>{{ key }}</strong>
      <details v-if="w.detail">
        <summary>组件声明</summary>
        <pre>{{ JSON.stringify(c, null, 2) }}</pre>
      </details>
      <p v-if="c.summary">{{ c.summary }}</p>
      <div class="bindings">
        <span>当前装配中的实例</span>
        <template v-if="instances.some(([, s]) => s.component === key)">
          <button
            v-for="[id] in instances.filter(([, s]) => s.component === key)"
            :key="id"
            class="link"
            @click="w.locate(id)"
          >
            {{ id }} <ArrowUpRight />
          </button>
        </template>
        <small v-else>{{ w.snapshot?.plan ? '无实例' : '未加载计划' }}</small>
      </div>
    </section>
    <p class="muted" v-if="!plugin.manifest.components">此插件没有声明组件。</p>
    <h2>
      公共定义 <small>{{ Object.keys(plugin.manifest.definitions).length }}</small>
    </h2>
    <div v-for="(d, key) in plugin.manifest.definitions" :key="key" class="definition">
      <code>{{ d.id }}</code>
      <div>
        <small>{{ d.kind }}</small> {{ d.summary }}
      </div>
    </div>
    <details>
      <summary class="link reveal"><FileCode2 />完整清单与契约</summary>
      <pre>{{ JSON.stringify(plugin.manifest, null, 2) }}</pre>
    </details>
  </article>
</template>
