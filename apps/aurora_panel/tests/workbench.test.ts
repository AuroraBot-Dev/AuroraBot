import { createPinia, disposePinia, setActivePinia } from 'pinia';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { BOT } from '../src/constants/bot.ts';
import { PanelWorkbench } from '../src/services/workbench.ts';
import { useWorkbenchStore } from '../src/stores/workbench.ts';
import { FakeClient, settle, token } from './fake-client.ts';

const prepared: FakeClient[] = [];
function createClient() {
  return prepared.shift() ?? new FakeClient();
}
vi.mock('@aurorabot/client', async (original) => {
  const actual = await original<typeof import('@aurorabot/client')>();
  return {
    ...actual,
    CtxClient: vi.fn(createClient),
  };
});
const models: PanelWorkbench[] = [];
async function setup(client = new FakeClient()) {
  const model = new PanelWorkbench(() => client);
  models.push(model);
  await model.connect('http://localhost:10270', token);
  return { client, model };
}

beforeEach(() => vi.useFakeTimers());
afterEach(async () => {
  await Promise.all(models.splice(0).map((model) => model.disconnect()));
  vi.useRealTimers();
});

describe('浏览器工作台的运行与连接边界', () => {
  it('文件单独发送且重试保留原附件，思考与回答分别更新', async () => {
    const { client, model } = await setup();
    client.loseRequest = true;
    const files = [{ name: 'sample.pdf', media_type: 'application/pdf' as const, data: 'eA==' }];
    expect(model.submit('', files)).toBe(true);
    const original = files[0];
    if (!original) throw new Error('附件缺失');
    original.data = 'eQ==';
    await settle();
    await model.refresh();
    const submission = model.state.submissions[0];
    if (!submission) throw new Error('请求缺失');
    expect(submission.request.files?.[0]?.data).toBe('eA==');
    client.loseRequest = false;
    model.retry(submission);
    await settle();
    expect(client.sent[0]).toEqual(client.sent[1]);
    client.emit({
      id: BOT.work,
      location: { instance_id: 'main', run_id: 'run-one', part: 'model_output' },
      value: { execution_id: 'thought', reasoning_content: '分析文件', text: '' },
    });
    expect(model.state.activities[0]?.reasoning).toBe('分析文件');
    expect(model.state.activities[0]?.text).toBe('');
  });

  it('接纳后仍须查询回执，不能从 ctx 残留终态推断完成', async () => {
    const { client, model } = await setup();
    model.submit('开始');
    await settle();
    expect(model.state.submissions[0]?.status).toBe('accepted');
    client.emit({ id: BOT.run, location: { instance_id: 'main' }, value: { run_id: 'run-one', status: 'completed' } });
    expect(model.state.submissions[0]?.status).toBe('accepted');
    for (const receipt of client.receipts.values()) receipt.run_status = 'completed';
    await model.refresh();
    expect(model.state.submissions[0]?.status).toBe('completed');
  });

  it('回执丢失只核对原请求；请求丢失仅在明确重试时再次发送', async () => {
    const { client, model } = await setup();
    client.loseResponse = true;
    model.submit('已接纳但响应丢失');
    await settle();
    expect(model.state.submissions[0]?.status).toBe('uncertain');
    await model.refresh();
    expect(model.state.submissions[0]?.status).toBe('accepted');
    expect(client.sent).toHaveLength(1);
    client.loseResponse = false;
    client.loseRequest = true;
    model.submit('尚未接纳');
    await settle();
    await model.refresh();
    const message = model.state.submissions[1];
    if (!message) throw new Error('未创建消息');
    expect(message.status).toBe('missing');
    client.loseRequest = false;
    model.retry(message);
    await settle();
    expect(client.sent).toHaveLength(3);
    expect(client.sent[1]).toEqual(client.sent[2]);
  });

  it('重连期间禁止提交，后端重启使旧请求失效且不自动重放', async () => {
    const { client, model } = await setup();
    client.loseRequest = true;
    model.submit('旧消息');
    await settle();
    client.observer?.({ type: 'status', status: { state: 'reconnecting' } });
    expect(model.submit('断线中')).toBe(false);
    client.session = 'session-two';
    client.observer?.({ type: 'snapshot', records: [] });
    client.observer?.({ type: 'status', status: { state: 'connected' } });
    await settle();
    const message = model.state.submissions[0];
    if (!message) throw new Error('未创建消息');
    expect(message.status).toBe('expired');
    model.retry(message);
    expect(client.sent).toHaveLength(1);
    expect(model.state.ready).toBe(true);
  });

  it('重新连接后的慢旧 info 响应不能覆盖当前会话', async () => {
    const { client, model } = await setup();
    const delayed = Promise.withResolvers<{ instance_ids: string[]; session_id: string }>();
    client.conversation.info = () => delayed.promise;
    const old = model.refresh();
    client.observer?.({ type: 'status', status: { state: 'reconnecting' } });
    client.conversation.info = async () => ({ session_id: 'new-session', instance_ids: ['other'] });
    client.observer?.({ type: 'status', status: { state: 'connected' } });
    await settle();
    delayed.resolve({ session_id: 'old-session', instance_ids: ['main'] });
    await old;
    expect(model.state.session).toBe('new-session');
    expect(model.state.instance).toBe('other');
  });

  it('明确指定实例与运行取消；断开只关闭观察并停止计时器', async () => {
    const { client, model } = await setup();
    model.select('other');
    model.submit('另一个实例');
    await settle();
    await model.cancel('run-one');
    expect(client.cancelled).toEqual([{ session_id: 'session-one', instance_id: 'other', run_id: 'run-one' }]);
    expect(model.state.submissions[0]?.status).toBe('cancelled');
    await model.disconnect();
    expect(client.closed).toBe(true);
    expect(client.cancelled).toHaveLength(1);
    expect(vi.getTimerCount()).toBe(0);
  });

  it('切换连接时旧客户端的延迟响应和通知不能污染新后端', async () => {
    const first = new FakeClient();
    const second = new FakeClient();
    second.session = 'other-host';
    let created = 0;
    const model = new PanelWorkbench(() => (created++ === 0 ? first : second));
    models.push(model);
    await model.connect('http://localhost:1', token);
    const delayed = Promise.withResolvers<undefined>();
    first.close = () => delayed.promise;
    const superseded = model.connect('http://localhost:2', token);
    await model.connect('http://localhost:3', token);
    delayed.resolve(undefined);
    await superseded;
    first.observer?.({ type: 'status', status: { state: 'connected' } });
    expect(created).toBe(2);
    expect(model.state.url).toBe('http://localhost:3');
    expect(model.state.session).toBe('other-host');
  });

  it('工作状态清理后仍保留本页观察的模型过程和完整工具结果', async () => {
    const { client, model } = await setup();
    const location = { instance_id: 'main', run_id: 'run-one' };
    client.emit({
      id: BOT.work,
      location: { ...location, part: 'model_output' },
      value: {
        execution_id: 'turn-one',
        text: '处理中',
        tool_calls: [{ id: 'call-one', name: 'inspect', arguments: { text: '检查' } }],
      },
    });
    client.emit({
      id: BOT.work,
      location: { ...location, part: 'tool_results' },
      value: { turn_id: 'turn-one', results: [{ call_id: 'call-one', status: 'completed', value: '完成' }] },
    });
    client.observer?.({ type: 'snapshot', records: [] });
    expect(model.state.activities[0]?.text).toBe('处理中');
    expect(model.state.activities[0]?.results).toEqual([{ call_id: 'call-one', status: 'completed', value: '完成' }]);
  });
});

