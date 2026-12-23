<script setup lang="ts">
import { computed } from 'vue';

import { Box, ChevronDown, GripVertical, Package, Search } from '@lucide/vue';

import { declaration } from '../shared/plan';
import { useWorkspace } from '../shared/workspace';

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
const categories = computed(() =>
  Object.entries(Object.groupBy(assets.value, (a) => w.catalog.get(a.plugin)?.distribution.name ?? '')),
);
function drag(event: DragEvent, plugin: string, component: string) {
  if (!event.dataTransfer) return;
  event.dataTransfer.effectAllowed = 'copy';
  event.dataTransfer.setData('application/aurora-component', `${plugin}/${component}`);
  w.ports = false;
  w.dragging = component;
}
const packages = computed(() => {
  const plugins = [...w.catalog.values()].filter((p) => w.matches(p.name));
  return Object.entries(Object.groupBy(plugins, (p) => p.distribution.name));
});
</script>
<template>
  <nav class="rail column" aria-label="工作区导航">
    <div class="switcher">
      <button :disabled="!w.focus" :class="{ active: w.mode === 'assets' }" @click="w.mode = 'assets'">组件</button>
      <button :disabled="!w.focus" :class="{ active: w.mode === 'instances' }" @click="w.mode = 'instances'">
        实例 <small>{{ w.index.instances.size }}</small>
      </button>
      <button :class="{ active: w.mode === 'plugins' }" @click="w.mode = 'plugins'">插件库</button>
    </div>
    <label class="search"
      ><Search /><input v-model="w.search" type="search" aria-label="搜索插件和实例" placeholder="搜索名称或公共 ID"
    /></label>
    <div class="scroll tree">
      <template v-if="w.mode === 'assets'">
        <p class="asset-help">拖到蓝图创建实例，或点击添加</p>
        <details v-for="[pkg, items] in categories" :key="pkg" class="palette" :data-package="pkg" open>
          <summary>
            <ChevronDown />{{ pkg }} <small>{{ items?.length }}</small>
          </summary>
          <button
            v-for="a in items"
            :key="a.plugin + a.component"
            class="asset"
            draggable="true"
            :title="a.plugin"
            @dragstart="drag($event, a.plugin, a.component)"
            @dragend="w.dragging = ''"
            @click="w.add(a.plugin, a.component)"
          >
            <GripVertical /><span
              >{{ a.title }}<code>{{ a.component }}</code></span
            >
          </button>
        </details>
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
          @click="w.browse(name)"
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
