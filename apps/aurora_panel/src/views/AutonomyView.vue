<script setup lang="ts">
import type { AutonomyEntry, TraceReceipt } from '../types/autonomy';

import { computed, ref, watch } from 'vue';

import { KunInput, KunSplitPane } from '@kungal/ui-vue';
import { ArrowLeft, Search } from '@lucide/vue';

import { useWorkbenchStore } from '../stores/workbench';
import { object } from '../utils/state';

const store = useWorkbenchStore();
const query = ref('');
const silenceOnly = ref(false);
const selectedId = ref('');
const details = ref(false);
const record = computed(() =>
  store.state.records.find(
    (item) => item.id === 'org.aurora.bot:state/autonomy_trace' && item.location.instance_id === store.state.instance,
  ),
);
const entries = computed(() => {
  const value = object(record.value?.value);
  return Array.isArray(value?.entries) ? (value.entries as unknown as AutonomyEntry[]).slice(-64).toReversed() : [];
});
const isSilent = (entry: AutonomyEntry) => entry.choice === 'observe' && entry.disposition === 'observed';
const filtered = computed(() => {
  const text = query.value.trim().toLowerCase();
  return entries.value.filter(
    (entry) =>
      (!silenceOnly.value || isSilent(entry)) &&
      (!text ||
        entry.id.toLowerCase().includes(text) ||
        entry.references.some((reference) =>
          [
            reference.source_id,
            reference.message_id,
            reference.record_id,
            reference.journal_id,
            reference.note_id,
          ].some((value) => value?.toLowerCase().includes(text)),
        )),
  );
});
const selected = computed(() => filtered.value.find((entry) => entry.id === selectedId.value));

const memories = computed(
  () => selected.value?.actions.flatMap((action) => (action.memory ? [action.memory] : [])) ?? [],
);
const wakeSummary = computed(() => countLabels(selected.value?.wakes.map((wake) => wake.status) ?? [], wakeStatuses));
const toolSummary = computed(() =>
  countLabels(selected.value?.actions.map((action) => action.outcome) ?? [], outcomes),
);
function countLabels(values: string[], labels: Record<string, string>) {
  const counts = new Map<string, number>();
  for (const value of values) counts.set(value, (counts.get(value) ?? 0) + 1);
  return [...counts].map(([value, count]) => `${labels[value] ?? '未知状态'} ${count}`).join(' · ');
}
function isAdmitted(receipt: TraceReceipt | undefined) {
  return (
    !!receipt &&
    !!selected.value?.admissions.some(
      (admission) => admission.guidance_id === receipt.guidance_id && admission.sequence === receipt.sequence,
    )
  );
}
function wakeAccepted(wake: AutonomyEntry['wakes'][number]) {
  return isAdmitted(wake.receipt);
}

watch(
  [() => store.targetKey, () => store.state.session, () => store.state.ready],
  () => {
    selectedId.value = '';
    details.value = false;
    query.value = '';
    silenceOnly.value = false;
  },
  { flush: 'sync' },
);
watch(selected, (entry) => {
  if (!entry) details.value = false;
});
const choices: Record<string, string> = {
  observe: '继续观察',
  attend_events: '关注环境变化',
  review_work: '复查工作',
  forward: '原样转交',
};
const dispositions: Record<string, string> = {
  observed: '已观察',
  submitted: '已投递',
  no_material: '无可用材料',
  busy: '运行忙碌',
  pending: '等待确认',
  failed: '处理失败',
  paused: '自动引导已暂停',
  uncertain: '结果不确定，待核对',
};
const wakeStatuses: Record<string, string> = {
  scheduled: '等待到期',
  pending: '等待确认',
  submitted: '已投递',
  cancelled: '已取消',
  expired: '已过期',
  uncertain: '结果不确定，待核对',
};
const outcomes: Record<string, string> = {
  not_executed: '未执行',
  unknown: '结果未知，须核实',
  completed: '工具返回成功',
  failed: '工具返回错误',
};
const kinds = { world_event: '世界事件', world_environment: '环境观察', work_note: '工作笔记' };
const time = (seconds: number) => new Date(seconds * 1000).toLocaleString('zh-CN', { hour12: false });
</script>

