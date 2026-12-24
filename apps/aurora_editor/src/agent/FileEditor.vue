<script setup lang="ts">
import type { AssetFile } from '../shared/plan';

import { computed, onMounted, onUnmounted, ref } from 'vue';

import { Check, FilePenLine, X } from '@lucide/vue';

import { optionSchema } from '../shared/plan';
import { post, useWorkspace } from '../shared/workspace';
import { useAgents } from './store';

type Values = Record<string, boolean | null | number | string>;
const props = defineProps<{ file: AssetFile; name: string }>();
const emit = defineEmits<{ close: [] }>();
const w = useWorkspace();
const generation = w.generation;
const a = useAgents();
const dialog = ref<HTMLDialogElement>();
const revision = ref('');
const error = ref('');
const busy = ref(false);
const saved = ref(false);
const comparing = ref(false);
const confirm = ref<'discard' | 'save'>();
const original = ref<Values>({});
const values = ref<Values>({});
const fields = computed(() => {
  const spec = w.index.instances.get(props.name);
  const schema = spec && optionSchema(spec, w.catalog.get(spec.plugin));
  return Object.entries(props.file.ui.fields).map(([key, field]) => ({
    key,
    ...field,
    type: schema?.properties?.[key]?.type ?? typeof original.value[key],
  }));
});
const changes = computed(() =>
  Object.fromEntries(
    Object.entries(values.value).filter(
      ([key, v]) => v !== original.value[key] && !(v === null && original.value[key] === undefined),
    ),
  ),
);
const dirty = computed(() => Object.keys(changes.value).length > 0);
async function request(save = false) {
  if (busy.value || w.writing || generation !== w.generation) return;
  if (save) w.writing = true;
  busy.value = true;
  error.value = '';
  confirm.value = undefined;
  try {
    const response = await post(`${w.file}/asset`, {
      instance: props.name,
      revision: w.snapshot?.revision,
      ...(save ? { assetRevision: revision.value, changes: changes.value } : {}),
    });
    if (response.status === 413) throw new Error('文件超过大小限制');
    const result = await response.json();
    if (generation !== w.generation) return;
    if (!response.ok || !result.values || !result.revision) throw new Error(result.error ?? '资产请求失败');
    const pending = save ? {} : changes.value;
    comparing.value = !save && dirty.value;
    revision.value = result.revision;
    original.value = result.values;
    values.value = { ...result.values, ...pending };
    saved.value = save;
  } catch (error_) {
    if (generation === w.generation) error.value = error_ instanceof Error ? error_.message : String(error_);
  } finally {
    if (save) w.writing = false;
    busy.value = false;
  }
}
function cancel() {
  if (busy.value) return;
  if (confirm.value) confirm.value = undefined;
  else if (dirty.value) confirm.value = 'discard';
  else dialog.value?.close();
}
function guard(event: BeforeUnloadEvent) {
  if (dirty.value) event.preventDefault();
}
onMounted(() => {
  window.addEventListener('beforeunload', guard);
  dialog.value?.showModal();
  void request();
});
onUnmounted(() => window.removeEventListener('beforeunload', guard));
</script>
<template>
  <dialog
    ref="dialog"
    aria-label="编辑资产文件"
    class="preview file-editor"
    @cancel.prevent="cancel"
    @close="emit('close')"
  >
    <div class="tools-row">
      <h2><FilePenLine />{{ file.ui.fields.system_prompt ? '系统提示词' : file.ui.title }}</h2>
      <button aria-label="关闭文件" :disabled="busy" @click="cancel"><X /></button>
    </div>
    <code>{{ file.path }}</code>
    <p class="file-scope">
      <template v-if="w.snapshot?.bot">{{ w.snapshot.bot.displayName }} · {{ w.snapshot.bot.botId }}<br /></template>
      {{
        file.template
          ? '发行模板 · 影响后续初始化，已有项目配置保持不变'
          : w.file === 'onboarding'
            ? '安装助手示例 · 已初始化的副本保持不变'
            : '项目配置 · 重新加载配置后生效'
      }}
      <br />磁盘装配中的引用 · {{ a.fileUsers(file.path, true).join('、') || '无' }}
      <template v-if="w.changes.length">
        <br />装配草稿中的引用 · {{ a.fileUsers(file.path).join('、') || '无' }}
      </template>
    </p>
    <p v-if="file.ui.description" class="muted">{{ file.ui.description }}</p>
    <form v-if="revision" @submit.prevent="confirm = 'save'">
      <details v-if="comparing" open>
        <summary>磁盘上的最新值 · 下方保留了你修改的字段</summary>
        <pre>{{
          Object.entries(original)
            .map(([key, value]) => `${key} = ${value}`)
            .join('\n') || '未指定'
        }}</pre>
      </details>
      <fieldset :disabled="busy || !!confirm">
        <label v-for="{ key, title, type, widget } in fields" :key="key">
          <b>{{ title || key }}</b>
          <textarea
            v-if="widget === 'textarea'"
            :value="String(values[key] ?? '')"
            @input="values[key] = ($event.target as HTMLTextAreaElement).value"
            spellcheck="false"
            rows="12"
          ></textarea>
          <select v-else-if="type === 'boolean'" v-model="values[key]">
            <option :value="undefined" disabled>未指定</option>
            <option :value="true">开启</option>
            <option :value="false">关闭</option>
          </select>
          <input
            v-else-if="type === 'integer' || type === 'number'"
            type="number"
            :step="type === 'integer' ? 1 : 'any'"
            placeholder="未指定"
            :value="values[key]"
            @input="
              values[key] =
                ($event.target as HTMLInputElement).value === ''
                  ? null
                  : ($event.target as HTMLInputElement).valueAsNumber
            "
          />
          <input v-else v-model="values[key]" type="text" />
        </label>
      </fieldset>
      <div v-if="!confirm" class="tools-row">
        <span role="status">{{
          dirty ? '有未保存的修改' : saved ? '已保存到文件' : '文件修改单独保存，不进入装配草稿'
        }}</span>
        <button type="submit" class="preview-button" :disabled="!dirty || busy">保存文件</button>
      </div>
      <div v-else class="tools-row">
        <strong>{{
          confirm === 'discard' ? '放弃未保存的修改？' : file.template ? '确认覆盖此发行模板？' : '确认写入此文件？'
        }}</strong>
        <button type="button" @click="confirm = undefined">继续编辑</button>
        <button v-if="confirm === 'discard'" type="button" class="error" @click="dialog?.close()">放弃修改</button>
        <button v-else type="button" class="preview-button" @click="request(true)"><Check />确认保存</button>
      </div>
    </form>
    <p v-if="busy" class="muted">{{ revision ? '正在保存…' : '正在读取文件…' }}</p>
    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <button v-if="error" class="quiet" @click="request()">{{ dirty ? '对比磁盘版本' : '重新读取' }}</button>
  </dialog>
</template>
