<script setup lang="ts">
import { onMounted, onUnmounted, ref, watch } from 'vue';

import { KunInput } from '@kungal/ui-vue';
import { ChevronDown, ChevronUp, Search, X } from '@lucide/vue';
const props = defineProps<{ feed?: HTMLElement }>();
defineEmits<{ close: [] }>();
const filter = defineModel<string>({ required: true });
const searchField = ref<InstanceType<typeof KunInput>>();
const cursor = ref(0);
const count = ref(0);
let marks: HTMLElement[] = [];
function locate(offset = 0) {
  const feed = props.feed;
  if (!feed || marks.length === 0) return;
  marks[cursor.value]?.classList.remove('hit');
  cursor.value = (cursor.value + offset + marks.length) % marks.length;
  const target = marks[cursor.value];
  if (!target) return;
  target.classList.add('hit');
  const box = target.getBoundingClientRect();
  const viewport = feed.getBoundingClientRect();
  if (box.top < viewport.top + 14 || box.bottom > viewport.bottom - 14)
    feed.scrollTop += box.top - viewport.top - viewport.height * 0.38;
}
function refresh(reset = false) {
  const previous = marks[cursor.value];
  marks = [...(props.feed?.querySelectorAll('mark') ?? [])];
  count.value = marks.length;
  if (!reset && previous && marks.includes(previous)) {
    cursor.value = marks.indexOf(previous);
    return;
  }
  previous?.classList.remove('hit');
  const top = props.feed?.getBoundingClientRect().top ?? 0;
  cursor.value = Math.max(
    0,
    marks.findIndex((mark) => mark.getBoundingClientRect().top >= top),
  );
  locate();
}
function enter(event: KeyboardEvent) {
  if (!event.isComposing && event.target instanceof HTMLInputElement) {
    event.preventDefault();
    locate(event.shiftKey ? -1 : 1);
  }
}
const observer = new MutationObserver(() => refresh());
onMounted(() => {
  if (props.feed) observer.observe(props.feed, { childList: true, subtree: true });
  searchField.value?.focus();
});
onUnmounted(() => observer.disconnect());
watch(filter, () => refresh(true), { flush: 'post' });
</script>
<template>
  <div class="find" role="search" @keydown.enter="enter">
    <div class="field">
      <KunInput
        ref="searchField"
        :model-value="filter"
        @update:model-value="filter = String($event)"
        aria-label="查找这段对话"
        size="sm"
        placeholder="查找这段对话"
        is-clearable
      >
        <template #prefix><Search :size="15" /></template>
      </KunInput>
    </div>
    <span aria-live="polite">{{ filter.trim() ? (count ? `${cursor + 1} / ${count}` : '无结果') : '' }}</span>
    <button :disabled="!count" aria-label="上一处" @click="locate(-1)"><ChevronUp :size="17" /></button>
    <button :disabled="!count" aria-label="下一处" @click="locate(1)"><ChevronDown :size="17" /></button>
    <button aria-label="关闭查找" @click="$emit('close')"><X :size="17" /></button>
  </div>
</template>
<style scoped>
.find {
  position: absolute;
  inset: 0 20px auto auto;
  z-index: 3;
  display: flex;
  gap: 3px;
  align-items: center;
  width: min(385px, calc(100% - 40px));
  height: 61px;
  color: var(--sub);
  background: var(--paper);
}

.find .field {
  flex: 1;
  min-width: 0;
}

.find > span {
  min-width: 46px;
  margin-inline: 4px;
  font: 12px var(--mono);
  text-align: center;
  white-space: nowrap;
}

.find > button {
  display: grid;
  place-items: center;
  width: 30px;
  height: 32px;
  border-radius: 7px;
}

.find > button:hover:not(:disabled) {
  color: var(--ink);
  background: var(--quiet);
}

.find > button:disabled {
  cursor: default;
  opacity: 0.38;
}

.find-enter-active,
.find-leave-active {
  transition:
    opacity 0.14s,
    transform 0.18s ease-out;
}

.find-enter-from,
.find-leave-to {
  opacity: 0;
  transform: translateX(10px);
}

@media (width <=930px) {
  .find {
    inset-inline: 16px;
    width: auto;
  }
}

@media (width <760px) {
  .find {
    inset-inline: 10px;
    height: 53px;
  }

  .find > span {
    font-size: 11px;
  }
}
</style>
