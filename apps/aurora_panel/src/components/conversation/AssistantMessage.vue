<script setup lang="ts">
import type { Activity } from '../../types/workbench';

import { RouterLink } from 'vue-router';

import { Braces, ChevronRight, SquareTerminal } from '@lucide/vue';

import { BOT } from '../../constants/bot';
import { useWorkbenchStore } from '../../stores/workbench';
import { targetLabel, targetName } from '../../utils/bot';
import BotAvatar from '../BotAvatar.vue';
import CopyButton from '../CopyButton.vue';
import MessageText from './MessageText.vue';
defineProps<{ activity: Activity; term: string }>();
const store = useWorkbenchStore();
</script>
<template>
  <article class="assistant-message flex items-start">
    <BotAvatar :index="store.state.instances.indexOf(activity.instance)" />
    <div class="answer min-w-0 wrap-anywhere">
      <div class="meta flex items-baseline gap-2.5">
        <b :title="targetLabel(store.state, activity.instance)">{{ targetName(store.state, activity.instance) }}</b>
      </div>
      <details v-if="activity.reasoning">
        <summary>
          <ChevronRight :size="14" />
          思考过程
        </summary>
        <pre>{{ activity.reasoning }}</pre>
      </details>
      <details v-if="activity.tools.length">
        <summary>
          <ChevronRight :size="14" />
          <SquareTerminal :size="15" />
          工具活动 · {{ activity.tools.length }} 项
        </summary>
        <h3>调用</h3>
        <pre>{{ JSON.stringify(activity.tools, null, 2) }}</pre>
        <h3>结果</h3>
        <pre>{{ JSON.stringify(activity.results, null, 2) }}</pre>
      </details>
      <p v-if="activity.text"><MessageText :text="activity.text" :term="term" /></p>
      <p v-else-if="!activity.tools.length" class="muted">等待模型输出…</p>
      <div class="quick flex gap-1">
        <CopyButton v-if="activity.text" :text="activity.text" compact label="复制回复" />
        <RouterLink title="查看运行状态" aria-label="查看运行状态" :to="{ name: 'state', query: { id: BOT.run } }">
          <Braces :size="16" />
        </RouterLink>
      </div>
    </div>
  </article>
</template>

<style scoped>
.assistant-message {
  gap: 14px;
  margin-top: var(--message-gap);
}

.assistant-message > svg {
  width: var(--control-size);
  height: var(--control-size);
}

.answer {
  padding-top: 3px;
}

.meta {
  margin-bottom: 8px;
  font-size: var(--type-message);
  line-height: 25px;
}

.meta b {
  font-weight: 600;
}

.answer p {
  margin: 4px 0;
  font-size: var(--message-size);
  line-height: 1.92;
  white-space: pre-wrap;
}

.quick {
  margin: 8px 0 0 -6px;
  color: var(--muted);
}

.quick :is(button, a) {
  display: flex;
  gap: 4px;
  align-items: center;
  padding: 6px;
  font-size: var(--type-caption);
  border-radius: var(--radius-md);
}

.quick :is(button, a):hover {
  color: var(--accent);
  background: var(--hover);
}

.is-narrow .assistant-message {
  gap: 9px;
}

.is-narrow .assistant-message > svg {
  width: 25px;
  height: 25px;
}

.is-narrow .meta {
  margin-bottom: 6px;
  line-height: 21px;
}

.is-narrow .answer {
  padding-top: 0;
}

.is-narrow .answer p {
  line-height: 1.85;
}

.is-narrow .quick {
  margin-top: 5px;
}
</style>
