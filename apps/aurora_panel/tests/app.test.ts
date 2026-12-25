import type { JsonValue } from '@aurorabot/client';
import type { Pinia } from 'pinia';

import type { App as VueApp } from 'vue';
import type { Router } from 'vue-router';

import { createApp, nextTick } from 'vue';
import { createMemoryHistory } from 'vue-router';

import { RemoteError } from '@aurorabot/client';
import { createPinia, disposePinia } from 'pinia';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import App from '../src/App.vue';
import { createPanelRouter } from '../src/router/index.ts';
import { useWorkbenchStore } from '../src/stores/workbench.ts';
import { FakeClient, settle } from './fake-client.ts';

const clients: FakeClient[] = [];
const prepared: FakeClient[] = [];
let defaultConnection: object | undefined;
function createClient() {
  const client = prepared.shift() ?? new FakeClient();
  clients.push(client);
  return client;
}
vi.mock('@aurorabot/client', async (original) => {
  const actual = await original<typeof import('@aurorabot/client')>();
  return {
    ...actual,
    CtxClient: vi.fn(createClient),
  };
});

let app: undefined | VueApp;
let pinia: Pinia;
let router: Router;
function element<T extends HTMLElement>(selector: string): T {
  const node = document.querySelector<T>(selector);
  if (!node) throw new Error(`缺少元素：${selector}`);
  return node;
}
function input(selector: string, value: string) {
  const node = element<HTMLInputElement | HTMLTextAreaElement>(selector);
  node.value = value;
  node.dispatchEvent(new Event('input', { bubbles: true }));
}
function clickButton(label: string) {
  const target = [...document.querySelectorAll<HTMLButtonElement>('button')].find(
    (button) => button.textContent?.trim() === label,
  );
  if (!target) throw new Error(`缺少按钮 ${label}`);
  target.click();
}
async function connect() {
  input('input[data-testid=endpoint]', 'http://localhost:10270');
  input('input[data-testid=token]', 'test-panel-runtime-token-1234567890');
  element('form.connection-form').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
  await settle();
  await nextTick();
  const client = clients.at(-1);
  if (!client) throw new Error('未建立客户端');
  return client;
}

async function navigate(selector: string) {
  const finished = new Promise<void>((resolve) => {
    const stop = router.afterEach(() => {
      stop();
      resolve();
    });
  });
  element<HTMLAnchorElement>(selector).click();
  await finished;
  await nextTick();
}