describe('多 Bot 连接与目标隔离', () => {
  it('保留两端订阅和草稿，同址复用，跨 Agent 或后端不能重试旧请求', async () => {
    const pinia = createPinia();
    setActivePinia(pinia);
    const store = useWorkbenchStore();
    const first = new FakeClient();
    const second = new FakeClient();
    first.bot = { bot_id: 'alice', display_name: 'Alice' };
    second.bot = { bot_id: 'bob', display_name: 'Bob' };
    prepared.push(first, second);
    try {
      await store.connect('http://localhost:10270', () => token);
      first.loseRequest = true;
      store.draft = 'message';
      store.submit();
      await settle();
      const message = store.state.submissions[0];
      if (!message) throw new Error('未创建请求');
      store.select('other');
      store.retry(message);
      expect(first.sent).toHaveLength(1);
      store.select('main');
      store.draft = 'alice draft';
      store.jumpTo = 'old-result';
      await store.connect('http://localhost:10271', () => token);
      expect(store.jumpTo).toBeUndefined();
      expect(first.closed).toBe(false);
      expect(store.state.bot?.bot_id).toBe('bob');
      store.retry(message);
      expect(second.sent).toHaveLength(0);
      store.draft = 'bob draft';
      await store.connect('http://localhost:10270/', () => {
        throw new Error('同址连接不应再次读取凭证');
      });
      expect(store.connections).toHaveLength(2);
      expect(store.state.url).toBe('http://localhost:10270');
      expect(store.draft).toBe('alice draft');
      store.switchBot('http://localhost:10271');
      expect(store.draft).toBe('bob draft');
      await store.disconnect();
      expect(second.closed).toBe(true);
      expect(store.state.bot?.bot_id).toBe('alice');
      prepared.push(new FakeClient());
      await store.connect('http://localhost:10271', () => token);
      expect(store.draft).toBe('');
    } finally {
      await store.disconnectAll();
      disposePinia(pinia);
      prepared.length = 0;
    }
    expect(first.closed).toBe(true);
  });

  it('添加失败释放客户端且保留选择，迟到的添加不抢用户切换', async () => {
    const pinia = createPinia();
    setActivePinia(pinia);
    const store = useWorkbenchStore();
    const first = new FakeClient();
    const failed = new FakeClient();
    failed.conversation.info = async () => {
      throw new Error('failed');
    };
    const slow = new FakeClient();
    const info = Promise.withResolvers<Awaited<ReturnType<typeof slow.conversation.info>>>();
    slow.conversation.info = () => info.promise;
    prepared.push(first, failed, slow);
    try {
      await store.connect('http://localhost:10270', () => token);
      const selected = store.state;
      await store.connect('http://localhost:10271', () => token);
      expect(store.state).toBe(selected);
      expect(store.connections).toHaveLength(1);
      expect(store.connectionError).not.toBe('');
      expect(failed.closed).toBe(true);
      const adding = store.connect('http://localhost:10272', () => token);
      await settle();
      store.switchBot('http://localhost:10270');
      info.resolve({ instance_ids: ['main'], session_id: 'third' });
      await adding;
      expect(store.connections).toHaveLength(2);
      expect(store.state).toBe(selected);
    } finally {
      await store.disconnectAll();
      disposePinia(pinia);
      prepared.length = 0;
    }
    expect(slow.closed).toBe(true);
  });

  it.each([undefined, { bot_id: 'alice', display_name: 'Alice' }])(
    '重连身份确认前隔离快照，身份变化后阻断旧归属 %j',
    async (bot) => {
      const client = new FakeClient();
      client.bot = bot;
      const { model } = await setup(client);
      client.emit({
        id: BOT.work,
        location: { instance_id: 'main', run_id: 'old', part: 'model_output' },
        value: { execution_id: 'old', text: 'old output' },
      });
      client.loseRequest = true;
      model.submit('old');
      await settle();
      const message = model.state.submissions[0];
      if (!message) throw new Error('未创建请求');
      client.observer?.({ type: 'status', status: { state: 'reconnecting' } });
      const info = Promise.withResolvers<Awaited<ReturnType<typeof client.conversation.info>>>();
      client.conversation.info = () => info.promise;
      client.emit({
        id: BOT.work,
        location: { instance_id: 'main', run_id: 'new', part: 'model_output' },
        value: { execution_id: 'new', text: 'new bot output' },
      });
      client.observer?.({ type: 'status', status: { state: 'connected' } });
      expect(model.state.activities).toHaveLength(1);
      expect(model.state.records).toHaveLength(1);
      expect(model.state.ready).toBe(false);
      info.resolve({ session_id: 'session-two', instance_ids: ['main'], bot: { bot_id: 'bob', display_name: 'Bob' } });
      await settle();
      expect(model.state.ready).toBe(false);
      expect(model.state.activities).toHaveLength(0);
      expect(model.state.records).toHaveLength(0);
      expect(model.state.submissions).toHaveLength(0);
      expect(client.closed).toBe(true);
      model.retry(message);
      expect(client.sent).toHaveLength(1);
    },
  );
});

