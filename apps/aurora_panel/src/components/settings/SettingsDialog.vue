<script setup lang="ts">
import type { Section, SettingsFile } from './catalog';

import { computed, onMounted, ref, watch } from 'vue';

import { KunButton, KunInput, KunTab } from '@kungal/ui-vue';
import { ChevronLeft, ChevronRight, FileCode2, Folder, Info, LockKeyhole, RotateCcw, Search, X } from '@lucide/vue';

import { usePreferences } from '../../stores/preferences';
import { useWorkbenchStore } from '../../stores/workbench';
import { targetLabel } from '../../utils/bot';
import ConnectionPanel from '../connection/ConnectionPanel.vue';
import AppearanceSettings from './AppearanceSettings.vue';
import { searchSection, settingsSections } from './catalog';
import ConfigurationFields from './ConfigurationFields.vue';
import DiscardDialog from './DiscardDialog.vue';
import { fieldError, patchToml } from './toml';
import { changedFields, useConfiguration } from './useConfiguration';

import './settings.css';

const props = defineProps<{ initial: 'appearance' | 'connection' }>();
const emit = defineEmits<{ close: [] }>();
const prefs = usePreferences();
const store = useWorkbenchStore();
const modal = ref<HTMLDialogElement>();
const search = ref('');
const menu = ref(prefs.narrow && props.initial === 'appearance');
const sectionId = ref<string>(props.initial);
const active = ref<SettingsFile>();
const review = ref(false);
const raw = ref(false);
const pending = ref<{ action: () => void; message: string }>();
const { files, status, current, dirty, error, saving, restart, reread, save } = useConfiguration(active);
const groups = computed(() => settingsSections(files.value));
const sections = computed<Section[]>(() => groups.value.flatMap((group) => group.items));
const section = computed(() => sections.value.find((item) => item.id === sectionId.value));
const results = computed(() =>
  groups.value
    .map((group) => ({
      title: group.title,
      entries: group.items.flatMap((item) => searchSection(item, search.value.trim().toLowerCase())),
    }))
    .filter((group) => group.entries.length),
);
const changes = computed(() => (current.value ? changedFields(current.value) : []));
const invalid = computed(() => changes.value.some((field) => fieldError(field)));
const source = computed(() => {
  if (!current.value) return '';
  const original = current.value.source.content;
  return invalid.value ? original : patchToml(original, changes.value);
});
const footerText = computed(() => {
  if (active.value && restart.has(active.value.id)) return '已保存 · 待重启';
  return current.value?.fields.length ? '后端共享 · 重启后生效' : '原文预览';
});

