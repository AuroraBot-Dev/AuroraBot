<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue';

import { KunTextarea } from '@kungal/ui-vue';
import { ArrowUp, FileText, Maximize2, Minimize2, Paperclip, X } from '@lucide/vue';

import { usePreferences } from '../../stores/preferences';
import { useWorkbenchStore } from '../../stores/workbench';
import { targetLabel, targetName } from '../../utils/bot';
const props = defineProps<{ busy: boolean }>();
const emit = defineEmits<{ sent: [] }>();
const store = useWorkbenchStore();
const prefs = usePreferences();
const expanded = ref(false);
const nativeSizing = globalThis.CSS?.supports?.('field-sizing', 'content') ?? false;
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

// KunTextarea 按 scrollHeight 记录高度，展开期间的最小高度会计入测量值。
if (!nativeSizing) {
  watch(
    expanded,
    (open) => {
      const input = field.value?.textareaRef;
      if (open || !input) return;
      input.style.height = 'auto';
      input.style.height = `${input.scrollHeight}px`;
    },
    { flush: 'post' },
  );
}

async function submit() {
  const target = store.targetKey;
  await nextTick();
  if (target !== store.targetKey || !ready.value || !store.submit()) return;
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
    <p v-if="store.state.url" class="composer-target muted mb-2 wrap-anywhere" :title="targetLabel(store.state)">
      发送至 {{ targetName(store.state) }}
    </p>
    <div class="attachments flex items-center gap-1.5 overflow-auto" v-if="store.files.length" aria-label="待发送附件">
      <button
        type="button"
        class="flex flex-none items-center gap-1.5"
        v-for="(file, index) in store.files"
        :key="index"
        :disabled="store.readingFiles"
        :aria-label="`移除附件 ${file.name}`"
        @click="store.removeFile(index)"
      >
        <FileText :size="14" />
        <span class="truncate">{{ file.name }}</span>
        <X :size="13" />
      </button>
    </div>
    <KunTextarea
      :key="prefs.rows"
      v-model="store.draft"
      ref="field"
      :disabled="!store.state.ready"
      :placeholder="store.state.ready ? `给 ${targetName(store.state)} 发消息…` : '请先连接 Aurora'"
      aria-label="发送给 Bot 的消息"
      :rows="prefs.rows"
      class="composer-input"
      :class="{ 'native-sizing': nativeSizing }"
      :auto-grow="!nativeSizing"
      resize="none"
    />
    <div class="writing-bar flex items-center gap-1">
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
      <span class="flex-1"></span>
      <small v-if="store.draft.length > 150">{{ [...store.draft].length }} 字</small>
      <small class="send-hint">{{ shortcut }} 发送</small>
      <button
        type="submit"
        class="send rounded-full"
        :disabled="!ready"
        :title="`${shortcut} 发送`"
        aria-label="发送消息"
      >
        <ArrowUp :size="19" :stroke-width="2.3" />
      </button>
    </div>
  </form>
</template>

<style scoped>
.composer-target {
  font-size: var(--type-caption);
}

.composer {
  --input-line-height: 24px;
  --input-font-size: var(--type-message);
  --input-min-height: min(calc(var(--rows) * var(--input-line-height)), 25dvh);
  --input-max-height: min(28dvh, 208px);

  padding: 12px 11px 9px;
  background: color-mix(in srgb, var(--quiet) 62%, var(--paper));
  border: 1px solid color-mix(in srgb, var(--ink) 13%, transparent);
  border-radius: var(--radius-surface);
  transition:
    border-color var(--motion-fade),
    background var(--motion-fade),
    box-shadow var(--motion-fade);
}

.composer:focus-within {
  background: var(--paper);
  border-color: color-mix(in srgb, var(--accent) 62%, var(--paper));
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--accent) 7%, transparent);
}

.composer.expanded {
  --input-max-height: min(47dvh, 495px);
  --input-min-height: var(--input-max-height);
}

.writing-bar {
  margin-top: 6px;
  color: var(--sub);
}

.writing-bar button {
  display: grid;
  place-items: center;
  width: var(--control-size);
  height: var(--control-size);
}

.writing-bar button:not(.send) {
  border-radius: var(--radius-control);
}

.writing-bar button:not(.send):hover,
.attachments button:hover {
  color: var(--ink);
  background: var(--border);
}

.writing-bar small {
  margin-right: 8px;
  font-size: var(--type-caption);
  color: var(--muted);
}

.send {
  color: var(--color-primary-foreground);
  background: var(--color-primary);
  transition:
    background var(--motion-standard),
    color var(--motion-standard);
}

.send:disabled {
  color: var(--accent);
  cursor: default;
  background: color-mix(in srgb, var(--accent) 13%, var(--paper));
}

.send:enabled:hover {
  filter: brightness(1.08);
}

.attachments {
  padding: 1px 4px 10px;
}

.attachments button {
  padding: 6px 9px;
  font-size: var(--type-caption);
  color: var(--sub);
  background: var(--paper);
  border: 1px solid var(--border);
  border-radius: var(--radius-control);
}

.attachments span {
  max-width: 160px;
}

.is-narrow .composer {
  --input-font-size: 16px;

  padding: 10px 9px 7px;
}

.is-narrow .writing-bar {
  margin-top: 4px;
}

.is-narrow .send-hint {
  display: none;
}

@media (height <= 490px) {
  .composer {
    --input-min-height: min(46px, 14dvh);
  }

  .composer.expanded {
    --input-min-height: 32dvh;
  }
}
</style>
