<script setup lang="ts">
import { ref, shallowRef } from 'vue';

import { Download, FileCode2, Save, X } from '@lucide/vue';

import { describe } from '../shared/draft';
import { useWorkspace } from '../shared/workspace';

const w = useWorkspace();
const dialog = ref<HTMLDialogElement>();
const text = ref('');
const error = ref('');
const pending = ref(false);
const reviewed = shallowRef<typeof w.changes>();
const confirming = ref(false);

async function preview() {
  reviewed.value = w.changes;
  confirming.value = false;
  text.value = '';
  error.value = '';
  pending.value = true;
  dialog.value?.showModal();
  try {
    const result = await w.preview();
    text.value = result.toml;
  } catch (error_) {
    error.value = String(error_);
  } finally {
    pending.value = false;
  }
}
async function save() {
  if (!text.value || reviewed.value !== w.changes || !w.canSave) return;
  error.value = '';
  try {
    await w.save();
  } catch (error_) {
    error.value = String(error_);
    confirming.value = false;
  }
}
function download() {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text.value], { type: 'application/toml' }));
  a.download = `${w.snapshot?.bot?.botId ?? w.file}.draft.toml`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
</script>
<template>
  <button class="preview-button" :disabled="pending || !w.changes.length" @click="preview">
    <FileCode2 />{{ w.snapshot?.bot ? '预览并保存' : '预览副本' }}
  </button>
  <dialog ref="dialog" class="preview" aria-label="预览装配副本" @cancel="w.writing && $event.preventDefault()">
    <div class="tools-row">
      <h2>{{ w.snapshot?.bot?.displayName ?? '装配副本' }} · {{ w.changes.length }} 项改动</h2>
      <button :disabled="w.writing" @click="dialog?.close()" aria-label="关闭预览"><X /></button>
    </div>
    <code v-if="w.snapshot?.bot">{{ w.files[w.file] }}</code>
    <div class="diff">
      <p v-for="(item, index) in w.changes" :key="index">{{ describe(item) }}</p>
      <p v-for="message in w.index.problems" :key="message" class="error">{{ message }}</p>
    </div>
    <p v-if="pending">正在核对源文件并生成 TOML…</p>
    <pre v-if="text">{{ text }}</pre>
    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <div v-if="confirming" class="tools-row">
      <h2>确认覆盖 {{ w.snapshot?.bot?.displayName }} 的装配文件？</h2>
      <button :disabled="w.writing" @click="confirming = false">取消</button>
      <button class="preview-button" :disabled="!w.canSave" @click="save">
        <Save />{{ w.writing ? '正在保存…' : '确认保存' }}
      </button>
    </div>
    <div v-else class="tools-row">
      <span v-if="!w.snapshot?.bot">仅下载草稿，未验证运行时兼容性。源文件保持不变。</span>
      <span v-else-if="w.index.problems.length" class="error">请先修复装配问题再保存。</span>
      <span v-else>保存后重新读取装配，不会重启 Bot。</span>
      <button :disabled="!text" class="preview-button" @click="download"><Download />下载 TOML</button>
      <button
        v-if="w.snapshot?.bot"
        :disabled="!text || !w.canSave || reviewed !== w.changes"
        class="preview-button"
        @click="confirming = true"
      >
        <Save />保存装配
      </button>
    </div>
  </dialog>
</template>