it('附件读取期间切换后端，迟到结果仅归原连接，移除重加后丢弃', async () => {
  const readers: EventTarget[] = [];
  vi.stubGlobal(
    'FileReader',
    class extends EventTarget {
      result = 'data:text/plain;base64,eA==';
      readAsDataURL() {
        readers.push(this);
      }
    },
  );
  const pinia = createPinia();
  setActivePinia(pinia);
  const store = useWorkbenchStore();
  prepared.push(new FakeClient(), new FakeClient());
  try {
    await store.connect('http://localhost:10270', () => token);
    const reading = store.addFiles([new File(['x'], 'sample.txt')]);
    await store.connect('http://localhost:10271', () => token);
    expect(store.readingFiles).toBe(false);
    const firstReader = readers[0];
    if (!firstReader) throw new Error('未开始读取附件');
    firstReader.dispatchEvent(new Event('load'));
    await reading;
    expect(store.files).toHaveLength(0);
    store.switchBot('http://localhost:10270');
    expect(store.files).toHaveLength(1);
    const removed = store.addFiles([new File(['x'], 'another.txt')]);
    await store.disconnect();
    prepared.push(new FakeClient());
    await store.connect('http://localhost:10270', () => token);
    const secondReader = readers[1];
    if (!secondReader) throw new Error('未开始第二次附件读取');
    secondReader.dispatchEvent(new Event('load'));
    await removed;
    expect(store.files).toHaveLength(0);
  } finally {
    await store.disconnectAll();
    disposePinia(pinia);
    prepared.length = 0;
    vi.unstubAllGlobals();
  }
});

