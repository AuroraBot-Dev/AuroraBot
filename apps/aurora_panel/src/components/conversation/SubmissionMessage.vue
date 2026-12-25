<script setup lang="ts">
import type { Submission } from '../../types/workbench';

import { KunButton } from '@kungal/ui-vue';

import { statusNames } from '../../constants/status';
import { useWorkbenchStore } from '../../stores/workbench';
import { targetLabel, targetName } from '../../utils/bot';
import MessageText from './MessageText.vue';
defineProps<Submission & { term: string }>();
defineEmits<{ retry: [] }>();
const store = useWorkbenchStore();
</script>

<template>
  <article :data-bot-url="store.state.url" class="user-message mb-5 flex justify-end">
    <div class="message-body wrap-anywhere">
      <div class="message-byline muted mb-1.5 flex flex-wrap justify-end gap-2">
        <strong :title="targetLabel(store.state, request.instance_id)"
          >你 → {{ targetName(store.state, request.instance_id) }}</strong
        >
        <span>{{ statusNames[status] }}</span>
      </div>
      <div v-if="request.text" class="user-bubble ml-auto w-fit whitespace-pre-wrap">
        <MessageText :text="request.text" :term="term" />
      </div>
      <ul class="mt-1.25 text-right" v-if="request.files?.length" aria-label="已发送附件">
        <li v-for="(file, index) in request.files" :key="index">{{ file.name }}</li>
      </ul>
      <p v-if="error" class="form-error" role="status">{{ error }}</p>
      <div v-if="['uncertain', 'missing'].includes(status)" class="action-row">
        <KunButton size="sm" variant="light" :disabled="!store.state.ready" @click="store.refresh()">
          核对状态
        </KunButton>
        <KunButton
          size="sm"
          variant="flat"
          :disabled="!store.state.ready || request.session_id !== store.state.session"
          @click="$emit('retry')"
        >
          用原请求重试
        </KunButton>
      </div>
    </div>
  </article>
</template>

<style scoped>
.message-body {
  max-width: 84%;
}

.message-byline {
  font-size: var(--type-caption);
}

.user-bubble {
  padding: 11px 17px;
  font-size: var(--message-size);
  line-height: 1.75;
  background: var(--bubble);
  border-radius: 15px 15px 4px;
}

ul {
  font-size: var(--type-secondary);
  color: var(--sub);
}

.is-narrow .message-body {
  max-width: 92%;
}

.is-narrow .user-bubble {
  padding: 10px 14px;
}
</style>
