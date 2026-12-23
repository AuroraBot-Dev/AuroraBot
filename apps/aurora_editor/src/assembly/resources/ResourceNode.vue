<script setup lang="ts">
import { computed } from 'vue';

import { Box, GripHorizontal } from '@lucide/vue';
import { Handle, Position } from '@xyflow/vue';

import { binding, inputs } from '../../shared/draft';
import { declaration } from '../../shared/plan';
import { useWorkspace } from '../../shared/workspace';

const props = defineProps<{ name: string }>();
const w = useWorkspace();
const spec = computed(() => w.index.instances.get(props.name));
const info = computed(() => {
  const entry = spec.value && w.catalog.get(spec.value.plugin);
  return entry ? declaration(entry).title : spec.value?.component;
});
</script>
<template>
  <div v-if="spec" class="resource-card" :class="{ chosen: w.current.instance === name }">
    <div class="resource-heading">
      <Box />
      <div>
        <b>{{ name }}</b
        ><span>{{ info }}</span>
      </div>
      <GripHorizontal />
    </div>
    <div class="sockets">
      <div>
        <div
          v-for="role in inputs(spec)"
          :key="role"
          class="socket"
          :class="{ filled: binding(spec, role), required: spec.contract.inputs?.includes(role) }"
        >
          <Handle :id="role" type="target" :position="Position.Left" />
          <span :title="role">{{ role }}</span>
        </div>
        <div v-for="map in spec.contract.resource_maps" :key="map" class="socket map">
          <span>{{ map }} [映射]</span>
          <Handle :id="`map:${map}`" type="target" :position="Position.Left" :is-connectable="false" />
        </div>
      </div>
      <div>
        <div class="socket outlet" v-for="role in spec.exports" :key="role">
          <span :title="role">{{ role }}</span>
          <Handle :id="role" type="source" :position="Position.Right" />
        </div>
      </div>
      <small v-if="!spec.exports.length && !inputs(spec).length && !spec.contract.resource_maps?.length"
        >无资源端口</small
      >
    </div>
  </div>
</template>
