<script setup lang="ts">
import { computed } from 'vue';

import { ArrowUpRight, ScanEye } from '@lucide/vue';

import { useWorkspace } from './workspace';
const w = useWorkspace();
const instance = computed(() => (w.current.tab === 'graph' ? w.instance : undefined));
const component = computed(() => instance.value?.contract ?? w.plugin?.manifest.components?.[w.current.component]);
const roles = ['inputs', 'optional_inputs', 'resource_maps', 'resources', 'states', 'optional_states'] as const;
const labels = {
  inputs: '必需输入',
  optional_inputs: '可选输入',
  resource_maps: '资源映射',
  resources: '资源导出',
  states: '必需状态',
  optional_states: '可选状态',
};
const ports = ['slots', 'plugs'] as const;
const bindings = computed(() =>
  Object.groupBy(
    w.index.groups.flatMap(({ kind, from, targets }) =>
      kind === 'resource' && from
        ? targets.filter((t) => t.to.name === w.current.instance).map((t) => ({ to: t.to, from }))
        : [],
    ),
    (item) => item.to.port,
  ),
);
</script>
<template>
  <aside class="column inspector">
    <h2 class="pane-title"><ScanEye />检查器</h2>
    <div v-if="w.plugin" :key="w.current.instance + w.current.component + w.current.tab" class="scroll">
      <section class="source">
        <h3>{{ instance ? w.current.instance : w.current.component || w.plugin.name }}</h3>
        <button v-if="instance" class="link" @click="w.tab('plugin')">
          {{ w.plugin.name }} · {{ w.current.component }} <ArrowUpRight />
        </button>
        <span>{{ w.plugin.distribution.name }} · {{ w.plugin.distribution.version }}</span>
        <code>{{ w.plugin.source }}</code>
        <code v-if="instance">[instances.{{ w.current.instance }}]</code>
      </section>
      <section v-if="instance && Object.keys(instance.options).length">
        <h4>实例选项</h4>
        <div v-for="(value, key) in instance.options" :key="key" class="option">
          <code>{{ key }} = {{ JSON.stringify(value) }}</code>
        </div>
      </section>
      <template v-if="component">
        <template v-for="type in roles" :key="type">
          <section v-if="component[type]?.length">
            <h4>{{ labels[type] }}</h4>
            <div
              v-for="role in component[type]"
              :key="role"
              class="role"
              :class="{
                picked:
                  w.current.point?.port === role &&
                  w.current.tab === 'graph' &&
                  (type === 'resources'
                    ? w.current.point.side === 'export'
                    : type.endsWith('states')
                      ? w.current.point.side === 'state'
                      : w.current.point.side === 'input'),
              }"
            >
              <div class="role-title">
                <strong>{{ role }}</strong>
                <template v-if="instance">
                  <button
                    v-if="type === 'resources'"
                    class="link"
                    @click="w.filter('resource', { name: w.current.instance, port: role, side: 'export' })"
                  >
                    查使用者
                  </button>
                  <template v-else-if="type.endsWith('states')">
                    <button
                      v-if="Object.hasOwn(instance.states, role)"
                      class="link"
                      @click="w.filter('state', { name: w.current.instance, port: role, side: 'state' })"
                    >
                      查地址
                    </button>
                    <small v-else>未绑定</small>
                  </template>
                  <template v-else>
                    <button
                      v-for="{ to, from } in bindings[role]"
                      :key="to.member ?? role"
                      :disabled="!w.index.instances.get(from.name)?.exports.includes(from.port)"
                      class="link"
                      @click="w.openInstance(from.name, 'resource', from)"
                    >
                      {{ to.member ? `${to.member} → ` : '' }}{{ from.name }}.{{ from.port }} <ArrowUpRight />
                    </button>
                    <small v-if="!Object.hasOwn(bindings, role)">未绑定</small>
                  </template>
                </template>
              </div>
              <p>{{ component.role_descriptions?.[type]?.[role] }}</p>
            </div>
          </section>
        </template>
        <template v-for="type in ports" :key="type">
          <section v-if="component[type].length">
            <h4>{{ type === 'slots' ? '插槽' : '插头' }}</h4>
            <div class="role" v-for="key in component[type]" :key="key">
              <button
                v-if="instance"
                class="link"
                @click="
                  w.filter('call', {
                    name: w.current.instance,
                    side: type === 'slots' ? 'slot' : 'plug',
                    port: w.plugin.manifest.definitions[key]!.id,
                  })
                "
              >
                {{ w.plugin.manifest.definitions[key]?.id }}
              </button>
              <code v-else>{{ w.plugin.manifest.definitions[key]?.id }}</code>
              <p>{{ w.plugin.manifest.definitions[key]?.summary }}</p>
            </div>
          </section>
        </template>
      </template>
      <section v-if="instance?.depends_on.length">
        <h4>生命周期 · depends_on</h4>
        <button
          v-for="name in instance.depends_on"
          :key="name"
          class="link role"
          @click="w.openInstance(name, 'dependency')"
        >
          {{ name }}
        </button>
      </section>
    </div>
  </aside>
</template>
