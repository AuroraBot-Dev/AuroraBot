import type { RunGroup } from '../types/workbench.ts';

import { computed } from 'vue';

import { BOT } from '../constants/bot.ts';
import { useWorkbenchStore } from '../stores/workbench.ts';
import { object } from '../utils/state.ts';

/** 将共享观察状态投影为当前实例的交流视图，不推断执行终态。 */
export function useConversation() {
  const store = useWorkbenchStore();
  const submissions = computed(() =>
    store.state.submissions.filter((item) => item.request.instance_id === store.state.instance),
  );
  const pending = computed(() => submissions.value.filter((item) => !item.receipt));
  const busy = computed(() => store.state.submissions.some((item) => item.status === 'sending'));
  const groups = computed(() => {
    const runs = new Map<string, RunGroup>();
    function group(session: string, id: string): RunGroup {
      const key = JSON.stringify([session, id]);
      let run = runs.get(key);
      if (!run) {
        run = { id, session, messages: [], activities: [] };
        runs.set(key, run);
      }
      return run;
    }
    for (const item of submissions.value) {
      if (item.receipt) group(item.receipt.session_id, item.receipt.run_id).messages.push(item);
    }
    for (const item of store.state.activities) {
      if (item.instance === store.state.instance) group(item.session, item.run).activities.push(item);
    }
    return [...runs.values()];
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
  return { busy, current, groups, history, pending };
}
