<script setup lang="ts">
import { ref } from 'vue';

import { KunButton, KunInput } from '@kungal/ui-vue';
import { Link2, ShieldCheck } from '@lucide/vue';
import { storeToRefs } from 'pinia';

import { useWorkbenchStore } from '../../stores/workbench';

const emit = defineEmits<{ change: [action: () => void] }>();
const store = useWorkbenchStore();
const { connecting, state } = storeToRefs(store);
const { disconnect } = store;
const endpoint = ref(state.value.url || (import.meta.env.DEV ? 'http://127.0.0.1:10270' : window.location.origin));
const token = ref('');
const error = ref('');
const origin = window.location.origin;
function connect() {
  if (connecting.value) return;
  error.value = '';
  try {
    const url = new URL(endpoint.value.trim());
    if (
      !['http:', 'https:'].includes(url.protocol) ||
      url.username ||
      url.password ||
      url.search ||
      url.hash ||
      !['', '/'].includes(url.pathname)
    )
      throw new Error('invalid');
  } catch {
    error.value = '请填写完整的 http(s)://主机:端口，不含路径';
    return;
  }
  if (!token.value.trim()) {
    error.value = '请输入访问令牌';
    return;
  }
  emit('change', () =>
    store.connect(endpoint.value.trim(), () => {
      const credential = token.value;
      token.value = '';
      return credential;
    }),
  );
}
</script>

<template>
  <form class="connection-form" @submit.prevent="connect">
    <KunInput
      :model-value="endpoint"
      v-bind="{ 'data-testid': 'endpoint', autocomplete: 'url' }"
      @update:model-value="endpoint = String($event)"
      label="API 地址"
      :disabled="connecting"
      placeholder="http://127.0.0.1:10270"
    />
    <KunInput
      :model-value="token"
      v-bind="{ 'data-testid': 'token', autocomplete: 'off' }"
      @update:model-value="token = String($event)"
      label="访问令牌"
      type="password"
      :disabled="connecting"
      placeholder="输入令牌"
    />
    <p class="credential-note">
      <ShieldCheck :size="17" />
      令牌仅用于本次连接
    </p>
    <p v-if="error" class="form-error" role="alert">{{ error }}</p>
    <div class="action-row">
      <KunButton type="submit" color="primary" :loading="connecting" :disabled="connecting">
        <Link2 :size="17" />
        {{ connecting ? '正在连接…' : '连接' }}
      </KunButton>
      <KunButton type="button" v-if="state.connection !== 'closed'" variant="light" @click="emit('change', disconnect)">
        断开
      </KunButton>
    </div>
  </form>
  <p v-if="state.notice" class="workspace-notice" role="status">{{ state.notice }}</p>
  <details class="connection-origin">
    <summary>来源配置</summary>
    <p>
      后端需允许：
      <code>{{ origin }}</code>
    </p>
  </details>
</template>
<style scoped>
.connection-form {
  display: grid;
  gap: 18px;
}

.credential-note {
  display: flex;
  gap: 8px;
  align-items: center;
  font-size: var(--type-secondary);
}

.connection-origin {
  margin-top: 20px;
}

.connection-origin code {
  overflow-wrap: anywhere;
}
</style>