function resetFields() {
  for (const field of changes.value) field.value = field.original;
}
function show(item: Section, file?: SettingsFile) {
  if (saving.value) return;
  sectionId.value = item.id;
  active.value = file ?? item.files?.[0];
  search.value = '';
  menu.value = false;
  review.value = false;
  raw.value = false;
}
function selectFile(id: string) {
  const item = section.value;
  const file = item?.files?.find((doc) => doc.id === id);
  if (item && file) show(item, file);
}
async function confirmSave() {
  await save();
  review.value = false;
}
function firstMatch(event: KeyboardEvent) {
  const result = results.value[0]?.entries[0];
  if (!event.isComposing && result) show(result.section, result.file);
}
function guard(message: string, action: () => void, hasChanges = dirty.value.size > 0) {
  if (hasChanges) pending.value = { message, action };
  else action();
}
function discard() {
  const task = pending.value;
  pending.value = undefined;
  task?.action();
}
function close() {
  if (saving.value) return;
  if (review.value) {
    review.value = false;
    return;
  }
  guard('关闭设置将丢弃未保存的配置修改，确认关闭？', () => {
    modal.value?.close();
    emit('close');
  });
}
function reload() {
  guard('重新读取将丢弃当前文件的草稿，继续吗？', reread, changes.value.length > 0);
}
watch([() => store.state.url, () => store.state.bot?.bot_id, () => store.state.session], () => {
  active.value = undefined;
  search.value = '';
  review.value = false;
  raw.value = false;
  pending.value = undefined;
  sectionId.value = 'connection';
});
watch(section, (value) => {
  if (!value) {
    const connection = sections.value.find((item) => item.id === 'connection');
    if (connection) show(connection);
  }
});
onMounted(() => {
  modal.value?.showModal();
  modal.value?.focus();
});
</script>
<template>
  <dialog ref="modal" class="preferences" aria-label="设置" @cancel.prevent="close" @click.self="close">
    <div class="flex h-full">
      <nav v-show="!prefs.narrow || menu" class="settings-nav flex min-h-0 min-w-0 flex-col">
        <div class="nav-title">
          <b>设置</b>
          <button v-if="prefs.narrow" class="icon-action" aria-label="关闭设置" @click="close">
            <X :size="18" />
          </button>
        </div>
        <div @keydown.enter="firstMatch">
          <KunInput
            aria-label="搜索设置"
            placeholder="搜索设置或文件"
            size="sm"
            :model-value="search"
            @update:model-value="search = String($event)"
            is-clearable
          >
            <template #prefix><Search :size="15" /></template>
          </KunInput>
        </div>
        <div class="min-h-0 flex-1 overflow-auto pb-4.5">
          <section v-for="group in results" :key="group.title">
            <h4>{{ group.title }}</h4>
            <button
              v-for="{ section: item, file } in group.entries"
              :key="file?.id ?? item.id"
              :disabled="saving"
              class="nav-option"
              :aria-pressed="item.id === sectionId && !prefs.narrow"
              @click="show(item, file)"
            >
              <component :is="item.icon" :size="17" />
              <span class="min-w-0 wrap-anywhere">
                {{ item.title }}
                <small v-if="file">{{ file.title }}</small>
              </span>
              <i v-if="item.files?.some((doc) => dirty.has(doc.id))" title="草稿未确认"></i>
              <ChevronRight v-if="prefs.narrow" :size="15" class="nav-arrow" />
            </button>
          </section>
          <p v-if="!results.length" class="muted">没有匹配的设置</p>
        </div>
      </nav>
      <div v-show="!prefs.narrow || !menu" class="flex min-h-0 min-w-0 flex-1 flex-col">
        <div class="settings-title">
          <button
            v-if="prefs.narrow"
            class="icon-action"
            aria-label="设置目录"
            @click="
              menu = true;
              review = false;
            "
          >
            <ChevronLeft :size="19" />
          </button>
          <h2>{{ review ? '确认修改' : section?.files?.length === 1 ? active?.title : section?.title }}</h2>
          <button class="icon-action" aria-label="关闭设置" :disabled="saving" @click="close"><X :size="18" /></button>
        </div>
        <div :key="review ? 'review' : (active?.id ?? sectionId)" class="settings-content min-h-0 flex-1 overflow-auto">
          <p v-if="store.state.url && active" class="target-context">
            配置所属：{{ targetLabel(store.state) }}（共享于该 Bot 的 Agents）
          </p>
          <AppearanceSettings v-if="sectionId === 'appearance'" />
          <template v-else-if="sectionId === 'connection'">
            <ConnectionPanel @change="guard('切换连接将丢弃未保存的配置修改，继续吗？', $event)" />
            <h3 class="subheading">后端配置</h3>
            <p role="status">{{ status }}</p>
          </template>
          <template v-else-if="sectionId === 'local'">
            <p>这些内容由后端所在机器管理，不通过面板读取或修改。</p>
            <div
              class="local-row"
              v-for="[name, text] in [
                ['config/host.toml', '指定要加载的装配文件。'],
                ['装配文件', '由 host.toml 指定，选择插件、实例、资源与连接。'],
                ['.env', '保存实际密钥，模型设置中仅引用环境变量名。'],
                ['framework/ctx.json', '业务快照。备份前请先停止后端。'],
              ]"
              :key="name"
            >
              <Folder :size="18" />
              <div>
                <code>{{ name }}</code>
                <small>{{ text }}</small>
              </div>
            </div>
          </template>

          <template v-else-if="active && section?.files">
            <KunTab
              v-if="section.files.length > 1 && !review"
              :model-value="active.id"
              :items="section.files.map((doc) => ({ value: doc.id, textValue: doc.title }))"
              variant="underlined"
              color="primary"
              size="sm"
              @update:model-value="selectFile"
            >
              <template #tab="{ item }">
                {{ item.textValue }}
                <i v-if="dirty.has(item.value)" class="pending-dot" title="草稿未确认"></i>
              </template>
            </KunTab>
            <div class="path">
              <FileCode2 :size="15" />
              <code>{{ active.path }}</code>
              <button v-if="current?.fields.length && !review" :disabled="invalid" @click="raw = !raw">
                {{ raw ? '返回表单' : '查看 TOML' }}
              </button>
            </div>
            <p v-if="error" class="form-error" role="alert">{{ error }}</p>
            <template v-if="current">
              <template v-if="review">
                <ConfigurationFields :fields="changes" review />
                <div class="tip">
                  <Info :size="15" />
                  修改会影响使用此文件的所有实例，重启后端后生效。
                </div>
              </template>
              <template v-else>
                <template v-if="!current.fields.length">
                  <div class="preference-row">
                    <span>配置 ID</span>
                    <code>{{ active.id }}</code>
                  </div>
                  <div class="preference-row">
                    <span>状态 ID</span>
                    <code>{{ active.state }}</code>
                  </div>
                  <div class="tip">
                    <LockKeyhole :size="15" />
                    {{ current.warning || '没有匹配的设置表单，以下为只读原文。' }}
                  </div>
                </template>
                <div v-if="active.ui?.description" class="tip">
                  <Info :size="15" />
                  {{ active.ui.description }}
                </div>
                <pre v-if="raw || !current.fields.length" class="toml">{{ source }}</pre>
                <ConfigurationFields v-else :fields="current.fields" :review="false" />
              </template>
            </template>
            <p v-else-if="!error">正在读取配置…</p>
          </template>
        </div>
        <footer class="settings-foot flex flex-wrap items-center gap-2">
          <template v-if="active">
            <small v-if="!review">{{ footerText }}</small>
            <span class="flex-1"></span>
            <template v-if="review">
              <KunButton size="sm" variant="light" :disabled="saving" @click="review = false">返回编辑</KunButton>
              <KunButton size="sm" color="primary" :loading="saving" :disabled="saving || invalid" @click="confirmSave">
                确认保存
              </KunButton>
            </template>
            <template v-else>
              <button v-if="error" @click="reload">重新读取</button>
              <template v-if="changes.length">
                <button class="icon-action" aria-label="还原此文件" title="还原此文件" @click="resetFields">
                  <RotateCcw :size="15" />
                </button>
                <KunButton size="sm" color="primary" :disabled="invalid" @click="review = true">
                  检查修改 · {{ changes.length }}
                </KunButton>
              </template>
            </template>
          </template>
          <small v-else-if="sectionId === 'appearance'">偏好在当前页面生效，刷新后恢复默认值。</small>
          <small v-else-if="sectionId === 'connection'">移除连接只关闭面板连接，不会停止 Bot。</small>
          <small v-else>请在后端所在机器上管理。</small>
        </footer>
      </div>
    </div>
    <DiscardDialog v-if="pending" :message="pending.message" @cancel="pending = undefined" @discard="discard" />
  </dialog>
</template>
