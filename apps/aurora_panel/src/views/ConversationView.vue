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

const store = useWorkbenchStore();
const { busy, current, groups, history, pending } = useConversation();
const feed = ref<HTMLElement>();

const filter = ref('');
const term = computed(() => (store.findOpen ? filter.value.trim() : ''));
const historyOpen = ref(false);
const historyText = computed(() => (historyOpen.value ? JSON.stringify(history.value, null, 2) : ''));
const { follow, following, onScroll } = useAutoScroll(feed, () => groups.value);
const conversationKey = computed(() => JSON.stringify([store.state.url, store.state.instance]));
watch(conversationKey, () => {
  historyOpen.value = false;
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
    await nextTick();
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
  <section class="conversation-page" aria-label="交流工作区">
    <Transition name="find">
      <MessageSearch v-if="store.findOpen" v-model="filter" :feed="feed" @close="store.findOpen = false" />
    </Transition>
    <div ref="feed" class="conversation-feed" @scroll.passive="onScroll" @toggle.capture="onScroll">
      <div class="reading">
        <details v-if="history.length" :key="conversationKey" class="saved-context" @toggle="toggleHistory">
          <summary>
            <ChevronRight :size="14" />
            <History :size="16" />
            已保存的上下文 · {{ history.length }} 条
          </summary>
          <pre v-if="historyOpen">{{ historyText }}</pre>
        </details>
        <div v-if="!groups.length && !pending.length" class="welcome">
          <img src="../assets/aurora.svg" width="48" alt="" />
          <h1>{{ store.state.ready ? `和 ${store.state.instance} 开始对话` : '开始对话' }}</h1>
          <KunButton v-if="!store.state.ready" variant="flat" color="primary" @click="store.settings = 'connection'">
            <Link2 :size="17" />
            连接 Aurora
            <ChevronRight :size="16" />
          </KunButton>
        </div>
        <section v-for="group in groups" :key="group.key" class="run-group" :data-run="group.key" aria-label="运行记录">
          <div class="run-divider">
            <span>运行 {{ group.id.slice(0, 8) }}</span>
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
            :key="message.request.request_id"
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
    <div class="composer-dock">
      <button
        v-if="!following"
        type="button"
        class="follow-latest"
        aria-label="回到最新"
        title="回到最新"
        @click="follow"
      >
        <ArrowDown :size="15" />
      </button>
      <div v-if="current?.status === 'running' && typeof current.run_id === 'string'" class="running-bar">
        <span>Aurora 正在运行</span>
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
.conversation-page {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-height: 0;
}

.welcome {
  display: grid;
  gap: 18px;
  justify-items: center;
  margin: clamp(30px, 12vh, 140px) auto;
  text-align: center;
}

.welcome h1 {
  font-size: 22px;
  font-weight: 550;
  overflow-wrap: anywhere;
}

.conversation-feed {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  scrollbar-gutter: stable both-edges;
  overscroll-behavior: contain;
}

.reading,
.composer-dock {
  width: 100%;
  max-width: 812px;
  padding: 0 36px;
  margin: 0 auto;
}

.saved-context {
  margin-top: 20px;
}

.run-group {
  padding-block: 24px 8px;
}

.run-divider,
.running-bar {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: center;
  margin-bottom: 16px;
  font-size: 12px;
  color: var(--muted);
}

.composer-dock {
  position: relative;
  flex: none;
  padding-top: 23px;
  padding-bottom: 22px;
}

.composer-dock::before {
  position: absolute;
  inset: -15px 0 100%;
  pointer-events: none;
  content: '';
  background: linear-gradient(to top, var(--paper), transparent);
}

.follow-latest {
  position: absolute;
  top: 3px;
  left: 50%;
  z-index: 1;
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  color: var(--sub);
  background: var(--paper);
  border: 1px solid var(--border);
  border-radius: 50%;
  box-shadow: 0 2px 7px #10182712;
  transform: translateX(-50%);
}

.follow-latest:hover {
  color: var(--blue);
  border-color: var(--blue);
}

@media (width<=1000px) {
  .reading,
  .composer-dock {
    padding-inline: 24px;
  }
}

@media (width<760px) {
  .conversation-feed {
    scrollbar-gutter: auto;
  }

  .reading,
  .composer-dock {
    padding-inline: 16px;
  }

  .composer-dock {
    padding-bottom: calc(12px + env(safe-area-inset-bottom));
  }
}

@media (height<=490px) {
  .composer-dock {
    padding-top: 12px;
  }

  .follow-latest {
    top: -4px;
  }
}
</style>
