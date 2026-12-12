<script setup lang="ts">
import type { Submission } from '../../types/workbench';

import { KunButton } from '@kungal/ui-vue';
import { UserRound } from '@lucide/vue';

import { statusNames } from '../../constants/status';
import { useWorkbenchStore } from '../../stores/workbench';

defineProps<Submission>();
defineEmits<{ retry: [] }>();
const store = useWorkbenchStore();
</script>

<template>
  <article class="message user-message">
    <span class="message-avatar user-avatar"><UserRound :size="18" /></span>
    <div class="message-body">
      <div class="message-byline">
        <strong>你</strong><span>{{ statusNames[status] }}</span>
      </div>
      <div v-if="request.text" class="message-text user-bubble">{{ request.text }}</div>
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