<template>
  <section class="autonomy flex min-h-0 flex-1 flex-col" aria-label="自主行为追查">
    <header class="trace-intro">
      <h1>自主行为</h1>
      <p>从一条消息或环境变化，查看当前 Agent 的决定、计划与行动结果。</p>
      <p class="muted">保留最近 64 条记录。较早的记录和部分详情可能已被裁剪。</p>
    </header>
    <p v-if="!store.state.ready" class="empty" role="status" data-testid="autonomy-disconnected">
      连接未就绪，请连接当前 Bot 后查看自主行为。
    </p>
    <p v-else-if="!record" class="empty" role="status" data-testid="autonomy-unavailable">
      当前 Agent 尚未提供自主行为记录。可能未启用追查，或尚未产生记录。
    </p>
    <template v-else>
      <div class="trace-filters flex flex-wrap items-center gap-3">
        <KunInput
          :model-value="query"
          @update:model-value="query = String($event)"
          size="sm"
          aria-label="查找自主行为"
          placeholder="来源、消息 ID、记录 ID 或笔记 ID"
          is-clearable
        >
          <template #prefix><Search :size="15" /></template>
        </KunInput>
        <label class="silence-filter flex items-center gap-2">
          <input v-model="silenceOnly" type="checkbox" data-testid="autonomy-silence" />
          仅主动沉默
        </label>
        <small class="muted">{{ filtered.length }} / {{ entries.length }} 条 · 最新在前</small>
      </div>
      <KunSplitPane
        class="min-h-0 flex-1"
        aria-label="自主行为记录与详情"
        :size="300"
        :min-size="220"
        :max-size="440"
        stack-below="md"
        :show-pane="details ? 'end' : 'start'"
      >
        <template #start>
          <div class="trace-list h-full overflow-auto" aria-label="自主行为记录">
            <button
              v-for="entry in filtered"
              :key="entry.id"
              class="trace-item nav-option"
              :class="{ 'is-silent': isSilent(entry) }"
              :aria-pressed="selectedId === entry.id"
              :data-trace-id="entry.id"
              @click="
                selectedId = entry.id;
                details = true;
              "
            >
              <span class="flex items-center justify-between gap-2">
                <strong>{{ isSilent(entry) ? '主动沉默' : (choices[entry.choice ?? ''] ?? '未作选择') }}</strong>
                <small>{{ dispositions[entry.disposition] ?? '未知处置' }}</small>
              </span>
              <time>{{ time(entry.at) }}</time>
              <small class="identifier"
                >{{
                  entry.references[0]?.message_id ??
                  entry.references[0]?.record_id ??
                  entry.references[0]?.note_id ??
                  entry.id
                }}{{ entry.references.length > 1 ? ` 等 ${entry.references.length} 条` : '' }}</small
              >
            </button>
            <p v-if="!filtered.length" class="empty" role="status">
              {{
                entries.length ? '没有匹配记录。主动沉默仅指选择继续观察且处置为已观察。' : '已提供追查状态，尚无记录。'
              }}
            </p>
          </div>
        </template>
        <template #end>
          <article
            v-if="selected"
            class="trace-detail h-full overflow-auto"
            :key="store.targetKey + selected.id"
            data-testid="autonomy-detail"
          >
            <button class="trace-back flex items-center gap-2" @click="details = false">
              <ArrowLeft :size="15" />返回记录
            </button>
            <header class="detail-heading" :class="{ 'silent-heading': isSilent(selected) }">
              <h2>{{ isSilent(selected) ? '主动沉默' : (choices[selected.choice ?? ''] ?? '未作选择') }}</h2>
              <p>{{ dispositions[selected.disposition] ?? '未知处置' }} · {{ time(selected.at) }}</p>
              <p v-if="isSilent(selected)" class="muted">本次选择继续观察，没有主动提交引导。</p>
            </header>
            <dl class="trace-overview" aria-label="自主行为概览" data-testid="autonomy-overview">
              <div>
                <dt>已接纳的引导</dt>
                <dd data-testid="autonomy-admission-count">{{ selected.admissions.length }}</dd>
                <p
                  v-if="!selected.admissions.length || (selected.receipt && !isAdmitted(selected.receipt))"
                  class="muted"
                  data-testid="autonomy-not-admitted"
                >
                  {{ selected.receipt ? '本次投递未见实际接纳' : '未见实际接纳' }}
                </p>
                <p v-if="selected.admissions.some((admission) => admission.shared)" class="muted">含共享运行</p>
              </div>
              <div>
                <dt>计划与唤醒</dt>
                <dd>{{ wakeSummary || '未见关联计划' }}</dd>
                <p v-if="selected.wakes.length" class="muted">
                  实际接纳唤醒
                  <span data-testid="autonomy-wake-admission-count">{{
                    selected.wakes.filter(wakeAccepted).length
                  }}</span>
                  / {{ selected.wakes.length }}
                </p>
              </div>
              <div>
                <dt>工具结果</dt>
                <dd>{{ toolSummary || '未见同运行工具记录' }}</dd>
              </div>
              <div>
                <dt>记忆写入</dt>
                <dd v-if="!memories.length">未见写入</dd>
                <dd v-for="(memory, index) in memories.slice(0, 3)" :key="index" class="identifier">
                  {{ memory.memory_id }} · 版本 {{ memory.revision }}
                </dd>
                <p v-if="memories.length > 3" class="muted">另有 {{ memories.length - 3 }} 项，展开工具结果核对。</p>
              </div>
            </dl>
            <p class="muted trace-explanation">
              引导可能在后续运行中接纳。一次运行可以处理多条输入，工具结果可能与多条输入相关。
            </p>
            <p v-if="selected.truncated || selected.omitted > 0" class="trace-notice">
              本条记录有省略或截断{{
                selected.omitted > 0 ? `，省略 ${selected.omitted} 条` : ''
              }}，无法据此还原完整历史。
            </p>
            <details class="trace-section">
              <summary>观察引用 · {{ selected.references.length }} 条</summary>
              <ul v-if="selected.references.length">
                <li v-for="(reference, index) in selected.references" :key="index" class="trace-card">
                  <strong>{{ kinds[reference.kind] ?? '未知引用' }}</strong>
                  <dl>
                    <template v-if="reference.source_id">
                      <dt>来源</dt>
                      <dd>{{ reference.source_id }}</dd>
                    </template>
                    <template v-if="reference.message_id">
                      <dt>消息 ID</dt>
                      <dd>{{ reference.message_id }}</dd>
                    </template>
                    <template v-if="reference.journal_id">
                      <dt>归档 ID</dt>
                      <dd>{{ reference.journal_id }}</dd>
                    </template>
                    <template v-if="reference.record_id">
                      <dt>记录 ID</dt>
                      <dd>{{ reference.record_id }}</dd>
                    </template>
                    <template v-if="reference.sequence !== undefined">
                      <dt>序号</dt>
                      <dd>{{ reference.sequence }}</dd>
                    </template>
                    <template v-if="reference.note_id">
                      <dt>笔记 ID</dt>
                      <dd>{{ reference.note_id }} · 版本 {{ reference.revision }}</dd>
                    </template>
                  </dl>
                  <p v-if="reference.abridged" class="muted">观察时正文已缩略</p>
                </li>
              </ul>
              <p v-else class="muted">未记录观察引用</p>
            </details>
            <details class="trace-section">
              <summary>投递与实际接纳 · {{ selected.admissions.length }} 条接纳</summary>
              <dl class="trace-card">
                <dt>追查记录 ID</dt>
                <dd>{{ selected.id }}</dd>
                <template v-if="selected.receipt">
                  <dt>投递引导 ID</dt>
                  <dd>{{ selected.receipt.guidance_id }}</dd>
                  <dt>投递序号</dt>
                  <dd>{{ selected.receipt.sequence }}</dd>
                  <dt>目标运行 ID</dt>
                  <dd>{{ selected.receipt.run_id }}</dd>
                </template>
              </dl>
              <p v-if="!selected.receipt" class="muted">未见投递回执</p>
              <p v-if="!selected.admissions.length" class="muted">未见实际接纳，不能仅凭投递回执判断已接纳。</p>
              <ul v-else>
                <li v-for="admission in selected.admissions" :key="admission.guidance_id" class="trace-card">
                  <strong>{{ admission.shared ? '实际已接纳 · 共享运行' : '实际已接纳' }}</strong>
                  <dl>
                    <dt>引导 ID</dt>
                    <dd>{{ admission.guidance_id }}</dd>
                    <dt>接纳序号</dt>
                    <dd>{{ admission.sequence }}</dd>
                    <dt>运行 ID</dt>
                    <dd>{{ admission.run_id }}</dd>
                  </dl>
                </li>
              </ul>
            </details>
            <details class="trace-section">
              <summary>计划到期与唤醒 · {{ selected.wakes.length }} 项</summary>
              <ul v-if="selected.wakes.length">
                <li v-for="wake in selected.wakes" :key="`${wake.wake_id}:${wake.revision}`" class="trace-card">
                  <strong>{{ wakeStatuses[wake.status] ?? '未知状态' }}</strong>
                  <p>{{ time(wake.due_at) }} 到期 · {{ wakeAccepted(wake) ? '实际已接纳唤醒' : '未见唤醒实际接纳' }}</p>
                  <dl>
                    <dt>唤醒 ID</dt>
                    <dd>{{ wake.wake_id }} · 版本 {{ wake.revision }}</dd>
                    <dt>创建运行</dt>
                    <dd>{{ wake.run_id }}</dd>
                    <dt>调用 ID</dt>
                    <dd>{{ wake.call_id }}</dd>
                    <template v-if="wake.receipt">
                      <dt>投递引导 ID</dt>
                      <dd>{{ wake.receipt.guidance_id }}</dd>
                      <dt>投递序号</dt>
                      <dd>{{ wake.receipt.sequence }}</dd>
                      <dt>目标运行 ID</dt>
                      <dd>{{ wake.receipt.run_id }}</dd>
                    </template>
                  </dl>
                </li>
              </ul>
              <p v-else class="muted">未见关联唤醒计划</p>
            </details>
            <details class="trace-section">
              <summary>工具结果与记忆 · {{ selected.actions.length }} 项</summary>
              <ul v-if="selected.actions.length">
                <li
                  v-for="action in selected.actions"
                  :key="`${action.run_id}:${action.turn_id}:${action.call_id}`"
                  class="trace-card"
                >
                  <strong>{{ action.name }} · {{ outcomes[action.outcome] ?? '未知结果' }}</strong>
                  <dl>
                    <dt>运行 ID</dt>
                    <dd>{{ action.run_id }}</dd>
                    <dt>轮次 ID</dt>
                    <dd>{{ action.turn_id }}</dd>
                    <dt>调用 ID</dt>
                    <dd>{{ action.call_id }}</dd>
                    <template v-if="action.memory">
                      <dt>记忆 ID</dt>
                      <dd>{{ action.memory.memory_id }} · 版本 {{ action.memory.revision }}</dd>
                    </template>
                    <template v-if="action.note">
                      <dt>笔记 ID</dt>
                      <dd>{{ action.note.note_id }} · 版本 {{ action.note.revision }}</dd>
                    </template>
                  </dl>
                </li>
              </ul>
              <p v-else class="muted">未见同运行工具记录</p>
              <p class="muted">工具返回成功不等于外部事实已确认；未知结果须核实，不自动重试。</p>
            </details>
          </article>
          <p v-else class="empty">选择一条记录，查看观察、接纳与后续结果。</p>
        </template>
      </KunSplitPane>
    </template>
  </section>
