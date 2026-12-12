<script setup lang="ts">
import { computed, nextTick, ref } from 'vue';

import { KunTextarea } from '@kungal/ui-vue';
import { ArrowUp, FileText, Maximize2, Minimize2, Paperclip, X } from '@lucide/vue';

import { usePreferences } from '../../stores/preferences';
import { useWorkbenchStore } from '../../stores/workbench';
const props = defineProps<{ busy: boolean }>();
const emit = defineEmits<{ sent: [] }>();
const store = useWorkbenchStore();
const prefs = usePreferences();
const expanded = ref(false);
const field = ref<InstanceType<typeof KunTextarea>>();
const picker = ref<HTMLInputElement>();
const ready = computed(
  () =>
    store.state.ready &&
    !props.busy &&
    !store.readingFiles &&
    (store.draft.trim().length > 0 || store.files.length > 0),
);
const modifier = navigator.platform.includes('Mac') ? '⌘ Enter' : 'Ctrl + Enter';
const shortcut = computed(() => (prefs.send === 'enter' ? 'Enter' : modifier));
async function submit() {
  await nextTick();
  if (!ready.value || !store.submit()) return;
  expanded.value = false;
  emit('sent');
  field.value?.focus();
}
function keydown(event: KeyboardEvent) {
  if (!(event.target instanceof HTMLTextAreaElement) || event.isComposing || event.keyCode === 229) return;
  if (event.key === 'Escape' && expanded.value) expanded.value = false;
  if (event.key !== 'Enter' || event.shiftKey || event.altKey) return;
  if (prefs.send === 'modifier' && !event.ctrlKey && !event.metaKey) return;
  event.preventDefault();
  if (!event.repeat) void submit();
}

async function selectFiles(event: Event) {
  const input = event.target as HTMLInputElement;
  await store.addFiles([...(input.files ?? [])]);
  input.value = '';
}
</script>
<template>
  <form
    class="composer"
    :class="{ expanded }"
    :style="{ '--rows': prefs.rows }"
    @submit.prevent="submit"
    @keydown="keydown"
  >
    <div class="attachments" v-if="store.files.length" aria-label="待发送附件">
      <button
        type="button"
        v-for="(file, index) in store.files"
        :key="index"
        :disabled="store.readingFiles"
        :aria-label="`移除附件 ${file.name}`"
        @click="store.removeFile(index)"
      >
        <FileText :size="14" />
        <span>{{ file.name }}</span>
        <X :size="13" />
      </button>
    </div>
    <KunTextarea
      :key="prefs.rows"
      v-model="store.draft"
      ref="field"
      :disabled="!store.state.ready"
      :placeholder="store.state.ready ? `给 ${store.state.instance} 发消息…` : '请先连接 Aurora'"
      aria-label="发送给 Bot 的消息"
      :rows="prefs.rows"
      auto-grow
      max-height="min(28dvh,208px)"
      resize="none"
    />
    <div class="writing-bar">
      <input
        ref="picker"
        type="file"
        hidden
        multiple
        aria-label="选择附件"
        accept=".png,.jpg,.jpeg,.gif,.webp,.pdf,.txt,.md,.csv,.json"
        @change="selectFiles"
      />
      <button
        type="button"
        aria-label="添加附件"
        title="添加附件"
        :disabled="!store.state.ready || store.readingFiles"
        @click="picker?.click()"
      >
        <Paperclip :size="18" />
      </button>
      <button
        type="button"
        :aria-label="expanded ? '收起输入框' : '展开输入框'"
        :title="expanded ? '收起输入框' : '展开输入框'"
        @click="
          expanded = !expanded;
          field?.focus();
        "
      >
        <component :is="expanded ? Minimize2 : Maximize2" :size="16" />
      </button>
      <span class="grow"></span>
      <small v-if="store.draft.length > 150">{{ [...store.draft].length }} 字</small>
      <small class="send-hint">{{ shortcut }} 发送</small>
      <button type="submit" class="send" :disabled="!ready" :title="`${shortcut} 发送`" aria-label="发送消息">
        <ArrowUp :size="19" :stroke-width="2.3" />
      </button>
    </div>
  </form>
</template>
<style scoped>
.composer {
  padding: 12px 11px 9px;
  background: color-mix(in srgb, var(--quiet) 62%, var(--paper));
  border: 1px solid color-mix(in srgb, var(--ink) 13%, transparent);
  border-radius: 17px;
  transition:
    border-color 0.2s,
    background 0.2s,
    box-shadow 0.2s;
}

.composer:focus-within {
  background: var(--paper);
  border-color: color-mix(in srgb, var(--blue) 62%, var(--paper));
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--blue) 7%, transparent);
}

.composer :deep(textarea),
.composer :deep(textarea:focus) {
  display: block;
  width: 100%;
  min-height: min(calc(var(--rows) * 24px), 25dvh);
  max-height: min(28dvh, 208px);
  padding: 0 5px;
  font: inherit;
  font-size: 15px;
  line-height: 24px;
  color: var(--ink);
  resize: none;
  outline: none !important;
  background: transparent !important;
  border: 0;
  border-radius: 0;
  box-shadow: none !important;
  transition: min-height 0.18s;
}

.composer.expanded :deep(textarea) {
  min-height: min(47dvh, 495px);
  max-height: min(47dvh, 495px) !important;
  overflow: auto !important;
}

@supports (field-sizing: content) {
  .composer :deep(textarea) {
    height: auto !important;
    overflow-y: auto !important;
    field-sizing: content;
  }
}

.composer :deep(textarea::placeholder) {
  color: var(--muted);
}

.writing-bar,
.composer button,
.attachments {
  display: flex;
  align-items: center;
}

.writing-bar {
  gap: 4px;
  margin-top: 6px;
  color: var(--sub);
}

.writing-bar button {
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: 9px;
}

.writing-bar button:not(.send):hover,
.attachments button:hover {
  color: var(--ink);
  background: var(--border);
}

.writing-bar small {
  margin-right: 8px;
  font-size: 12px;
  color: var(--muted);
}

.writing-bar .send {
  color: var(--color-primary-foreground);
  background: var(--color-primary);
  border-radius: 50%;
  transition:
    background 0.18s,
    color 0.18s;
}

.writing-bar .send:disabled {
  color: var(--blue);
  cursor: default;
  background: color-mix(in srgb, var(--blue) 13%, var(--paper));
}

.writing-bar .send:enabled:hover {
  filter: brightness(1.08);
}

.attachments {
  gap: 6px;
  padding: 1px 4px 10px;
  overflow: auto;
}

.attachments button {
  flex: none;
  gap: 6px;
  padding: 6px 9px;
  font-size: 12px;
  color: var(--sub);
  background: var(--paper);
  border: 1px solid var(--border);
  border-radius: 7px;
}

.attachments span {
  max-width: 160px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

@media (max-width: 759px) {
  .composer {
    padding: 10px 9px 7px;
  }

  .composer :deep(textarea) {
    font-size: 16px;
  }

  .writing-bar {
    margin-top: 4px;
  }

  .send-hint {
    display: none;
  }
}

@media (max-height: 490px) {
  .composer :deep(textarea) {
    min-height: min(46px, 14dvh);
  }

  .composer.expanded :deep(textarea) {
    min-height: 32dvh;
  }
}
</style>
