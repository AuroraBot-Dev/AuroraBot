<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue';

import { KunButton } from '@kungal/ui-vue';
import { ArrowDown, ChevronRight, History, Link2, Square } from '@lucide/vue';

import AssistantMessage from '../components/conversation/AssistantMessage.vue';
import MessageComposer from '../components/conversation/MessageComposer.vue';
import MessageSearch from '../components/conversation/MessageSearch.vue';
import SubmissionMessage from '../components/conversation/SubmissionMessage.vue';
import { useAutoScroll } from '../composables/useAutoScroll';
import { useConversation } from '../composables/useConversation';
import { useWorkbenchStore } from '../stores/workbench';
import { targetLabel, targetName } from '../utils/bot';

const store = useWorkbenchStore();
const { busy, current, groups, history, pending } = useConversation();
const feed = ref<HTMLElement>();

const filter = ref('');
const term = computed(() => (store.findOpen ? filter.value.trim() : ''));
const historyOpen = ref(false);
const historyText = computed(() => (historyOpen.value ? JSON.stringify(history.value, null, 2) : ''));
const { follow, following, onScroll } = useAutoScroll(feed, () => groups.value);
const conversationKey = computed(() => store.targetKey);
watch(conversationKey, () => {
  historyOpen.value = false;
  filter.value = '';
  store.findOpen = false;
  follow();
});
watch(
  () => store.findOpen,
  (open) => {
    if (!open) filter.value = '';
  },
);
watch(
  () => store.jumpTo,
  async (key) => {
    if (!key) return;
    const targetKey = store.targetKey;
    await nextTick();
    if (targetKey !== store.targetKey) return;
    const target = [...(feed.value?.querySelectorAll<HTMLElement>('.run-group') ?? [])].find(
      (element) => element.dataset.run === key,
    );
    target?.scrollIntoView({ block: 'start' });
    onScroll();
    store.jumpTo = undefined;
  },
  { flush: 'post' },
);
async function toggleHistory(event: Event) {
  historyOpen.value = (event.currentTarget as HTMLDetailsElement).open;
  await nextTick();
  onScroll();
}
</script>
<template>
  <section class="conversation-page flex min-h-0 flex-1 flex-col" aria-label="交流工作区">
    <Transition name="find">
      <MessageSearch v-if="store.findOpen" v-model="filter" :feed="feed" @close="store.findOpen = false" />
    </Transition>
    <div
      ref="feed"
      class="conversation-feed min-h-0 flex-1 overflow-y-auto overscroll-contain"
      @scroll.passive="onScroll"
      @toggle.capture="onScroll"
    >
      <div class="reading-column">
        <details v-if="history.length" :key="conversationKey" class="mt-5" @toggle="toggleHistory">
          <summary>
            <ChevronRight :size="14" />
            <History :size="16" />
            已保存的上下文 · {{ history.length }} 条
          </summary>
          <pre v-if="historyOpen">{{ historyText }}</pre>
        </details>
        <div v-if="!groups.length && !pending.length" class="welcome grid justify-items-center gap-4.5 text-center">
          <img src="../assets/aurora.svg" width="48" alt="" />
          <h1>{{ store.state.ready ? `和 ${store.state.instance} 开始对话` : '开始对话' }}</h1>
          <KunButton v-if="!store.state.ready" variant="flat" color="primary" @click="store.settings = 'connection'">
            <Link2 :size="17" />
            连接 Aurora
            <ChevronRight :size="16" />
          </KunButton>
        </div>
        <section
          v-for="group in groups"
          :key="`${conversationKey}/${group.key}`"
          class="run-group"
          :data-run="group.key"
          aria-label="运行记录"
        >
          <div class="run-status wrap-anywhere">
            <span :title="targetLabel(store.state)"
              >{{ targetName(store.state) }} · 运行 {{ group.id.slice(0, 8) }}</span
            >
            <KunButton
              v-if="group.session === store.state.session && group.messages.some((item) => item.status === 'accepted')"
              size="sm"
              variant="light"
              color="warning"
              :disabled="!store.state.ready || store.state.cancelling"
              @click="store.cancel(group.id)"
            >
              <Square :size="12" />
              停止
            </KunButton>
          </div>
          <SubmissionMessage
            v-for="message in group.messages"
            :key="`${conversationKey}/${message.request.request_id}`"
            v-bind="message"
            :term="term"
            @retry="store.retry(message)"
          />

          <AssistantMessage
            v-for="activity in group.activities"
            :key="activity.execution"
            :activity="activity"
            :term="term"
          />
        </section>
        <SubmissionMessage
          v-for="message in pending"
          :key="message.request.request_id"
          v-bind="message"
          :term="term"
          @retry="store.retry(message)"
        />
      </div>
    </div>
    <div class="composer-dock reading-column relative flex-none">
      <button
        v-if="!following"
        type="button"
        class="follow-latest absolute grid place-items-center rounded-full"
        aria-label="回到最新"
        title="回到最新"
        @click="follow"
      >
        <ArrowDown :size="15" />
      </button>
      <div v-if="current?.status === 'running' && typeof current.run_id === 'string'" class="run-status">
        <span :title="targetLabel(store.state)">{{ targetName(store.state) }} 正在运行</span>
        <KunButton
          size="sm"
          variant="light"
          color="warning"
          :disabled="!store.state.ready || store.state.cancelling"
          :loading="store.state.cancelling"
          @click="store.cancel(String(current.run_id))"
        >
          <Square :size="13" />
          停止运行
        </KunButton>
      </div>

      <MessageComposer :key="conversationKey" :busy="busy" @sent="follow" />
    </div>
  </section>
</template>

<style scoped>
.welcome {
  margin: clamp(30px, 12vh, 140px) auto;
}

.welcome h1 {
  font-size: 22px;
  font-weight: 550;
  overflow-wrap: anywhere;
}

.conversation-feed {
  scrollbar-gutter: stable both-edges;
}

.reading-column {
  width: 100%;
  max-width: var(--reading-width);
  padding-inline: var(--reading-gutter);
  margin-inline: auto;
}

.run-group {
  padding-block: 24px 8px;
}

.run-status {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  justify-content: center;
  margin-bottom: 16px;
  font-size: var(--type-caption);
  color: var(--muted);
  overflow-wrap: anywhere;
}

.composer-dock {
  padding-block: 23px 22px;
}

.composer-dock::before {
  position: absolute;
  inset: -15px 0 100%;
  pointer-events: none;
  content: '';
  background: linear-gradient(to top, var(--paper), transparent);
}

.follow-latest {
  top: 3px;
  left: 50%;
  z-index: 1;
  width: var(--control-size);
  height: var(--control-size);
  color: var(--sub);
  background: var(--paper);
  border: 1px solid var(--border);
  box-shadow: 0 2px 7px #10182712;
  transform: translateX(-50%);
}

.follow-latest:hover {
  color: var(--accent);
  border-color: var(--accent);
}

.is-narrow .conversation-feed {
  scrollbar-gutter: auto;
}

.is-narrow .composer-dock {
  padding-bottom: calc(12px + env(safe-area-inset-bottom));
}

@media (height <= 490px) {
  .composer-dock {
    padding-top: 12px;
  }

  .follow-latest {
    top: -4px;
  }
}
</style>
