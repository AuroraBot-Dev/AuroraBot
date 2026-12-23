import type { RunGroup } from '../types/workbench.ts';

import { computed } from 'vue';

import { defineStore, storeToRefs } from 'pinia';

import { BOT } from '../constants/bot.ts';
import { useWorkbenchStore } from '../stores/workbench.ts';
import { object } from '../utils/state.ts';

/** 将共享观察状态投影为当前实例的交流视图，不推断执行终态。 */
const useConversationStore = defineStore('conversation', () => {
  const store = useWorkbenchStore();
  const submissions = computed(() =>
    store.state.submissions.filter((item) => item.request.instance_id === store.state.instance),
  );
  const pending = computed(() => submissions.value.filter((item) => !item.receipt));
  const busy = computed(() => store.state.submissions.some((item) => item.status === 'sending'));
  const groups = computed(() => {
    const runs = new Map<string, RunGroup>();
    function group(session: string, id: string, order: number): RunGroup {
      const key = JSON.stringify([session, id]);
      let run = runs.get(key);
      if (!run) {
        run = { key, order, id, session, messages: [], activities: [] };
        runs.set(key, run);
      }
      run.order = Math.min(run.order, order);
      return run;
    }
    for (const item of submissions.value) {
      if (item.receipt) group(item.receipt.session_id, item.receipt.run_id, item.order).messages.push(item);
    }
    for (const item of store.state.activities) {
      if (item.instance === store.state.instance) group(item.session, item.run, item.order).activities.push(item);
    }
    return [...runs.values()].toSorted((left, right) => left.order - right.order);
  });
  const history = computed(() => {
    const record = store.state.records.find(
      (item) => item.id === BOT.messages && item.location.instance_id === store.state.instance,
    );
    const messages = object(record?.value)?.messages;
    return Array.isArray(messages) ? messages : [];
  });
  const current = computed(() =>
    object(
      store.state.records.find((item) => item.id === BOT.run && item.location.instance_id === store.state.instance)
        ?.value,
    ),
  );
  const recent = computed(() =>
    groups.value
      .slice(-30)
      .toReversed()
      .map((group) => ({
        key: group.key,
        title:
          group.messages[0]?.request.text.trim().split('\n', 1)[0]?.slice(0, 80) ||
          group.messages[0]?.request.files?.[0]?.name ||
          group.activities[0]?.text.slice(0, 80) ||
          `运行 ${group.id.slice(0, 8)}`,
      })),
  );
  return { recent, busy, current, groups, history, pending };
});

export function useConversation() {
  return storeToRefs(useConversationStore());
}
