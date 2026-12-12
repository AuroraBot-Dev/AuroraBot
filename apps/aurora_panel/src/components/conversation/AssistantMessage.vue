<script setup lang="ts">
import type { Activity } from '../../types/workbench';

import { RouterLink } from 'vue-router';

import { Braces, ChevronRight, SquareTerminal } from '@lucide/vue';

import { BOT } from '../../constants/bot';
import { useWorkbenchStore } from '../../stores/workbench';
import BotAvatar from '../BotAvatar.vue';
import CopyButton from '../CopyButton.vue';
import MessageText from './MessageText.vue';
defineProps<{ activity: Activity; term: string }>();
const store = useWorkbenchStore();
</script>
<template>
  <article class="assistant-message">
    <BotAvatar :index="store.state.instances.indexOf(activity.instance)" />
    <div class="answer">
      <div class="meta">
        <b>{{ activity.instance }}</b>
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
      <div class="quick">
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
  display: flex;
  gap: 14px;
  align-items: flex-start;
  margin-top: 24px;
}

.assistant-message > svg {
  width: 32px;
  height: 32px;
}

.answer {
  min-width: 0;
  padding-top: 3px;
  overflow-wrap: anywhere;
}

.meta {
  display: flex;
  gap: 10px;
  align-items: baseline;
  margin-bottom: 8px;
  line-height: 25px;
}

.meta b {
  font-size: 15px;
  font-weight: 600;
}

.answer p {
  margin: 4px 0;
  font-size: 15px;
  line-height: 1.92;
  white-space: pre-wrap;
}

.quick {
  display: flex;
  gap: 4px;
  margin: 8px 0 0 -6px;
  color: var(--muted);
}

.quick :is(button, a) {
  display: flex;
  gap: 4px;
  align-items: center;
  padding: 6px;
  font-size: 12px;
  border-radius: 6px;
}

.quick :is(button, a):hover {
  color: var(--blue);
  background: var(--hover);
}

@media (width<760px) {
  .assistant-message {
    gap: 9px;
    margin-top: 18px;
  }

  .assistant-message > svg {
    width: 25px;
    height: 25px;
  }

  .meta {
    margin-bottom: 6px;
    line-height: 21px;
  }

  .answer {
    padding-top: 0;
  }

  .answer p {
    font-size: 14px;
    line-height: 1.85;
  }

  .quick {
    margin-top: 5px;
  }
}
</style>
