<script setup lang="ts">
import { useRouter } from 'vue-router';

import { KunButton, KunChatConversationItem } from '@kungal/ui-vue';
import { Check, PanelLeft, Plus, Settings } from '@lucide/vue';

import { useConversation } from '../composables/useConversation';
import { statusNames } from '../constants/status';
import { usePreferences } from '../stores/preferences';
import { useWorkbenchStore } from '../stores/workbench';
import { botDetails, botName, targetLabel } from '../utils/bot';
import BotAvatar from './BotAvatar.vue';
import PixelLandscape from './PixelLandscape.vue';

defineProps<{ hidden: boolean }>();
const emit = defineEmits<{ choose: []; collapse: [] }>();
const router = useRouter();
const store = useWorkbenchStore();
const prefs = usePreferences();
const { recent } = useConversation();
async function jump(key: string) {
  const targetKey = store.targetKey;
  emit('choose');
  store.findOpen = false;
  await router.push('/conversation');
  if (targetKey !== store.targetKey) return;
  store.jumpTo = key;
}
</script>
<template>
  <aside class="flex shrink-0 flex-col" :class="{ closed: hidden }" :inert="hidden">
    <header class="brand flex flex-none items-center gap-2.5">
      <img src="../assets/aurora.svg" alt="" />
      <b>Aurora</b>
      <span class="flex-1"></span>
      <KunButton variant="light" size="sm" is-icon-only aria-label="收起侧栏" @click="emit('collapse')">
        <PanelLeft :size="17" />
      </KunButton>
    </header>
    <div class="side-body flex-1 overflow-y-auto">
      <div class="bot-heading flex items-center justify-between">
        <h3>Bots</h3>
        <button
          class="icon-action"
          aria-label="添加 Bot"
          title="添加运行中的 Bot"
          @click="store.settings = 'connection'"
        >
          <Plus :size="16" />
        </button>
      </div>
      <button
        v-for="(connection, index) in store.connections"
        :key="connection.url"
        class="bot-option nav-option gap-2.5 px-3 py-2"
        :aria-pressed="connection.url === store.state.url"
        :data-bot-url="connection.url"
        :title="targetLabel(connection)"
        @click="
          store.switchBot(connection.url);
          emit('choose');
        "
      >
        <BotAvatar :index="index" />
        <span class="min-w-0 flex-1">
          <strong>{{ botName(connection) }}</strong>
          <small v-if="connection.bot">{{ connection.bot.bot_id }}</small>
          <small>{{ connection.url }}</small>
          <small>{{ statusNames[connection.connection] }}</small>
        </span>
        <Check v-if="connection.url === store.state.url" :size="15" />
      </button>
      <p v-if="!store.connections.length">添加正在运行的后端以开始交流</p>
      <h3 :title="botDetails(store.state)">当前 Bot 的 Agents</h3>
      <button
        v-for="(name, index) in store.state.instances"
        :key="name"
        class="instance nav-option gap-[11px] px-3 py-2"
        :aria-pressed="name === store.state.instance"
        :title="targetLabel(store.state, name)"
        :disabled="!store.state.ready"
        @click="
          store.select(name);
          emit('choose');
        "
      >
        <BotAvatar :index="index" />
        <strong class="truncate font-medium" :title="name">{{ name }}</strong>
        <Check class="ml-auto" v-if="name === store.state.instance" :size="15" />
      </button>
      <p v-if="!store.state.instances.length">暂无可用实例</p>
      <div class="divider"></div>
      <h3 :title="targetLabel(store.state)">当前 Agent 的最近对话</h3>
      <div class="grid grid-cols-1 gap-0.5">
        <KunChatConversationItem
          v-for="item in recent"
          :key="item.key"
          variant="compact"
          :title="item.title"
          @click="jump(item.key)"
        />
        <p v-if="!recent.length">暂无运行记录</p>
      </div>
    </div>
    <PixelLandscape v-if="prefs.landscape" :night="prefs.dark" />
    <footer class="rail-tools flex items-center justify-between">
      <button class="font-medium" title="设置 (Ctrl / ⌘ + ,)" @click="store.settings = 'appearance'">
        <Settings :size="17" />
        设置
      </button>
      <button class="connection" title="连接管理" aria-label="连接设置" @click="store.settings = 'connection'">
        <i class="rounded-full" :class="{ online: store.state.ready }"></i>
        {{ store.state.ready ? '实时同步' : statusNames[store.state.connection] }}
      </button>
    </footer>
  </aside>
</template>

<style scoped>
aside {
  width: var(--rail-width);
  background: var(--side);
  border-right: 1px solid var(--border);
  transition: margin-left var(--motion-slide) var(--ease-slide);
}

aside.closed {
  margin-left: calc(-1 * var(--rail-width));
}

.brand {
  height: var(--toolbar-height);
  padding: 0 18px 0 22px;
}

.brand b {
  font-size: 21px;
  font-weight: 680;
  letter-spacing: -0.65px;
}

.brand > img {
  width: 31px;
}

.brand button {
  color: var(--sub);
}

.side-body {
  padding: 5px 14px 20px;
}

.side-body h3 {
  padding: 12px 12px 9px;
  font-size: var(--type-caption);
  font-weight: 500;
  color: var(--muted);
  letter-spacing: 0.02em;
}

.side-body p {
  padding: 6px 12px;
  font-size: var(--type-secondary);
  color: var(--sub);
}

.bot-option {
  align-items: flex-start;
}

.bot-option > svg {
  flex: none;
  width: 23px;
  height: 23px;
}

.bot-option strong,
.bot-option small {
  display: block;
  overflow-wrap: anywhere;
}

.bot-option small {
  margin-top: 3px;
  font-size: var(--type-caption);
  color: var(--muted);
}

.instance {
  height: 42px;
}

.instance > svg:first-child {
  width: 23px;
  height: 23px;
}

.divider {
  height: 1px;
  margin: 20px 12px 12px;
  background: var(--border);
}

.rail-tools {
  padding: 3px 14px max(14px, env(safe-area-inset-bottom));
}

.rail-tools button {
  display: flex;
  gap: 9px;
  align-items: center;
  padding: 9px 11px;
  border-radius: var(--radius-control);
}

.rail-tools button:hover {
  background: var(--hover);
}

.rail-tools .connection {
  gap: 7px;
  font-size: var(--type-caption);
  color: var(--sub);
}

.connection i {
  width: 7px;
  height: 7px;
  background: var(--muted);
}

.connection i.online {
  background: var(--online);
}

.is-narrow aside {
  position: fixed;
  inset: 0 auto 0 0;
  z-index: 20;
  width: min(80vw, 280px);
  transition: transform var(--motion-slide) var(--ease-slide);
}

.is-narrow aside.closed {
  margin-left: 0;
  transform: translateX(-100%);
}

@media (height <= 635px) {
  .scene {
    display: none;
  }
}
</style>
