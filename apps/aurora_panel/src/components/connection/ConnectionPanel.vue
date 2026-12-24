<script setup lang="ts">
import { ref, watch } from 'vue';

import { KunButton, KunInput } from '@kungal/ui-vue';
import { Link2, ShieldCheck } from '@lucide/vue';
import { storeToRefs } from 'pinia';

import { useWorkbenchStore } from '../../stores/workbench';
import { botDetails, botName, targetLabel } from '../../utils/bot';

const emit = defineEmits<{ change: [action: () => void] }>();
const store = useWorkbenchStore();
const { connecting, connectionError, connections, state } = storeToRefs(store);
const { cancelConnect, disconnect, disconnectAll, switchBot } = store;
const origin = window.location.origin;
const defaultUrl = import.meta.env.DEV ? 'http://127.0.0.1:10270' : origin;
const endpoint = ref(connections.value.length > 0 ? '' : defaultUrl);
const token = ref('');
const error = ref('');
watch(
  () => state.value.url,
  () => {
    endpoint.value = '';
    token.value = '';
  },
);
watch(
  endpoint,
  () => {
    token.value = '';
  },
  { flush: 'sync' },
);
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
  <div v-if="connections.length" class="connections">
    <h3 class="subheading">已添加的 Bots</h3>
    <button
      v-for="connection in connections"
      :key="connection.url"
      class="nav-option connection-choice"
      :data-bot-url="connection.url"
      :aria-pressed="connection.url === state.url"
      :title="targetLabel(connection)"
      :disabled="connecting"
      @click="emit('change', () => switchBot(connection.url))"
    >
      <strong>{{ botName(connection) }}</strong>
      <small>{{ botDetails(connection) }}</small>
    </button>
    <p class="credential-note">当前：{{ targetLabel(state) }}</p>
  </div>
  <h3 class="subheading">添加运行中的 Bot</h3>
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
    <p v-if="error || connectionError" class="form-error" role="alert">{{ error || connectionError }}</p>
    <div class="action-row">
      <KunButton type="submit" color="primary" :loading="connecting" :disabled="connecting">
        <Link2 :size="17" />
        {{ connecting ? '正在连接…' : '添加并切换' }}
      </KunButton>
      <KunButton
        type="button"
        v-if="state.connection !== 'closed'"
        variant="light"
        v-bind="{ title: `移除 ${targetLabel(state)}` }"
        @click="emit('change', disconnect)"
      >
        断开
      </KunButton>
      <KunButton
        v-if="connecting"
        type="button"
        variant="light"
        v-bind="{ 'data-testid': 'cancel-connect' }"
        @click="cancelConnect()"
      >
        取消添加
      </KunButton>
      <KunButton
        v-if="connections.length > 1 && !connecting"
        type="button"
        variant="light"
        @click="emit('change', disconnectAll)"
      >
        移除全部连接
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
.connection-choice {
  display: block;
  padding: 10px;
  overflow-wrap: anywhere;
}

.connection-choice small {
  display: block;
  font-size: var(--type-caption);
  color: var(--sub);
}

.connections {
  margin-bottom: 20px;
}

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
