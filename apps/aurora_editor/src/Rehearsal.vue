<script setup lang="ts">
import { computed, ref } from 'vue';

import { Play, X } from '@lucide/vue';

import { useWorkspace } from './workspace';

interface Frame {
  execution_id: string;
  instance_id: string;
  parent_execution_id: null | string;
  run_id: string;
  status: 'completed' | 'failed';
}
const props = defineProps<{ owner: string; slotId: string }>();
const w = useWorkspace();
const dialog = ref<HTMLDialogElement>();
const fail = ref('');
const error = ref('');
const pending = ref(false);
const frames = ref<Frame[]>([]);
const calls = computed(() => w.callsFor(props.owner, props.slotId));
const root = computed(() => frames.value.find((frame) => frame.parent_execution_id === null));
const rows = computed(() =>
  calls.value.map(({ plug, priority }) => ({
    ...plug,
    priority,
    frame: frames.value.find(
      (f) => f.parent_execution_id === root.value?.execution_id && f.instance_id === plug.instance,
    ),
  })),
);
function open() {
  fail.value = '';
  frames.value = [];
  error.value = '';
  dialog.value?.showModal();
}
async function run() {
  error.value = '';
  frames.value = [];
  pending.value = true;
  try {
    const result = await w.preview({ owner: props.owner, fail: fail.value || null });
    frames.value = result.frames;
  } catch (error_) {
    error.value = String(error_);
  } finally {
    pending.value = false;
  }
}
</script>
<template>
  <button class="active" :disabled="pending || !calls.length" @click="open"><Play />串行试排</button>
  <Teleport to="body">
    <dialog ref="dialog" class="preview rehearsal" aria-label="串行试排">
      <div class="tools-row">
        <h2>串行试排 · {{ owner }}</h2>
        <button aria-label="关闭试排" @click="dialog?.close()"><X /></button>
      </div>
      <p>按草稿运行 Serial。每个直接子调用都用模拟函数替代，不启动业务插件。</p>
      <div class="tools-row">
        <label
          >模拟失败
          <select
            v-model="fail"
            :disabled="pending"
            @change="
              frames = [];
              error = '';
            "
          >
            <option value="">全部正常</option>
            <option v-for="{ plug } in calls" :key="plug.instance" :value="plug.instance">{{ plug.instance }}</option>
          </select>
        </label>
        <button :disabled="pending" class="preview-button" @click="run">
          <Play />{{ pending ? '试排中…' : '运行试排' }}
        </button>
      </div>
      <p v-if="error" class="error">{{ error }}</p>
      <section class="trace scroll">
        <details v-for="row in rows" :key="row.instance" :class="{ skipped: root && !row.frame }">
          <summary>
            <small>{{ row.priority }}</small
            ><b>{{ row.instance }}</b
            ><code :title="row.id">{{ row.id }}</code>
            <strong v-if="row.frame" :class="{ error: row.frame.status === 'failed' }">{{
              row.frame.status === 'failed' ? '模拟失败' : '已完成'
            }}</strong>
            <small v-else>{{ root ? '未执行' : '待试排' }}</small>
          </summary>
          <pre v-if="row.frame">{{ JSON.stringify(row.frame, null, 2) }}</pre>
          <p v-else>尚无调用帧</p>
        </details>
      </section>
      <details v-if="root" class="trace">
        <summary>
          <strong :class="{ error: root.status === 'failed' }">{{
            root.status === 'failed' ? '序列中断' : '序列完成'
          }}</strong
          >查看根调用帧
        </summary>
        <pre>{{ JSON.stringify(root, null, 2) }}</pre>
      </details>
      <p v-else>试排后展开步骤可查看 ctx 调用帧。结果仅适用于本次模拟。</p>
    </dialog>
  </Teleport>
</template>
<style scoped>
.rehearsal {
  width: min(720px, 90vw);
}

.rehearsal p {
  margin-block: 12px;
}

.trace.scroll {
  max-height: 44vh;
  margin-block: 14px;
  background: var(--fog);
  border-radius: 8px;
}

.trace summary {
  gap: 12px;
  padding: 10px;
  border-bottom: 1px solid var(--line);
}

.trace summary::before {
  color: var(--hint);
  content: '›';
}

.trace[open] > summary::before,
.trace details[open] summary::before {
  transform: rotate(90deg);
}

.trace summary code {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 12px;
  color: var(--hint);
  white-space: nowrap;
}

.trace strong:not(.error) {
  color: var(--teal);
}

.trace pre {
  margin: 0;
  overflow-wrap: anywhere;
}

.trace .skipped {
  opacity: 0.65;
}
</style>
