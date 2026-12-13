<script setup lang="ts">
import { ref } from 'vue';

import { Download, FileCode2, X } from '@lucide/vue';

import { describe } from './draft';
import { useWorkspace } from './workspace';

const w = useWorkspace();
const dialog = ref<HTMLDialogElement>();
const text = ref('');
const error = ref('');
const pending = ref(false);

async function preview() {
  const file = w.file;
  const revision = w.snapshot?.revision;
  const changes = w.changes;
  text.value = '';
  error.value = '';
  pending.value = true;
  dialog.value?.showModal();
  try {
    const response = await fetch(`/__editor/${file}/preview`, {
      method: 'POST',
      headers: { 'X-Aurora-Editor': '1', 'Content-Type': 'application/json' },
      body: JSON.stringify({ revision, changes }),
    });
    if (response.status === 413) throw new Error('草稿超过预览大小限制');
    const result = await response.json();
    if (!response.ok || !result.toml) throw new Error(result.error ?? '无法生成装配副本');
    if (file !== w.file || revision !== w.snapshot?.revision || changes !== w.changes)
      throw new Error('草稿已变更，请重新预览');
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
