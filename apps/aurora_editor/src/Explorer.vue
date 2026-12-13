<script setup lang="ts">
import { computed } from 'vue';

import { Box, ChevronDown, Package, Plus, Puzzle, Search } from '@lucide/vue';

import { declaration } from './plan';
import { useWorkspace } from './workspace';

const w = useWorkspace();
const assets = computed(() =>
  [...w.catalog.values()].flatMap((p) =>
    w.snapshot?.plan?.plugins.includes(p.name) && w.matches(p.name)
      ? Object.keys(p.manifest.components ?? {}).map((component) => ({
          plugin: p.name,
          component,
          title: declaration(p).title,
        }))
      : [],
  ),
);
const packages = computed(() => {
  const plugins = [...w.catalog.values()].filter((p) => w.matches(p.name));
  return Object.entries(Object.groupBy(plugins, (p) => p.distribution.name));
});
</script>
<template>
  <nav class="rail column" aria-label="工作区导航">
    <div class="switcher">
      <button :class="{ active: w.mode === 'plugins' }" @click="w.mode = 'plugins'">
        <Puzzle /> 插件库 <small>{{ w.catalog.size }}</small>
      </button>
      <button :disabled="!w.snapshot?.plan" :class="{ active: w.mode === 'instances' }" @click="w.mode = 'instances'">
        <Box /> 实例 <small>{{ w.index.instances.size }}</small>
      </button>
    </div>
    <label class="search"
      ><Search /><input v-model="w.search" type="search" aria-label="搜索插件和实例" placeholder="名称、标题或公共 ID"
    /></label>
    <button
      v-if="w.focus"
      class="assets-toggle"
      @click="
        w.mode = w.mode === 'assets' ? 'instances' : 'assets';
        if (w.mode === 'assets') w.tab('canvas');
      "
    >
      <Plus />{{ w.mode === 'assets' ? '返回实例' : '添加组件' }}
    </button>
    <div class="scroll tree">
      <template v-if="w.mode === 'assets'">
        <p class="asset-help">已启用的插件 · 拖到画布或点击添加</p>
        <button
          v-for="a in assets"
          :key="a.plugin + a.component"
          class="asset"
          draggable="true"
          :title="a.plugin"
          @dragstart="$event.dataTransfer?.setData('application/aurora-component', `${a.plugin}/${a.component}`)"
          @click="w.add(a.plugin, a.component)"
        >
          <Box /><span
            >{{ a.title }}<code>{{ a.component }}</code></span
          ><Plus />
        </button>
      </template>
      <template v-else-if="w.mode === 'plugins'">
        <details v-for="[name, plugins] in packages" :key="name" open>
          <summary>
            <ChevronDown /><Package />{{ name }} <small>{{ plugins?.length }}</small>
          </summary>
          <button
            v-for="p in plugins"
            :key="p.name"
            :class="{ active: p.name === w.current.plugin }"
            :title="p.name"
            @click="w.openPlugin(p.name)"
          >
            <span>{{ declaration(p).title || p.name }}</span>
            <i v-if="w.snapshot?.plan?.plugins.includes(p.name)" title="装配已启用"></i>
          </button>
        </details>
      </template>
      <template v-else>
        <button
          v-for="[name, spec] in [...w.index.instances].filter(([id, s]) => w.matches(s.plugin, id))"
          :key="name"
          class="instance"
          :class="{ active: name === w.current.instance }"
          :title="spec.plugin"
          @click="w.current.tab === 'graph' ? w.openInstance(name) : w.canvas(name)"
        >
          <Box />{{ name }}
        </button>
      </template>
      <p v-if="!w.loading" class="empty-result muted">没有匹配项</p>
    </div>
    <div class="rail-info" v-if="w.snapshot?.plan">
      <i></i> 装配已启用 · {{ w.snapshot.plan.plugins.length }} 个插件
    </div>
  </nav>
</template>
