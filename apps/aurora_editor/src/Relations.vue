<script setup lang="ts">
import type { Point } from './plan';

import { Database, GitFork, List, X } from '@lucide/vue';

import { kinds, same } from './plan';
import { useWorkspace } from './workspace';
const w = useWorkspace();
const hints = {
  resource: '提供方 → 借用方',
  call: '插槽 → 插头 · 按优先级排列',
  state: '完整地址 · 绑定角色',
  dependency: '前置实例 → 依赖实例',
  collection: '目标槽 → 待展开的集合',
};
function selected(p: Point) {
  return w.current.point ? same(w.current.point, p) : p.name === w.current.instance;
}
</script>
<template>
  <div class="controls">
    <button
      v-for="(label, kind) in kinds"
      :key="kind"
      :class="{ active: w.current.kind === kind }"
      @click="w.filter(kind)"
    >
      {{ label }}
    </button>
    <select
      aria-label="关系范围"
      :value="w.current.depth"
      @change="w.go({ depth: Number(($event.target as HTMLSelectElement).value), point: undefined })"
    >
      <option value="1">直接关联</option>
      <option value="2">展开一层</option>
      <option value="0">全图</option>
    </select>
    <button
      :title="w.list ? '关系图' : '关系列表'"
      :aria-label="w.list ? '关系图' : '关系列表'"
      @click="w.list = !w.list"
    >
      <GitFork v-if="w.list" /><List v-else />
    </button>
  </div>
  <div class="canvas" :class="{ linear: w.list }">
    <div class="scope">
      <strong>{{ w.current.depth === 0 ? '全部实例' : w.current.instance }}</strong>
      <button v-if="w.current.point?.port" title="取消端口筛选" @click="w.filter(w.current.kind)">
        {{ w.current.point.port }}<X />
      </button>
      <span>{{ hints[w.current.kind] }}</span>
    </div>
    <p v-if="!w.groups.length" class="muted">
      当前范围没有{{ kinds[w.current.kind] }}关系。<button class="link" @click="w.go({ depth: 0, point: undefined })">
        查看全图
      </button>
    </p>
    <div v-for="(group, i) in w.groups" :key="i" class="cluster" :class="{ shared: group.address }">
      <button
        v-if="group.from"
        class="node"
        :class="{ picked: selected(group.from) }"
        :disabled="!w.index.instances.has(group.from.name)"
        @click="w.openInstance(group.from.name, group.kind, group.from)"
      >
        <b>{{ group.from.name }}</b>
        <code>{{ group.from.port }}</code>
      </button>
      <div v-else-if="group.address" class="node address">
        <b><Database />{{ group.address.scope }}</b>
        <code>{{ group.address.key }}</code>
        <code>{{ JSON.stringify(group.address.location) }}</code>
      </div>
      <ul class="branches">
        <li v-for="({ to, priority }, n) in group.targets" :key="n" class="branch">
          <div v-if="w.list" class="label">
            {{ group.address ? '角色' : priority === undefined ? '→' : `优先级 ${priority}` }}
          </div>
          <div v-else class="wire">
            <small v-if="priority !== undefined" title="优先级">{{ priority }}</small>
          </div>
          <button
            class="node"
            :class="{ picked: selected(to) }"
            :disabled="!w.index.instances.has(to.name)"
            @click="w.openInstance(to.name, group.kind, to)"
          >
            <b>{{ to.name }}</b>
            <code>{{ to.port }}{{ to.member === undefined ? '' : `[${to.member}]` }}</code>
            <template v-if="group.kind === 'collection'">
              <span>待展开 · 成员未知</span>
              <code>{{ JSON.stringify(w.index.instances.get(to.name)?.options, null, 2) }}</code>
            </template>
          </button>
        </li>
      </ul>
    </div>
  </div>
</template>