it('取消尚在握手的添加仅关闭待添加连接，保留已添加对象及其草稿', async () => {
  const pinia = createPinia();
  setActivePinia(pinia);
  const store = useWorkbenchStore();
  const current = new FakeClient();
  const pending = new FakeClient();
  const handshake = Promise.withResolvers<undefined>();
  pending.subscribe = () => ({ ready: handshake.promise, status: { state: 'connected' } });
  pending.close = async () => {
    pending.closed = true;
    handshake.reject(new Error('握手已关闭'));
  };
  prepared.push(current, pending);
  try {
    await store.connect('http://localhost:10270', () => token);
    store.draft = 'current draft';
    const selected = store.state;
    const adding = store.connect('http://localhost:10271', () => token);
    await settle();
    expect(store.connecting).toBe(true);
    await store.cancelConnect();
    await adding;
    expect(pending.closed).toBe(true);
    expect(current.closed).toBe(false);
    expect(store.state).toBe(selected);
    expect(store.connections).toHaveLength(1);
    expect(store.draft).toBe('current draft');
    expect(store.connecting).toBe(false);
    expect(store.connectionError).toBe('');
  } finally {
    await store.disconnectAll();
    disposePinia(pinia);
    prepared.length = 0;
  }
});

it('拒绝带路径或内嵌凭证的地址与无效令牌，不将其交给客户端', async () => {
  const factory = vi.fn(() => new FakeClient());
  const model = new PanelWorkbench(factory);
  models.push(model);
  await model.connect('http://localhost:10270/path', token);
  await model.connect('http://user:private@localhost:10270', token);
  await model.connect('http://localhost:10270', 'private');
  expect(factory).not.toHaveBeenCalled();
  expect(JSON.stringify(model.state)).not.toContain('private');
});
