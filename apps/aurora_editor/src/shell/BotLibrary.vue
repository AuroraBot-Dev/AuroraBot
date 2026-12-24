<script setup lang="ts">
import type { Bot } from '../shared/plan';

import { onMounted, ref, shallowRef } from 'vue';

import { Bot as BotIcon, ChevronRight, CodeXml, Plus, RefreshCw } from '@lucide/vue';

import { post, useWorkspace } from '../shared/workspace';

defineProps<{ labels: Record<string, string> }>();
const w = useWorkspace();
const bots = shallowRef<Bot[]>([]);
const presets = ref<string[]>([]);
const files = ref<Record<string, string>>({});
const loading = ref(false);
const error = ref('');
const createError = ref('');
const displayName = ref('');
const preset = ref('');

async function refresh() {
  if (loading.value || w.writing) return;
  loading.value = true;
  error.value = '';
  createError.value = '';
  try {
    const response = await post('bots');
    const data = await response.json();
    files.value = data.files ?? {};
    presets.value = data.presets ?? [];
    if (!presets.value.includes(preset.value)) preset.value = presets.value[0] ?? '';
    if (!response.ok || data.error || !Array.isArray(data.bots)) throw new Error(data.error ?? '无法读取 Bot 列表');
    bots.value = data.bots;
  } catch (error_) {
    error.value = String(error_);
  } finally {
    loading.value = false;
  }
}

async function create() {
  if (loading.value || w.writing || !displayName.value.trim() || !preset.value) return;
  createError.value = '';
  w.writing = true;
  let bot: Bot;
  try {
    const response = await post('bots/create', { displayName: displayName.value, preset: preset.value });
    const data = await response.json();
    if (!response.ok || data.error || !data.bot?.botId) throw new Error(data.error ?? '无法创建 Bot');
    bot = data.bot;
  } catch (error_) {
    createError.value = String(error_);
    return;
  } finally {
    w.writing = false;
  }
  void w.load(`bot/${bot.botId}`);
}

onMounted(refresh);
</script>

<template>
  <main class="library scroll">
    <div class="library-content">
      <section aria-labelledby="bots-title">
        <div class="tools-row">
          <h1 id="bots-title">我的 Bots</h1>
          <button :disabled="loading || w.writing" @click="refresh"><RefreshCw />刷新列表</button>
        </div>
        <p class="muted">选择一个 Bot，编辑它的工作流程、资产与装配。</p>
        <p v-if="loading" class="library-message" role="status">正在读取 Bot 列表…</p>
        <p v-else-if="error" class="library-message error" role="alert">{{ error }}</p>
        <div v-else-if="!bots.length" class="library-message">
          <BotIcon />
          <h2>还没有 Bot</h2>
          <p class="muted">在右侧为第一个 Bot 取名并选择预设。</p>
        </div>
        <div v-else class="bot-list">
          <button v-for="bot in bots" :key="bot.botId" :disabled="w.writing" @click="w.load(`bot/${bot.botId}`)">
            <span class="mark"><BotIcon /></span>
            <span
              ><b>{{ bot.displayName }}</b
              ><code>{{ bot.botId }}</code></span
            >
            <ChevronRight />
          </button>
        </div>
      </section>
      <form @submit.prevent="create">
        <h2>新建 Bot</h2>
        <label
          >显示名
          <input v-model="displayName" placeholder="输入 Bot 名称" required :disabled="w.writing" />
        </label>
        <label
          >初始预设
          <select v-model="preset" :disabled="loading || w.writing" required>
            <option v-for="key in presets" :key="key" :value="key">{{ labels[key] ?? key }}</option>
          </select>
        </label>
        <p class="muted">在独立目录中初始化配置与装配，不会启动 Bot。</p>
        <p v-if="createError" class="error" role="alert">{{ createError }}</p>
        <button type="submit" class="preview-button" :disabled="loading || w.writing || !preset || !displayName.trim()">
          <Plus />{{ w.writing ? '正在创建…' : '创建并进入' }}
        </button>
      </form>
      <details>
        <summary><CodeXml />开发入口</summary>
        <p class="muted">装配仅支持下载副本。编辑预设的资产文件会直接修改发行模板。</p>
        <div>
          <button
            v-for="(path, key) in files"
            :key="key"
            :title="path"
            :disabled="w.writing || loading"
            @click="w.load(key)"
          >
            {{ labels[key] ?? path }}
          </button>
          <button :disabled="w.writing || loading" @click="w.load('catalog')">仅浏览插件库</button>
        </div>
      </details>
    </div>
  </main>
</template>

<style scoped>
.library {
  background: var(--fog);
}

.library-content {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 340px;
  gap: 36px 56px;
  align-items: start;
  max-width: 1140px;
  padding: clamp(32px, 6vh, 72px) 48px;
  margin: auto;
  overflow-wrap: anywhere;
}

h1 {
  font-size: 28px;
}

h2 {
  font-size: 18px;
}

.tools-row button,
details button {
  padding: 7px 10px;
  font-size: 13px;
  color: var(--blue);
}

.library-message,
.bot-list,
form {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 14px;
}

.library-message,
.bot-list {
  margin-top: 22px;
}

.library-message {
  padding: 54px 24px;
  text-align: center;
}

.library-message svg {
  width: 38px;
  height: 38px;
  margin: 0 auto 12px;
  color: var(--blue);
}

.bot-list {
  padding: 6px;
}

.bot-list button {
  gap: 16px;
  width: 100%;
  padding: 14px;
  border-radius: 10px;
}

.bot-list code {
  display: block;
  color: var(--hint);
}

.bot-list button > svg {
  margin-left: auto;
  color: var(--hint);
}

form,
label {
  display: grid;
  gap: 7px;
}

form {
  gap: 16px;
  padding: 24px;
}

input,
select {
  width: 100%;
  min-width: 0;
  max-width: none;
  padding: 9px 12px;
  background: var(--fog);
  border: 1px solid var(--line);
  border-radius: 7px;
}

form button {
  justify-content: center;
  min-height: 40px;
}

details {
  grid-column: 1 / -1;
  padding-top: 18px;
  border-top: 1px solid var(--line);
}

summary {
  width: fit-content;
  padding: 5px;
  color: var(--hint);
}

summary::after {
  content: '›';
}

details[open] summary::after {
  transform: rotate(90deg);
}

details p {
  margin: 8px 5px;
}

details div {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
</style>
