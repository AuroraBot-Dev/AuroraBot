<script setup lang="ts">
import { computed } from 'vue';

import { ArrowUpRight, Box, FileCode2, Puzzle } from '@lucide/vue';

import { declaration } from './plan';
import { useWorkspace } from './workspace';
const w = useWorkspace();
const info = computed(() => w.plugin && declaration(w.plugin));
</script>
<template>
  <article v-if="w.plugin && info" class="plugin">
    <div class="identity">
      <div class="mark"><Puzzle /></div>
      <div>
        <h1>{{ info.title || w.plugin.name }}</h1>
        <code>{{ w.plugin.name }}</code>
      </div>
      <span class="badge" :class="{ enabled: w.snapshot?.plan?.plugins.includes(w.plugin.name) }">{{
        w.snapshot?.plan ? (w.snapshot.plan.plugins.includes(w.plugin.name) ? '已启用' : '未启用') : '目录可见'
      }}</span>
    </div>
    <p>{{ info.summary }}</p>
    <div class="chips" v-if="info.requires?.length">
      <span>依赖</span>
      <button v-for="name in info.requires" :key="name" :disabled="!w.catalog.has(name)" @click="w.openPlugin(name)">
        {{ name }}
      </button>
    </div>

    <h2>
      组件 <small>{{ Object.keys(w.plugin.manifest.components ?? {}).length }}</small>
    </h2>
    <section
      v-for="(c, key) in w.plugin.manifest.components"
      :key="key"
      class="component"
      :class="{ picked: w.current.component === key }"
    >
      <button class="component-name" @click="w.openPlugin(w.plugin.name, String(key))">
        <Box />{{ key }} <small>检查角色 →</small>
      </button>
      <p v-if="c.summary">{{ c.summary }}</p>
      <div class="bindings">
        <span>当前装配中的实例</span>
        <template v-if="w.instances.some(([, s]) => s.component === key)">
          <button
            v-for="[id] in w.instances.filter(([, s]) => s.component === key)"
            :key="id"
            class="link"
            @click="w.openInstance(id)"
          >
            {{ id }} <ArrowUpRight />
          </button>
        </template>
        <small v-else>{{ w.snapshot?.plan ? '无实例' : '未加载计划' }}</small>
      </div>
    </section>
    <p class="muted" v-if="!w.plugin.manifest.components">此插件没有声明组件。</p>
    <h2>
      公共定义 <small>{{ Object.keys(w.plugin.manifest.definitions).length }}</small>
    </h2>
    <div v-for="(d, key) in w.plugin.manifest.definitions" :key="key" class="definition">
      <code>{{ d.id }}</code>
      <div>
        <small>{{ d.kind }}</small> {{ d.summary }}
      </div>
    </div>
    <button class="link reveal" @click="w.tab('manifest')"><FileCode2 /> 查看完整清单与契约</button>
  </article>
</template>
