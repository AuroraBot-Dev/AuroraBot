<script setup lang="ts">
import { computed } from 'vue';

import { ArrowUpRight, ScanEye } from '@lucide/vue';

import Options from '../shared/Options.vue';
import ResourceSelect from '../shared/ResourceSelect.vue';
import { useWorkspace } from '../shared/workspace';
const w = useWorkspace();
const editing = computed(() => !!w.instance);
const instance = computed(() => w.instance);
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
    <div v-if="w.plugin" :key="w.current.instance + w.current.plugin + w.current.component" class="scroll">
      <section class="source">
        <h3>{{ instance ? w.current.instance : w.current.component || w.plugin.name }}</h3>
        <button v-if="instance" class="link" @click="w.openPlugin(w.plugin.name)">
          {{ w.plugin.name }} · {{ w.current.component }} <ArrowUpRight />
        </button>
        <span v-if="!editing">{{ w.plugin.distribution.name }} · {{ w.plugin.distribution.version }}</span>
        <code v-if="!editing">{{ w.plugin.source }}</code>
      </section>
      <Options v-if="instance" :name="w.current.instance" />
      <template v-if="component">
        <template v-for="type in roles" :key="type">
          <details
            v-if="component[type]?.length"
            :open="!editing || (!w.ports && ['inputs', 'optional_inputs', 'resource_maps', 'resources'].includes(type))"
          >
            <summary>
              {{ labels[type] }}<small>{{ component[type]?.length }}</small>
            </summary>
            <div
              v-for="role in component[type]"
              :key="role"
              class="role"
              :class="{
                picked:
                  w.current.point?.port === role &&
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
                    @click="w.inspect({ name: w.current.instance, port: role, side: 'export' })"
                  >
                    查使用者
                  </button>
                  <template v-else-if="type.endsWith('states')">
                    <button
                      v-if="Object.hasOwn(instance.states, role)"
                      class="link"
                      @click="w.inspect({ name: w.current.instance, port: role, side: 'state' })"
                    >
                      查地址
                    </button>
                    <small v-else>未绑定</small>
                  </template>
                  <ResourceSelect v-else-if="type !== 'resource_maps'" :port="role" :name="w.current.instance" />
                  <template v-else>
                    <button
                      v-for="{ to, from } in bindings[role]"
                      :key="to.member ?? role"
                      :disabled="!w.index.instances.get(from.name)?.exports.includes(from.port)"
                      class="link"
                      @click="w.locate(from.name)"
                    >
                      {{ to.member ? `${to.member} → ` : '' }}{{ from.name }}.{{ from.port }} <ArrowUpRight />
                    </button>
                    <small v-if="!Object.hasOwn(bindings, role)">未绑定</small>
                  </template>
                </template>
              </div>
              <p>{{ component.role_descriptions?.[type]?.[role] }}</p>
            </div>
          </details>
        </template>
        <template v-for="type in ports" :key="type">
          <details v-if="component[type].length" :open="w.ports">
            <summary>
              {{ type === 'slots' ? '插槽' : '插头' }}<small>{{ component[type].length }}</small>
            </summary>
            <div class="role" v-for="key in component[type]" :key="key">
              <button
                v-if="instance"
                class="link"
                @click="
                  w.inspect({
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
          </details>
        </template>
      </template>
      <details v-if="instance?.depends_on.length">
        <summary>
          前置依赖 <small>{{ instance.depends_on.length }}</small>
        </summary>
        <button v-for="name in instance.depends_on" :key="name" class="link role" @click="w.locate(name)">
          {{ name }}
        </button>
      </details>
    </div>
  </aside>
</template>
