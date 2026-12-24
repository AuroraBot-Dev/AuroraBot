import type { ConfigurationDocument, ConfigurationFile } from '@aurorabot/client';

import type { Ref } from 'vue';

import type { SettingsFile } from './catalog';
import type { Field } from './toml';

import { computed, reactive, ref, watch } from 'vue';

import { RemoteError } from '@aurorabot/client';

import { useWorkbenchStore } from '../../stores/workbench';
import { editableFields, patchToml } from './toml';

interface Draft {
  source: ConfigurationDocument;
  fields: Field[];
  warning: string;
}

export function changedFields(draft: Draft) {
  return draft.fields.filter((field) => field.value !== field.original);
}

/** 草稿仅属于一次宿主连接。列表和文档按需读取，过期响应不得覆盖新选择。 */
export function useConfiguration(active: Ref<SettingsFile | undefined>) {
  const store = useWorkbenchStore();
  const files = ref<ConfigurationFile[]>([]);
  const status = ref('');
  const drafts = reactive(new Map<string, Draft>());
  const restart = reactive(new Set<string>());
  const message = ref('');
  const saving = ref(false);
  const reload = ref(0);
  const current = computed(() => (active.value ? drafts.get(active.value.id) : undefined));
  const dirty = computed(
    () => new Set([...drafts].filter(([, draft]) => changedFields(draft).length).map(([id]) => id)),
  );
  let generation = 0;
  watch(
    [() => store.state.connection, () => store.state.url, () => store.state.bot?.bot_id, () => store.state.session],
    async ([state], _, cleanup) => {
      generation++;
      files.value = [];
      drafts.clear();
      restart.clear();
      saving.value = false;
      message.value = '';
      active.value = undefined;
      const client = store.configuration();
      if (state !== 'connected' || !client) {
        status.value = '连接后可查看后端开放的配置。';
        return;
      }
      const controller = new AbortController();
      cleanup(() => controller.abort());
      status.value = '正在读取配置清单…';
      try {
        const result = await client.list(controller.signal);
        if (controller.signal.aborted) return;
        files.value = result;
        status.value =
          result.length > 0
            ? `已登记 ${result.length} 份配置，切换聊天实例不会更改配置清单。`
            : '此后端没有登记可编辑的配置。';
      } catch (error) {
        if (controller.signal.aborted) return;
        status.value =
          error instanceof RemoteError && error.status === 404
            ? '后端未开放配置编辑。如需使用，可在本机启动后端时指定 --edit-config。'
            : '配置清单读取失败，请检查连接和访问权限。';
      }
    },
    { immediate: true },
  );
  watch(
    [active, reload, () => store.state.url, () => store.state.bot?.bot_id, () => store.state.session],
    async ([file], _, cleanup) => {
      message.value = '';
      const client = store.configuration();
      if (!file || !client || drafts.has(file.id)) return;
      const version = generation;
      const controller = new AbortController();
      cleanup(() => controller.abort());
      try {
        const source = await client.get({ id: file.id }, controller.signal);
        if (controller.signal.aborted || version !== generation) return;
        let fields: Field[] = [];
        let warning = '';
        try {
          fields = editableFields(file, source.content);
        } catch {
          warning = '无法解析此文件，仅显示原文。';
        }
        drafts.set(file.id, { source, fields, warning });
      } catch {
        if (!controller.signal.aborted && version === generation)
          message.value = '读取失败，请检查连接或重新读取文件。';
      }
    },
    { immediate: true },
  );
  function reread() {
    if (!active.value || saving.value) return;
    drafts.delete(active.value.id);
    reload.value++;
  }
  async function save() {
    const client = store.configuration();
    const draft = current.value;
    if (!client || !draft || saving.value) return;
    const changes = changedFields(draft);
    if (changes.length === 0) return;
    const version = generation;
    saving.value = true;
    message.value = '';
    try {
      const content = patchToml(draft.source.content, changes);
      await client.save({ ...draft.source, content });
      if (version !== generation) return;
      restart.add(draft.source.id);
      // 修订号覆盖整个配置集。保留其他未确认的草稿，让后端检测并发冲突。
      const pending = dirty.value;
      for (const id of drafts.keys()) if (id === draft.source.id || !pending.has(id)) drafts.delete(id);
      reload.value++;
    } catch (error) {
      if (version !== generation) return;
      if (error instanceof RemoteError && error.code === 'configuration_conflict')
        message.value = '配置已变更。草稿已保留，请核对原文后重新读取。';
      else message.value = error instanceof RemoteError ? error.message : '保存结果未确认，请重新读取后核对。';
    } finally {
      if (version === generation) saving.value = false;
    }
  }
  return { files, status, current, dirty, error: message, saving, restart, reread, save };
}
