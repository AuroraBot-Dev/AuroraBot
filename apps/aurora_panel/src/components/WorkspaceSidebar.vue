<script setup lang="ts">
import { useRouter } from 'vue-router';

import { KunButton, KunChatConversationItem } from '@kungal/ui-vue';
import { Check, PanelLeft, Settings } from '@lucide/vue';

import { useConversation } from '../composables/useConversation';
import { statusNames } from '../constants/status';
import { usePreferences } from '../stores/preferences';
import { useWorkbenchStore } from '../stores/workbench';
import BotAvatar from './BotAvatar.vue';
import PixelLandscape from './PixelLandscape.vue';

defineProps<{ hidden: boolean }>();
const emit = defineEmits<{ choose: []; collapse: [] }>();
const router = useRouter();
const store = useWorkbenchStore();
const prefs = usePreferences();
const { recent } = useConversation();
async function jump(key: string) {
  emit('choose');
  store.findOpen = false;
  await router.push('/conversation');
  store.jumpTo = key;
}
</script>
<template>
  <aside :class="{ closed: hidden }" :inert="hidden">
    <header class="brand">
      <img src="../assets/aurora.svg" alt="" />
      <b>Aurora</b>
      <span class="grow"></span>
      <KunButton variant="light" size="sm" is-icon-only aria-label="收起侧栏" @click="emit('collapse')">
        <PanelLeft :size="17" />
      </KunButton>
    </header>
    <div class="side-body">
      <h3>Bot 实例</h3>
      <button
        v-for="(name, index) in store.state.instances"
        :key="name"
        class="instance"
        :aria-pressed="name === store.state.instance"
        :disabled="!store.state.ready"
        @click="
          store.select(name);
          emit('choose');
        "
      >
        <BotAvatar :index="index" />
        <strong :title="name">{{ name }}</strong>
        <Check v-if="name === store.state.instance" :size="15" />
      </button>
      <p v-if="!store.state.instances.length">暂无可用实例</p>
      <div class="divider"></div>
      <h3>最近对话</h3>
      <div class="recent">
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
    <footer class="rail-tools">
      <button class="gear" title="设置 (Ctrl / ⌘ + ,)" @click="store.settings = 'appearance'">
        <Settings :size="17" />
        设置
      </button>
      <button class="connection" title="连接管理" aria-label="连接设置" @click="store.settings = 'connection'">
        <i :class="{ online: store.state.ready }"></i>
        {{ store.state.ready ? '实时同步' : statusNames[store.state.connection] }}
      </button>
    </footer>
  </aside>
</template>
<style scoped>
aside {
  --rail: 246px;

  display: flex;
  flex-shrink: 0;
  flex-direction: column;
  width: var(--rail);
  background: var(--side);
  border-right: 1px solid var(--border);
  transition: margin-left 0.26s cubic-bezier(0.22, 0.75, 0.25, 1);
}

aside.closed {
  margin-left: calc(-1 * var(--rail));
}

.brand {
  display: flex;
  flex: none;
  gap: 10px;
  align-items: center;
  height: 62px;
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
  flex: 1;
  padding: 5px 14px 20px;
  overflow-y: auto;
}

.side-body h3 {
  padding: 12px 12px 9px;
  font-size: 12px;
  font-weight: 500;
  color: var(--muted);
  letter-spacing: 0.02em;
}

.instance {
  display: flex;
  gap: 11px;
  align-items: center;
  width: 100%;
  height: 42px;
  padding: 8px 12px;
  margin-bottom: 2px;
  border-radius: 8px;
}

.instance strong {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 14px;
  font-weight: 500;
  white-space: nowrap;
}

.instance > svg:first-child {
  width: 23px;
  height: 23px;
}

.instance .lucide {
  margin-left: auto;
}

.instance:hover,
.rail-tools button:hover {
  background: var(--hover);
}

.instance[aria-pressed='true'] {
  color: var(--blue);
  background: var(--active);
}

.divider {
  height: 1px;
  margin: 20px 12px 12px;
  background: var(--border);
}

.recent {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 2px;
}

.side-body p {
  padding: 6px 12px;
  font-size: 13px;
  color: var(--sub);
}

.rail-tools {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 3px 14px max(14px, env(safe-area-inset-bottom));
}

.rail-tools button {
  display: flex;
  gap: 9px;
  align-items: center;
  padding: 9px 11px;
  border-radius: 8px;
}

.gear {
  font-size: 14px;
  font-weight: 500;
}

.rail-tools .connection {
  gap: 7px;
  font-size: 12px;
  color: var(--sub);
}

.connection i {
  width: 7px;
  height: 7px;
  background: var(--muted);
  border-radius: 50%;
}

.connection i.online {
  background: #30a273;
}

@media (width <= 1000px) {
  aside {
    --rail: 215px;
  }
}

@media (width < 760px) {
  aside {
    position: fixed;
    inset: 0 auto 0 0;
    z-index: 20;
    width: min(80vw, 280px);
    transition: transform 0.26s cubic-bezier(0.22, 0.75, 0.25, 1);
  }

  aside.closed {
    margin-left: 0;
    transform: translateX(-100%);
  }
}

@media (height <= 635px) {
  .scene {
    display: none;
  }
}
</style>
