import type { Point } from '../shared/plan';

import { computed, ref, watch } from 'vue';

import { defineStore } from 'pinia';

import { indexPlan, same } from '../shared/plan';
import { useWorkspace } from '../shared/workspace';
import { identities, indexAgents } from './agents';

export const useAgents = defineStore('agents', () => {
  const w = useWorkspace();
  const graph = computed(() => indexAgents(w.index, w.snapshot?.lifecycle ?? []));
  const disk = computed(() =>
    indexAgents(indexPlan(w.snapshot?.plan, w.catalog, w.snapshot?.lifecycle), w.snapshot?.lifecycle ?? []),
  );
  const selected = ref('');
  const current = computed(() => graph.value.agents.get(selected.value) ?? graph.value.agents.values().next().value);
  const visible = computed(() => !!current.value && !w.project && !w.loading);
  const page = ref<'assets' | 'flow' | 'ids'>('flow');
  const asset = ref('');
  const search = ref('');
  const shared = ref(false);
  const stage = ref('');
  const plug = ref<Point>();
  const lookup = ref<Point>();
  const ids = computed(() =>
    current.value
      ? identities(current.value, w.index, w.catalog, w.snapshot?.plan?.plugins ?? [], w.snapshot?.assets)
      : [],
  );

  function flow(slot = '', point?: Point) {
    stage.value = slot;
    plug.value = point;
    page.value = 'flow';
  }
  function choose(name: string) {
    selected.value = name;
    asset.value = '';
    search.value = '';
    shared.value = false;
    lookup.value = undefined;
    flow();
    w.project = false;
  }
  watch(
    () => w.file,
    () => choose(''),
  );
  function showAsset(name: string) {
    if (!current.value?.members.has(name)) {
      w.locate(name);
      return;
    }
    asset.value = name;
    search.value = '';
    shared.value = false;
    page.value = 'assets';
  }
  function showId(point?: Point) {
    lookup.value = point;
    page.value = 'ids';
  }
  function assembly(mode: 'instances' | 'plugins', name = current.value?.name, slot?: string) {
    w.project = true;
    w.mode = mode;
    w.search = '';
    if (name) w.canvas(name);
    if (slot && name) w.showPorts(name, slot);
    else w.showPorts();
  }
  function stagesFor(point: Point) {
    return w.index.groups
      .filter(
        (g) => g.kind === 'call' && g.from?.name === current.value?.name && g.targets.some((t) => same(t.to, point)),
      )
      .flatMap((g) => g.from ?? []);
  }
  function users(name: string) {
    return graph.value.consumers.get(name) ?? [];
  }
  function fileUsers(path: string, onDisk = false) {
    const { consumers } = onDisk ? disk.value : graph.value;
    return [
      ...new Set(
        Object.entries(w.snapshot?.assets ?? {}).flatMap(([id, file]) =>
          file.path === path ? (consumers.get(id) ?? []) : [],
        ),
      ),
    ];
  }
  return {
    current,
    visible,
    graph,
    choose,
    page,
    flow,
    asset,
    search,
    shared,
    showAsset,
    ids,
    lookup,
    showId,
    assembly,
    stage,
    plug,
    stagesFor,
    users,
    fileUsers,
  };
});
