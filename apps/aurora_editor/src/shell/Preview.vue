<script setup lang="ts">
import { ref } from 'vue';

import { Download, FileCode2, X } from '@lucide/vue';

import { describe } from '../shared/draft';
import { useWorkspace } from '../shared/workspace';

const w = useWorkspace();
const dialog = ref<HTMLDialogElement>();
const text = ref('');
const error = ref('');
const pending = ref(false);

async function preview() {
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
function download() {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text.value], { type: 'application/toml' }));
  a.download = `${w.file}.draft.toml`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
</script>
<template>
  <button class="preview-button" :disabled="pending || !w.changes.length" @click="preview">
    <FileCode2 />预览副本
  </button>
  <dialog ref="dialog" class="preview" aria-label="预览装配副本">
    <div class="tools-row">
      <h2>装配副本 · {{ w.changes.length }} 项改动</h2>
      <button @click="dialog?.close()" aria-label="关闭预览"><X /></button>
    </div>
    <div class="diff">
      <p v-for="(item, index) in w.changes" :key="index">{{ describe(item) }}</p>
      <p v-for="message in w.problems" :key="message" class="error">{{ message }}</p>
    </div>
    <p v-if="pending">正在核对源文件并生成 TOML…</p>
    <p v-if="error" class="error">{{ error }}</p>
    <pre v-if="text">{{ text }}</pre>
    <div class="tools-row">
      <span>仅下载草稿，未验证运行时兼容性。源文件保持不变。</span>
      <button :disabled="!text" class="preview-button" @click="download"><Download />下载 TOML</button>
    </div>
  </dialog>
</template>
