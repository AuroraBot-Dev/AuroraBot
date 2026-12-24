import type { ConversationAttachment } from '@aurorabot/client';

import type { PanelState, Submission } from '../types/workbench.ts';

import { computed, onScopeDispose, reactive, ref, shallowRef, triggerRef } from 'vue';

import { defineStore } from 'pinia';

import { readAttachments } from '../services/attachments.ts';
import { connectionOrigin, PanelWorkbench } from '../services/workbench.ts';

/** 每个后端独立持有连接、观察和回执；凭证与草稿均不持久化。 */
export const useWorkbenchStore = defineStore('workbench', () => {
  const empty = new PanelWorkbench().state;
  const state = shallowRef<PanelState>(empty);
  const connections = shallowRef<PanelState[]>([]);
  const services = new Map<string, PanelWorkbench>();
  const listeners = new Map<PanelWorkbench, () => void>();
  const pending = shallowRef<{ service: PanelWorkbench; automatic: boolean }>();
  const settings = ref<'appearance' | 'connection'>();
  const findOpen = ref(false);
  const jumpTo = ref<string>();
  const connectionError = ref('');
  const connecting = computed(() => pending.value !== undefined);
  const drafts = reactive(new Map<string, string>());
  const fileDrafts = reactive(new Map<string, ConversationAttachment[]>());
  const reads = reactive(new Map<string, symbol>());
  const targetKey = computed(() =>
    JSON.stringify([state.value.url, state.value.bot?.bot_id ?? '', state.value.instance]),
  );
  const readingFiles = computed(() => reads.has(targetKey.value));
  let selection = 0;
  let defaultAttempted = false;
  const active = () => services.get(state.value.url);
  const resetNavigation = () => {
    findOpen.value = false;
    jumpTo.value = undefined;
  };
  const files = computed({
    get: () => fileDrafts.get(targetKey.value) ?? [],
    set: (value: ConversationAttachment[]) => {
      fileDrafts.set(targetKey.value, value);
    },
  });
  const draft = computed({
    get: () => drafts.get(targetKey.value) ?? '',
    set: (value: string) => {
      drafts.set(targetKey.value, value);
    },
  });

  function clearDrafts(url: string): void {
    for (const key of new Set([...drafts.keys(), ...fileDrafts.keys(), ...reads.keys()])) {
      if ((JSON.parse(key) as string[])[0] !== url) continue;
      drafts.delete(key);
      fileDrafts.delete(key);
      reads.delete(key);
    }
  }

  function choose(service?: PanelWorkbench): void {
    state.value = service?.state ?? empty;
    resetNavigation();
  }

  function register(service: PanelWorkbench): void {
    services.set(service.state.url, service);
    let previous = JSON.stringify([service.state.bot?.bot_id, service.state.instance]);
    listeners.set(
      service,
      service.listen(() => {
        const next = JSON.stringify([service.state.bot?.bot_id, service.state.instance]);
        if (previous !== next) {
          previous = next;
          if (state.value === service.state) resetNavigation();
        }
        if (state.value === service.state) triggerRef(state);
        triggerRef(connections);
      }),
    );
    connections.value = [...services.values()].map((item) => item.state);
  }

  async function cancelConnect(): Promise<void> {
    const attempt = pending.value;
    pending.value = undefined;
    await attempt?.service.disconnect();
  }

  function switchBot(url: string): void {
    const service = services.get(connectionOrigin(url));
    if (!service) return;
    selection++;
    if (pending.value?.automatic) void cancelConnect();
    choose(service);
  }

  async function addConnection(automatic: boolean, start: (service: PanelWorkbench) => Promise<void>): Promise<void> {
    const attempt = { service: new PanelWorkbench(), automatic };
    const ticket = selection;
    pending.value = attempt;
    connectionError.value = '';
    try {
      await start(attempt.service);
      if (pending.value !== attempt) return;
      if (!attempt.service.state.ready) {
        connectionError.value = attempt.service.state.notice;
        if (automatic && connectionError.value) settings.value = 'connection';
        return;
      }
      register(attempt.service);
      if (ticket === selection) {
        choose(attempt.service);
        settings.value = undefined;
      }
    } catch {
      if (pending.value === attempt) connectionError.value = '无法建立连接。';
    } finally {
      if (!listeners.has(attempt.service)) await attempt.service.disconnect();
      if (pending.value === attempt) pending.value = undefined;
    }
  }

  async function connect(url: string, readToken: () => string): Promise<void> {
    let origin: string;
    try {
      origin = connectionOrigin(url);
    } catch {
      connectionError.value = '请输入仅含协议、主机和端口的 HTTP 后端地址。';
      return;
    }
    const existing = services.get(origin);
    if (existing) {
      switchBot(origin);
      settings.value = undefined;
      connectionError.value = '';
      return;
    }
    if (pending.value && !pending.value.automatic) return;
    selection++;
    // 关闭立即使默认握手失效；其收尾不阻塞手动添加。
    void cancelConnect();
    await addConnection(false, (service) => service.connect(origin, readToken()));
  }

  function submit(): boolean {
    if (readingFiles.value || !active()?.submit(draft.value, files.value)) return false;
    draft.value = '';
    files.value = [];
    return true;
  }

  async function addFiles(selected: File[]): Promise<void> {
    if (readingFiles.value) return;
    const key = targetKey.value;
    const service = active();
    if (!service) return;
    const existing = files.value;
    const reading = Symbol('附件读取');
    reads.set(key, reading);
    try {
      const attachments = await readAttachments(selected, existing);
      if (
        services.get(service.state.url) === service &&
        service.state.instance &&
        key === JSON.stringify([service.state.url, service.state.bot?.bot_id ?? '', service.state.instance])
      ) {
        fileDrafts.set(key, [...existing, ...attachments]);
      }
    } catch (error) {
      if (state.value === service.state && targetKey.value === key) {
        state.value.notice = error instanceof Error ? error.message : '附件读取失败。';
        triggerRef(state);
      }
    } finally {
      if (reads.get(key) === reading) reads.delete(key);
    }
  }

  async function connectDefault(): Promise<void> {
    if (defaultAttempted || selection > 0 || services.size > 0 || pending.value) return;
    defaultAttempted = true;
    await addConnection(true, (service) => service.connectDefault());
  }

  async function disconnect(): Promise<void> {
    selection++;
    if (pending.value?.automatic) void cancelConnect();
    const service = active();
    if (!service) return;
    services.delete(service.state.url);
    listeners.get(service)?.();
    listeners.delete(service);
    clearDrafts(service.state.url);
    connections.value = [...services.values()].map((item) => item.state);
    choose(services.values().next().value);
    await service.disconnect();
  }

  async function disconnectAll(): Promise<void> {
    lifecycle++;
    selection++;
    stopDefault();
    const closing = [...services.values(), ...pendingServices];
    services.clear();
    for (const unlisten of listeners.values()) unlisten();
    listeners.clear();
    connections.value = [];
    drafts.clear();
    fileDrafts.clear();
    reads.clear();
    choose();
    await Promise.all([cancelling, ...closing.map((service) => service.disconnect())]);
  }

  onScopeDispose(() => {
    void disconnectAll();
  });

  return {
    state,
    connections,
    targetKey,
    connectionError,
    drafts,
    draft,
    files,
    readingFiles,
    addFiles,
    removeFile: (index: number) => {
      files.value = files.value.filter((_, i) => i !== index);
    },
    connecting,
    settings,
    findOpen,
    jumpTo,
    configuration: () => active()?.configuration,
    connect,
    connectDefault,
    cancelConnect,
    switchBot,
    submit,
    cancel: (run: string) => active()?.cancel(run) ?? Promise.resolve(),
    disconnect,
    disconnectAll,
    refresh: () => active()?.refresh() ?? Promise.resolve(),
    retry: (message: Submission) => active()?.retry(message),
    select: (instance: string) => {
      const service = active();
      if (!service || service.state.instance === instance) return;
      service.select(instance);
      resetNavigation();
    },
  };
});