describe('浏览器工作台页面交互', () => {
  beforeEach(async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => (defaultConnection ? Response.json(defaultConnection) : new Response(null, { status: 204 }))),
    );
    pinia = createPinia();
    router = createPanelRouter(createMemoryHistory());
    await router.push('/state');
    await router.push('/conversation');
    await router.isReady();
    vi.useFakeTimers();
    localStorage.clear();
    sessionStorage.clear();
    document.body.innerHTML = '<div id="test-app"></div>';
    app = createApp(App).use(pinia).use(router);
    app.mount('#test-app');
    element<HTMLButtonElement>('button[aria-label="连接设置"]').click();
    await settle();
    await nextTick();
  });
  afterEach(async () => {
    app?.unmount();
    disposePinia(pinia);
    await settle();
    clients.length = 0;
    prepared.length = 0;
    defaultConnection = undefined;
    // 开发工具及组件过渡计时器结束后，页面轮询必须已停止。
    await vi.advanceTimersByTimeAsync(3000);
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it('自主行为按目标隔离，筛选主动沉默并展示有界的关联结果', async () => {
    const client = await connect();
    const store = useWorkbenchStore(pinia);
    await router.push('/autonomy');
    await settle();
    await nextTick();
    expect(document.querySelector('[data-testid="autonomy-unavailable"]')).not.toBeNull();
    const base = {
      at: 1000,
      choice: 'observe',
      disposition: 'observed',
      references: [{ kind: 'world_event', source_id: 'group', message_id: 'message-a', record_id: 'record-a' }],
      omitted: 0,
      admissions: [],
      wakes: [],
      actions: [],
    };
    const trace = (owner: string, entries: JsonValue[]) => ({
      id: 'org.aurora.bot:state/autonomy_trace',
      location: { instance_id: owner },
      value: { entries },
    });
    client.emit(
      trace('main', [
        { ...base, id: 'silent' },
        { ...base, id: 'paused', disposition: 'paused' },
        {
          ...base,
          id: 'waiting',
          choice: 'attend_events',
          disposition: 'submitted',
          receipt: { guidance_id: 'guide-waiting', sequence: 4, run_id: 'run-waiting' },
        },

        {
          ...base,
          id: 'acted',
          choice: 'attend_events',
          disposition: 'submitted',
          receipt: { guidance_id: 'guide-shared', sequence: 2, run_id: 'run-before-cancel' },
          admissions: [{ guidance_id: 'guide-shared', sequence: 2, run_id: 'run-trace', shared: true }],
          wakes: [
            {
              wake_id: 'wake-trace',
              revision: 1,
              due_at: 1200,
              status: 'submitted',
              run_id: 'run-trace',
              call_id: 'schedule',
              receipt: { guidance_id: 'guide-wake', sequence: 3, run_id: 'run-wake' },
            },
          ],
          actions: [
            {
              run_id: 'run-trace',
              turn_id: 'turn-trace',
              call_id: 'write',
              name: 'memory_write',
              outcome: 'completed',
              memory: { memory_id: 'memory-trace', revision: 'revision-trace' },
            },
          ],
        },
      ]),
    );
    client.emit(trace('other', [{ ...base, id: 'other-only' }]));
    await nextTick();
    expect([...document.querySelectorAll<HTMLElement>('[data-trace-id]')].map((node) => node.dataset.traceId)).toEqual([
      'acted',
      'waiting',
      'paused',
      'silent',
    ]);
    element<HTMLButtonElement>('[data-trace-id="waiting"]').click();
    await nextTick();
    expect(element('[data-testid="autonomy-admission-count"]').textContent?.trim()).toBe('0');
    expect(document.querySelector('[data-testid="autonomy-not-admitted"]')).not.toBeNull();
    element<HTMLButtonElement>('[data-trace-id="acted"]').click();
    await nextTick();
    const detail = element('[data-testid="autonomy-detail"]');
    expect(element('[data-testid="autonomy-admission-count"]').textContent?.trim()).toBe('1');
    expect(element('[data-testid="autonomy-wake-admission-count"]').textContent?.trim()).toBe('0');
    expect(document.querySelector('[data-testid="autonomy-not-admitted"]')).toBeNull();
    expect(element('[data-testid="autonomy-overview"]').textContent).toContain('memory-trace');
    expect([...detail.querySelectorAll('details')].every((node) => !node.open)).toBe(true);
    for (const id of [
      'record-a',
      'run-before-cancel',
      'guide-shared',
      'wake-trace',
      'run-wake',
      'memory-trace',
      'revision-trace',
    ])
      expect(detail.textContent).toContain(id);
    input('input[aria-label="查找自主行为"]', 'missing-record');
    await nextTick();
    expect(document.querySelectorAll('[data-trace-id]')).toHaveLength(0);
    expect(document.querySelector('[data-testid="autonomy-detail"]')).toBeNull();
    input('input[aria-label="查找自主行为"]', 'message-a');
    element<HTMLInputElement>('[data-testid="autonomy-silence"]').click();
    await nextTick();
    expect([...document.querySelectorAll<HTMLElement>('[data-trace-id]')].map((node) => node.dataset.traceId)).toEqual([
      'silent',
    ]);
    element<HTMLButtonElement>('[data-trace-id="silent"]').click();
    await nextTick();
    store.select('other');
    await nextTick();
    expect(document.querySelector('[data-testid="autonomy-detail"]')).toBeNull();
    expect(element<HTMLInputElement>('input[aria-label="查找自主行为"]').value).toBe('');
    expect(element<HTMLInputElement>('[data-testid="autonomy-silence"]').checked).toBe(false);
    expect([...document.querySelectorAll<HTMLElement>('[data-trace-id]')].map((node) => node.dataset.traceId)).toEqual([
      'other-only',
    ]);
    await store.connect('http://localhost:10271', () => 'test-panel-runtime-token-1234567890');
    await nextTick();
    expect(document.querySelector('[data-testid="autonomy-unavailable"]')).not.toBeNull();
    expect(document.querySelectorAll('[data-trace-id]')).toHaveLength(0);
    store.switchBot('http://localhost:10270');
    await nextTick();
    expect(document.querySelector('[data-testid="autonomy-detail"]')).toBeNull();
    client.observer?.({ type: 'status', status: { state: 'reconnecting' } });
    await nextTick();
    expect(document.querySelector('[data-testid="autonomy-disconnected"]')).not.toBeNull();
    expect(document.querySelectorAll('[data-trace-id]')).toHaveLength(0);
    expect(client.sent).toHaveLength(0);
  });

  it('连接后清空令牌且不写入浏览器存储，页面卸载释放连接', async () => {
    const actionArguments: unknown[] = [];
    useWorkbenchStore(pinia).$onAction(({ args }) => actionArguments.push(args));
    await connect();
    expect(document.body.textContent).toContain('实时同步');
    element<HTMLButtonElement>('button[aria-label="连接设置"]').click();
    await nextTick();
    expect(element<HTMLInputElement>('input[data-testid=token]').value).toBe('');
    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);
    expect(document.documentElement.innerHTML).not.toContain('test-panel-runtime-token');
    expect(JSON.stringify(pinia.state.value)).not.toContain('test-panel-runtime-token');
    expect(JSON.stringify(actionArguments)).not.toContain('test-panel-runtime-token');
    await settle();
    app?.unmount();
    app = undefined;
    await settle();
    await vi.advanceTimersByTimeAsync(3000);
    expect(clients.every((client) => client.closed)).toBe(true);
    expect(vi.getTimerCount()).toBe(0);
  });

  it('附件可移除、切换实例独立保存，并支持仅附件提交与折叠思考', async () => {
    const client = await connect();
    const store = useWorkbenchStore(pinia);
    store.files = [{ name: '图片.png', media_type: 'image/png', data: 'eA==' }];
    await nextTick();
    expect(element('[aria-label="待发送附件"]').textContent).toContain('图片.png');
    element<HTMLButtonElement>('button[aria-label="移除附件 图片.png"]').click();
    await nextTick();
    expect(store.files).toEqual([]);
    store.files = [{ name: '资料.pdf', media_type: 'application/pdf', data: 'eA==' }];
    const original = store.state.instance;
    store.state.instances.push('second');
    store.select('second');
    expect(store.files).toEqual([]);
    store.select(original);
    await nextTick();
    expect(element<HTMLButtonElement>('button[aria-label="发送消息"]').disabled).toBe(false);
    element('form.composer').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
    await settle();
    await nextTick();
    expect(client.sent[0]?.files?.[0]?.name).toBe('资料.pdf');
    expect(store.files).toEqual([]);
    client.emit({
      id: 'org.aurora.bot:state/react_work',
      location: { instance_id: original, run_id: 'run-one', part: 'model_output' },
      value: { execution_id: 'thinking', text: '回答', reasoning_content: '思考内容' },
    });
    await nextTick();
    const thought = [...document.querySelectorAll('details')].find((node) => node.textContent?.includes('思考内容'));
    expect(thought?.open).toBe(false);
    expect(thought?.textContent).toContain('思考过程');
    expect(localStorage.length).toBe(0);
  });

  it('打开页面自动连接本地后端，凭证不进入页面、存储或 Pinia 动作', async () => {
    app?.unmount();
    disposePinia(pinia);
    pinia = createPinia();
    const actionArguments: unknown[] = [];
    useWorkbenchStore(pinia).$onAction(({ args }) => actionArguments.push(args));
    defaultConnection = { url: 'http://127.0.0.1:10271', token: 'test-panel-runtime-token-1234567890' };
    app = createApp(App).use(pinia).use(router);
    app.mount('#test-app');
    await settle();
    await nextTick();
    expect(useWorkbenchStore(pinia).state.ready).toBe(true);
    expect(useWorkbenchStore(pinia).state.url).toBe('http://127.0.0.1:10271');
    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);
    expect(document.documentElement.innerHTML).not.toContain('test-panel-runtime-token');
    expect(JSON.stringify(pinia.state.value)).not.toContain('test-panel-runtime-token');
    expect(JSON.stringify(actionArguments)).not.toContain('test-panel-runtime-token');
    element<HTMLButtonElement>('button[aria-label="连接设置"]').click();
    await nextTick();
    expect(element<HTMLInputElement>('input[data-testid=endpoint]').value).toBe('');
    window.dispatchEvent(new Event('pagehide'));
    await settle();
    expect(clients.every((client) => client.closed)).toBe(true);
  });

  it('中文组字与换行不提交，Enter 只发送一次，消息随回执更新', async () => {
    const client = await connect();
    input('.composer textarea', '中文消息');
    const textarea = element<HTMLTextAreaElement>('.composer textarea');
    textarea.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', isComposing: true, bubbles: true }));
    textarea.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', shiftKey: true, bubbles: true }));
    expect(client.sent).toHaveLength(0);
    textarea.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true }));
    textarea.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true }));
    await settle();
    await nextTick();
    expect(client.sent).toHaveLength(1);
    expect(client.sent[0]?.text).toBe('中文消息');
    expect(textarea.value).toBe('');
    expect(document.body.textContent).toContain('已接纳 · 运行中');
    for (const receipt of client.receipts.values()) receipt.run_status = 'completed';
    await useWorkbenchStore(pinia).refresh();
    await nextTick();
    expect(element('.user-message .message-byline').textContent).toContain('已完成');
  });

  it('上翻时新输出不打断阅读，回到最新后恢复跟随', async () => {
    const client = await connect();
    const feed = element('.conversation-feed');
    let height = 1200;
    Object.defineProperties(feed, { scrollHeight: { get: () => height }, clientHeight: { value: 400 } });
    feed.scrollTop = 150;
    feed.dispatchEvent(new Event('scroll'));
    const location = { instance_id: 'main', run_id: 'run-one', part: 'model_output' };
    const output = (text: string) =>
      client.emit({ id: 'org.aurora.bot:state/react_work', location, value: { execution_id: 'turn', text } });
    output('第一段');
    await settle();
    expect(feed.scrollTop).toBe(150);
    element<HTMLButtonElement>('.follow-latest').click();
    await settle();
    expect(feed.scrollTop).toBeGreaterThanOrEqual(800);
    expect(document.querySelector('.follow-latest')).toBeNull();
    height = 2000;
    output('第一段和第二段');
    await settle();
    expect(feed.scrollTop).toBeGreaterThanOrEqual(1600);
    expect(element('.assistant-message').textContent).toContain('第一段和第二段');
    expect(document.querySelectorAll('.assistant-message')).toHaveLength(1);
  });

  it('切页保留草稿，公开状态按实例和地址筛选并将内容作为文本显示', async () => {
    const client = await connect();
    input('.composer textarea', '还没发送的草稿');
    client.emit({
      id: 'dev.panel:state/example',
      location: { instance_id: 'main' },
      value: '<img src=x onerror=alert(1)>',
    });
    client.emit({ id: 'dev.panel:state/example', location: { instance_id: 'other' }, value: '其他实例' });
    client.emit({ id: 'dev.panel:state/global', location: {}, value: '全局' });
    await navigate('[data-testid=nav-state]');
    input('#state-filter', ' DEV.panel ');
    await nextTick();
    expect(element('.state-detail').textContent).toContain('<img src=x onerror=alert(1)>');
    expect(document.querySelector('.state-detail img')).toBeNull();
    expect(document.querySelectorAll('.state-list button')).toHaveLength(2);
    element<HTMLInputElement>('.state-scope input').click();
    await nextTick();
    expect(document.querySelectorAll('.state-list button')).toHaveLength(3);
    element('.state-list button').dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowDown', bubbles: true }));
    await nextTick();
    expect(element('.state-detail').textContent).toContain('其他实例');
    element<HTMLInputElement>('.state-scope input').click();
    await nextTick();
    expect(element('.state-detail').textContent).not.toContain('其他实例');
    useWorkbenchStore(pinia).select('other');
    await nextTick();
    expect(element('.state-detail').textContent).toContain('其他实例');
    useWorkbenchStore(pinia).select('main');
    await navigate('[data-testid=nav-conversation]');
    expect(element<HTMLTextAreaElement>('.composer textarea').value).toBe('还没发送的草稿');
    expect(client.sent).toHaveLength(0);
    expect(clients).toHaveLength(1);
    expect(client.closed).toBe(false);
  });

  it('路由前进后退保留筛选和草稿，仍使用同一个订阅连接', async () => {
    const client = await connect();
    input('.composer textarea', '跨路由草稿');
    await navigate('[data-testid=nav-state]');
    input('#state-filter', 'instance_id');
    await nextTick();
    const back = new Promise<void>((resolve) => {
      const stop = router.afterEach(() => {
        stop();
        resolve();
      });
    });
    router.back();
    await back;
    await nextTick();
    expect(element<HTMLTextAreaElement>('.composer textarea').value).toBe('跨路由草稿');
    const forward = new Promise<void>((resolve) => {
      const stop = router.afterEach(() => {
        stop();
        resolve();
      });
    });
    router.forward();
    await forward;
    await nextTick();
    expect(element<HTMLInputElement>('#state-filter').value).toBe('instance_id');
    expect(clients).toHaveLength(1);
    expect(client.sent).toHaveLength(0);
    expect(client.closed).toBe(false);
  });

  it('同名 Agent 在不同 Bot 间保留独立草稿和连接，切换清空搜索', async () => {
    const first = new FakeClient();
    first.bot = { bot_id: '3bc51062973c458d', display_name: 'Alice' };
    prepared.push(first);
    const client = await connect();
    const store = useWorkbenchStore(pinia);
    input('.composer textarea', 'main 的草稿');
    store.select('other');
    await nextTick();
    expect(element<HTMLTextAreaElement>('.composer textarea').value).toBe('');
    input('.composer textarea', 'other 的草稿');
    store.select('main');
    await nextTick();
    expect(element<HTMLTextAreaElement>('.composer textarea').value).toBe('main 的草稿');
    const second = new FakeClient();
    second.bot = { bot_id: 'cd9fb1e148ccd844', display_name: 'Bob' };
    prepared.push(second);
    await store.connect('http://127.0.0.1:10271', () => 'test-panel-runtime-token-1234567890');
    await nextTick();
    expect(element<HTMLTextAreaElement>('.composer textarea').value).toBe('');
    expect(client.closed).toBe(false);
    expect(store.connections).toHaveLength(2);
    input('.composer textarea', '第二个 Bot 的草稿');
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'f', ctrlKey: true }));
    await nextTick();
    input('.find input', '仅当前 Bot');
    element<HTMLButtonElement>('.side-body [data-bot-url="http://localhost:10270"]').click();
    await nextTick();
    expect(store.state.url).toBe('http://localhost:10270');
    expect(element<HTMLTextAreaElement>('.composer textarea').value).toBe('main 的草稿');
    expect(store.findOpen).toBe(false);
    element<HTMLButtonElement>('button[aria-label="查找消息"]').click();
    await nextTick();
    expect(element<HTMLInputElement>('.find:not(.find-leave-active) input').value).toBe('');
    store.findOpen = false;
    element<HTMLButtonElement>('.side-body [data-bot-url="http://127.0.0.1:10271"]').click();
    await nextTick();
    expect(element<HTMLTextAreaElement>('.composer textarea').value).toBe('第二个 Bot 的草稿');
    expect(clients.every((item) => item.sent.length === 0 && !item.closed)).toBe(true);
    await navigate('[data-testid=nav-state]');
    input('#state-filter', 'only-second-bot');
    await nextTick();
    store.switchBot('http://localhost:10270');
    await nextTick();
    expect(element<HTMLInputElement>('#state-filter').value).toBe('');
    expect(element<HTMLInputElement>('.state-scope input').checked).toBe(false);
  });

  it('按插件提供的表单编辑已有字段，保留注释和未知字段，冲突不重试', async () => {
    const client = await connect();
    const file = {
      id: 'test.sky:configs/instructions',
      path: 'custom/prompts.toml',
      state: 'test.sky:state/instructions',
      ui: { group: 'context', named_tables: false, fields: { prompt: { widget: 'textarea' } } },
    };
    const plugin = { id: 'test.sky:configs/extra', path: 'other/prompts.toml', state: 'test.sky:state/extra' };
    const revision = 'b'.repeat(64);
    const content = '# 提示词\r\nprompt = "原文" # 保留\r\n[custom]\r\nprompt = "保持原样"\r\n';
    const save = vi.fn().mockRejectedValue(new RemoteError('configuration_conflict', '配置变化', 409));
    client.configuration = {
      list: async () => [file, plugin],
      get: async ({ id }) => ({ id, revision, content }),
      save,
    };
    clickButton('设置');
    await settle();
    expect(element('.settings-nav').textContent).not.toContain('长期记忆');
    clickButton('扩展配置');
    await settle();
    expect(element('.toml').textContent).toContain('保持原样');
    expect(document.querySelector('.settings-content textarea')).toBeNull();
    input('.settings-nav input', 'prompt');
    await nextTick();
    element('.settings-nav input').dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
    await settle();
    input('.settings-content textarea', '第一行\n第二行');
    await nextTick();
    clickButton('检查修改 · 1');
    await nextTick();
    expect(save).not.toHaveBeenCalled();
    clickButton('确认保存');
    await settle();
    expect(save).toHaveBeenCalledTimes(1);
    expect(save).toHaveBeenCalledWith({
      id: file.id,
      revision,
      content: content.replace('"原文"', String.raw`"第一行\n第二行"`),
    });
    expect(element('.settings-content').textContent).toContain('草稿已保留');
    expect(element<HTMLTextAreaElement>('.settings-content textarea').value).toBe('第一行\n第二行');
    await useWorkbenchStore(pinia).disconnect();
    await settle();
    expect(element('.settings-nav').textContent).not.toContain('后端配置');
    expect(document.querySelector('.settings-content textarea')).toBeNull();
  });

  it('配置草稿阻止切换 Bot，确认后按新后端读取同 ID 配置', async () => {
    const first = await connect();
    const store = useWorkbenchStore(pinia);
    const firstUrl = store.state.url;
    const file = {
      id: 'test.sky:configs/instructions',
      path: 'prompts.toml',
      state: 'test.sky:state/instructions',
      ui: { group: 'context', named_tables: false, fields: { prompt: { widget: 'textarea' } } },
    };
    const save = vi.fn();
    first.configuration = {
      list: async () => [file],
      get: async ({ id }) => ({ id, revision: 'a'.repeat(64), content: 'prompt = "first"' }),
      save,
    };
    const second = new FakeClient();
    second.configuration = {
      list: async () => [file],
      get: async ({ id }) => ({ id, revision: 'b'.repeat(64), content: 'prompt = "second"' }),
      save,
    };
    prepared.push(second);
    await store.connect('http://127.0.0.1:10271', () => 'test-panel-runtime-token-1234567890');
    store.switchBot(firstUrl);
    clickButton('设置');
    await settle();
    clickButton('对话与上下文');
    await settle();
    input('.settings-content textarea', 'dirty');
    await nextTick();
    clickButton('连接管理');
    await nextTick();
    element<HTMLButtonElement>('.connections [data-bot-url="http://127.0.0.1:10271"]').click();
    await nextTick();
    expect(store.state.url).toBe(firstUrl);
    expect(document.querySelectorAll('dialog[open]')).toHaveLength(2);
    const discard = document.querySelector('dialog[aria-label="放弃未保存的修改"]');
    if (!discard) throw new Error('缺少草稿确认');
    discard.querySelector<HTMLButtonElement>('button:last-child')?.click();
    await settle();
    expect(store.state.url).toBe('http://127.0.0.1:10271');
    clickButton('对话与上下文');
    await settle();
    expect(element<HTMLTextAreaElement>('.settings-content textarea').value).toBe('second');
    expect(save).not.toHaveBeenCalled();
  });

  it('已有回复排在新提交之前，查找按字面匹配且不改变消息顺序', async () => {
    const client = await connect();
    client.emit({
      id: 'org.aurora.bot:state/react_work',
      location: { instance_id: 'main', run_id: 'previous', part: 'model_output' },
      value: { execution_id: 'older', text: '旧消息 [.*] 和 [.*]' },
    });
    input('.composer textarea', '新消息');
    element('form.composer').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
    await settle();
    expect(element('.run-group').textContent).toContain('旧消息');
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'f', ctrlKey: true }));
    await nextTick();
    input('.find input', '[.*]');
    await settle();
    const hits = document.querySelectorAll('mark');
    expect(hits).toHaveLength(2);
    expect(hits[0]?.classList.contains('hit')).toBe(true);
    element<HTMLButtonElement>('button[aria-label=下一处]').click();
    expect(hits[1]?.classList.contains('hit')).toBe(true);
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    await nextTick();
    expect(document.querySelectorAll('mark')).toHaveLength(0);
  });

  it('非法 API 地址在表单中反馈，不建立订阅连接', async () => {
    input('input[data-testid=endpoint]', 'localhost:10270');
    input('input[data-testid=token]', 'test-panel-runtime-token-1234567890');
    element('form.connection-form').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
    await settle();
    await nextTick();
    expect(document.body.textContent).toContain('请填写完整的 http(s)://主机:端口，不含路径');
    expect(clients).toHaveLength(0);
  });

  it('尚未完成的握手仍可断开，避免把用户锁在连接等待中', async () => {
    const client = new FakeClient();
    const pending = Promise.withResolvers<undefined>();
    client.subscribe = () => ({ ready: pending.promise, status: { state: 'connected' } });
    client.close = async () => {
      client.closed = true;
      pending.reject(new Error('已关闭'));
    };
    prepared.push(client);
    input('input[data-testid=endpoint]', 'http://localhost:10270');
    input('input[data-testid=token]', 'test-panel-runtime-token-1234567890');
    element('form.connection-form').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
    await settle();
    await nextTick();
    const disconnect = element<HTMLButtonElement>('[data-testid=cancel-connect]');
    expect(disconnect.disabled).toBe(false);
    disconnect.click();
    await settle();
    await nextTick();
    expect(element<HTMLButtonElement>('form.connection-form button[type=submit]').disabled).toBe(false);
    expect(client.closed).toBe(true);
  });
});