</template>

<style scoped>
.trace-intro {
  padding: 20px 24px 12px;
}

h1,
h2 {
  font-size: var(--text-lg);
  font-weight: 600;
}

p {
  margin-top: 7px;
  line-height: 1.65;
}

.trace-intro p,
.trace-filters,
.trace-item,
.trace-detail {
  font-size: var(--type-secondary);
}

.trace-filters {
  padding: 0 24px 16px;
  border-bottom: 1px solid var(--border);
}

.trace-filters > :first-child {
  flex: 1 1 220px;
}

.silence-filter {
  white-space: nowrap;
  accent-color: var(--color-primary);
  cursor: pointer;
}

.trace-list {
  padding: 10px;
  border-right: 1px solid var(--border);
}

.trace-item {
  display: block;
  width: 100%;
  padding: 14px;
  margin-bottom: 4px;
  text-align: left;
}

.trace-item time,
.trace-item > small {
  display: block;
  margin-top: 6px;
  color: var(--sub);
}

.trace-detail {
  padding: 20px clamp(18px, 3vw, 36px) 32px;
}

.trace-back {
  display: none;
  margin-bottom: 18px;
  color: var(--sub);
}

.trace-notice {
  padding: 12px;
  color: var(--sub);
  background: var(--hover);
  border-radius: var(--radius-control);
}

