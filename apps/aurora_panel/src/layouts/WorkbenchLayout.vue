<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue';
import { RouterView, useRoute, useRouter } from 'vue-router';

import { KunButton, KunTab } from '@kungal/ui-vue';
import { Braces, Clock, MessagesSquare, Moon, PanelLeft, RefreshCw, Search, Sun } from '@lucide/vue';

import SettingsDialog from '../components/settings/SettingsDialog.vue';
import WorkspaceSidebar from '../components/WorkspaceSidebar.vue';
import { usePreferences } from '../stores/preferences';
import { useWorkbenchStore } from '../stores/workbench';
import { targetLabel } from '../utils/bot';

const route = useRoute();
const router = useRouter();
const store = useWorkbenchStore();
const prefs = usePreferences();
const drawer = ref(false);
const folded = ref(false);
const hidden = computed(() => (prefs.narrow ? !drawer.value : folded.value));
const tabs = [
  { value: 'conversation', textValue: '交流', iconView: MessagesSquare },
  { value: 'autonomy', textValue: '自主行为', iconView: Clock },
  { value: 'state', textValue: '公开状态', iconView: Braces },
];
function toggleSidebar() {
  if (prefs.narrow) drawer.value = !drawer.value;
  else folded.value = !folded.value;
}
function shortcuts(event: KeyboardEvent) {
  if (event.isComposing || store.settings) return;
  if (event.key === 'Escape') {
    if (drawer.value) drawer.value = false;
    else store.findOpen = false;
  }
  if (!event.ctrlKey && !event.metaKey) return;
  if (event.key === ',') {
    event.preventDefault();
    store.settings = 'appearance';
  } else if (event.key.toLowerCase() === 'f' && route.name === 'conversation') {
    event.preventDefault();
    drawer.value = false;
    store.findOpen = true;
  }
}
watch([() => prefs.narrow, () => route.name, () => store.settings, () => store.targetKey], () => {
  drawer.value = false;
  store.findOpen = false;
});
onMounted(() => window.addEventListener('keydown', shortcuts));
onUnmounted(() => window.removeEventListener('keydown', shortcuts));
</script>
<template>
  <div class="workbench flex h-dvh overflow-hidden" :class="{ 'is-narrow': prefs.narrow }">
    <Transition name="fade"><div v-if="drawer" class="veil fixed inset-0" @click="drawer = false"></div></Transition>
    <WorkspaceSidebar :hidden="hidden" @collapse="toggleSidebar" @choose="drawer = false" />
    <main class="relative flex min-w-0 flex-1 flex-col" :inert="drawer" :class="{ searching: store.findOpen }">
      <header class="toolbar flex flex-none items-center">
        <div class="panel-toggle flex items-center overflow-hidden" :class="{ visible: hidden }" :inert="!hidden">
          <KunButton variant="light" size="sm" is-icon-only aria-label="打开侧栏" @click="toggleSidebar">
            <PanelLeft :size="18" />
          </KunButton>
        </div>
        <KunTab
          :model-value="String(route.name)"
          :items="tabs"
          variant="underlined"
          color="primary"
          :size="prefs.narrow ? 'sm' : 'md'"
          @update:model-value="(name) => router.push({ name })"
        >
          <template #tab="{ item }">
            <span :data-testid="`nav-${item.value}`" class="tabtext flex items-center gap-2 font-medium">
              <component v-if="item.value !== 'autonomy' || !prefs.narrow" :is="item.iconView" :size="16" />
              {{ item.textValue }}
            </span>
          </template>
        </KunTab>
        <span class="flex-1"></span>
        <KunButton
          v-if="route.name === 'conversation'"
          variant="light"
          size="sm"
          is-icon-only
          v-bind="{ title: '查找消息 (Ctrl / ⌘ + F)' }"
          aria-label="查找消息"
          @click="store.findOpen = true"
        >
          <Search :size="18" />
        </KunButton>
        <KunButton
          v-if="!prefs.narrow"
          variant="light"
          size="sm"
          is-icon-only
          v-bind="{ title: '核对后端状态' }"
          aria-label="核对后端状态"
          :disabled="store.state.connection !== 'connected'"
          @click="store.refresh()"
        >
          <RefreshCw :size="16" />
        </KunButton>
        <KunButton
          variant="light"
          size="sm"
          is-icon-only
          v-bind="{ title: '切换主题' }"
          aria-label="切换主题"
          @click="prefs.theme = prefs.dark ? 'light' : 'dark'"
        >
          <component :is="prefs.dark ? Sun : Moon" :size="17" />
        </KunButton>
      </header>
      <div v-if="store.state.url" class="target-context" role="status">{{ targetLabel(store.state) }}</div>
      <div v-if="store.state.notice" class="workspace-notice" role="status">{{ store.state.notice }}</div>
      <div v-if="!store.state.ready && store.state.url" class="workspace-notice" role="status">
        连接未就绪，显示上次同步内容。
      </div>
      <RouterView v-slot="{ Component }">
        <KeepAlive :max="2"><component :is="Component" /></KeepAlive>
      </RouterView>
    </main>
    <SettingsDialog v-if="store.settings" :initial="store.settings" @close="store.settings = undefined" />
  </div>
</template>

<style scoped>
.panel-toggle {
  width: 0;
  margin-right: calc(-1 * var(--toolbar-gap));
  opacity: 0;
  transition:
    width var(--motion-slide) var(--ease-slide),
    opacity var(--motion-standard),
    margin-right var(--motion-slide);
}

.panel-toggle.visible {
  width: var(--control-size);
  margin-right: 0;
  opacity: 1;
}

.panel-toggle button {
  flex: none;
}

.toolbar {
  gap: var(--toolbar-gap);
  height: var(--toolbar-height);
  padding-inline: 26px;
  border-bottom: var(--toolbar-rule) solid var(--border);
}

.toolbar > button {
  color: var(--sub);
}

.veil {
  z-index: 18;
  background: #10151f55;
}

.is-narrow .toolbar {
  padding-inline: 10px;
}

.is-narrow .tabtext {
  gap: 5px;
  font-size: var(--type-body);
}
</style>
