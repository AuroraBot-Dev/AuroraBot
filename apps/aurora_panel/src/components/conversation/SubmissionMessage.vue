<script setup lang="ts">
import type { Submission } from '../../types/workbench';

import { KunButton } from '@kungal/ui-vue';

import { statusNames } from '../../constants/status';
import { useWorkbenchStore } from '../../stores/workbench';
import MessageText from './MessageText.vue';
defineProps<Submission & { term: string }>();
defineEmits<{ retry: [] }>();
const store = useWorkbenchStore();
</script>

<template>
  <article class="message user-message">
    <div class="message-body">
      <div class="message-byline">
        <strong>你</strong>
        <span>{{ statusNames[status] }}</span>
      </div>
      <div v-if="request.text" class="message-text user-bubble"><MessageText :text="request.text" :term="term" /></div>
      <ul v-if="request.files?.length" aria-label="已发送附件">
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
.user-message {
  display: flex;
  justify-content: flex-end;
  margin-bottom: 20px;
}

.message-body {
  max-width: 84%;
  overflow-wrap: anywhere;
}

.message-byline {
  display: flex;
  gap: 8px;
  justify-content: flex-end;
  margin-bottom: 6px;
  font-size: 12px;
  color: var(--muted);
}

.user-bubble {
  width: fit-content;
  padding: 11px 17px;
  margin-left: auto;
  font-size: 15px;
  line-height: 1.75;
  white-space: pre-wrap;
  background: var(--bubble);
  border-radius: 15px 15px 4px;
}

ul {
  margin-top: 5px;
  font-size: 13px;
  color: var(--sub);
  text-align: right;
}

@media (width<760px) {
  .message-body {
    max-width: 92%;
  }

  .user-bubble {
    padding: 10px 14px;
    font-size: 14px;
  }
}
</style>