.trace-section {
  margin-top: 12px;
}

ul {
  padding: 0;
  list-style: none;
}

.trace-card {
  padding: 12px 0;
  border-bottom: 1px solid var(--border);
}

dl {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 6px 16px;
  margin-top: 8px;
}

dt {
  color: var(--sub);
}

dd,
.identifier,
.trace-card strong {
  overflow-wrap: anywhere;
}

dd {
  margin: 0;
}

.empty {
  padding: 28px;
  color: var(--sub);
}

.trace-overview {
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px 20px;
  padding: 16px;
  margin-top: 16px;
  background: var(--hover);
  border-radius: var(--radius-control);
}

.trace-overview dt {
  margin-bottom: 6px;
  font-size: var(--type-caption);
}

.trace-overview dd {
  font-weight: 600;
  line-height: 1.6;
}

.trace-overview p {
  margin-top: 4px;
  font-size: var(--type-caption);
}

.silent-heading h2,
.trace-item.is-silent strong {
  color: var(--accent);
}

.trace-explanation {
  font-size: var(--type-caption);
}

.trace-section > summary {
  display: flex;
  gap: 10px;
  align-items: center;
  padding-block: 10px;
  font-weight: 600;
  cursor: pointer;
  border-bottom: 1px solid var(--border);
}

.trace-section > summary::before {
  width: 7px;
  height: 7px;
  margin-inline: 3px;
  color: var(--sub);
  content: '';
  border-top: 1.5px solid;
  border-right: 1.5px solid;
  transform: rotate(45deg);
}

.trace-section[open] > summary::before {
  color: var(--accent);
  transform: rotate(135deg);
}

.trace-section > summary:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

@media (width < 768px) {
  .trace-back {
    display: flex;
  }

  .trace-intro {
    padding: 16px 18px 12px;
  }

  .trace-filters {
    padding-inline: 18px;
  }
}
</style>
