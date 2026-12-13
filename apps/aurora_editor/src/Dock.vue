<script setup lang="ts">
import { CircleAlert, CornerDownRight, Terminal } from '@lucide/vue';

import { ends, kinds } from './plan';
import { useWorkspace } from './workspace';
const w = useWorkspace();
</script>
<template>
  <footer>
    <div class="dock-tabs">
      <button :class="{ active: w.dock === 'problems' }" @click="w.dock = 'problems'">
        <CircleAlert />问题 <small>{{ w.problems.length }}</small>
      </button>
      <button :class="{ active: w.dock === 'references' }" @click="w.dock = 'references'">
        <CornerDownRight />引用
        <small>{{ w.current.tab === 'graph' ? w.references.length : w.instances.length }}</small>
      </button>
      <button :class="{ active: w.dock === 'output' }" @click="w.dock = 'output'"><Terminal />输出</button>
    </div>
    <div class="scroll console" aria-live="polite">
      <template v-if="w.dock === 'problems'">
        <p v-for="problem in w.problems" :key="problem" class="error">{{ problem }}</p>
        <p v-if="!w.problems.length">没有查询或引用问题</p>
      </template>
      <template v-else-if="w.dock === 'references'">
        <template v-if="w.current.tab === 'graph'">
          <div v-for="(g, i) in w.references" :key="i" class="refs">
            {{ kinds[g.kind] }}
            <button
              v-for="(p, j) in ends(g)"
              :key="j"
              class="link"
              :disabled="!w.index.instances.has(p.name)"
              @click="w.openInstance(p.name, g.kind, p)"
            >
              {{ p.name }}{{ p.port ? `.${p.port}` : '' }}
            </button>
          </div>
          <p v-if="!w.references.length">没有关联</p>
        </template>
        <template v-else>
          <button v-for="[name] in w.instances" :key="name" class="link" @click="w.openInstance(name)">
            {{ name }}
          </button>
          <p v-if="!w.instances.length">当前计划没有此插件的实例</p>
        </template>
      </template>
      <template v-else-if="w.snapshot">
        <p>Python · {{ w.snapshot.python }} · 已安装目录 · {{ w.catalog.size }} 个插件</p>
        <p v-if="w.file !== 'catalog'">
          {{ w.snapshot.files[w.file] }} · {{ w.snapshot.plan ? `${w.index.instances.size} 个实例` : '未加载' }}
        </p>
        <p v-else>从顶部选择装配文件，查看实例绑定与连接。</p>
        <p v-for="problem in w.problems" :key="problem" class="error">{{ problem }}</p>
      </template>
    </div>
  </footer>
</template>
