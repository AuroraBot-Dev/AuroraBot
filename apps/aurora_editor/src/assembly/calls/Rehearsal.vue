<script lang="ts">
export interface Frame {
  execution_id: string;
  instance_id: string;
  parent_execution_id: null | string;
  run_id: string;
  status: 'completed' | 'failed';
}
</script>
<script setup lang="ts">
import { computed, ref, watch } from 'vue';

import { Play, X } from '@lucide/vue';

import { useWorkspace } from '../../shared/workspace';

const props = defineProps<{ owner: string; slotId: string }>();
const emit = defineEmits<{ inspect: [frame: Frame] }>();
const frames = defineModel<Frame[]>({ required: true });
const w = useWorkspace();
const fail = ref('');
const error = ref('');
const pending = ref(false);
const calls = computed(() => w.callsFor(props.owner, props.slotId));
const root = computed(() => frames.value.find((frame) => frame.parent_execution_id === null));
watch([() => w.changes, fail], () => {
  frames.value = [];
  error.value = '';
  if (!calls.value.some((c) => c.plug.instance === fail.value)) fail.value = '';
});
async function run() {
  const changes = w.changes;
  const source = w.portRequest;
  const current = () => changes === w.changes && source === w.portRequest;
  error.value = '';
  frames.value = [];
  pending.value = true;
  try {
    const result = await w.preview({ owner: props.owner, fail: fail.value || null });
    if (current()) frames.value = result.frames;
  } catch (error_) {
    if (current()) error.value = String(error_);
  } finally {
    pending.value = false;
  }
}
</script>
<template>
  <div class="trial">
    <label
      >模拟失败
      <select v-model="fail" :disabled="pending">
        <option value="">全部正常</option>
        <option v-for="{ plug } in calls" :key="plug.instance" :value="plug.instance">{{ plug.instance }}</option>
      </select>
    </label>
    <button :disabled="pending || !calls.length" class="preview-button" @click="run">
      <Play />{{ pending ? '试排中…' : '串行试排' }}
    </button>
    <template v-if="root">
      <button
        class="trial-result"
        :class="{ error: root.status === 'failed' }"
        title="查看根调用帧"
        @click="emit('inspect', root)"
      >
        {{ root.status === 'failed' ? '序列中断' : '序列完成' }}
      </button>
      <button aria-label="清除试排结果" @click="frames = []"><X /></button>
    </template>
    <small v-else>仅模拟直接子调用</small>
    <p v-if="error" class="error">{{ error }}</p>
  </div>
</template>
