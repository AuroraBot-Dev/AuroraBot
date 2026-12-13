import type { Kind, Point, Snapshot } from './plan';

import { computed, ref, shallowRef } from 'vue';

import { defineStore } from 'pinia';

import { useDraft } from './draft';
import { declaration, ends, indexPlan, related } from './plan';

interface Location {
  tab: 'canvas' | 'graph' | 'manifest' | 'plugin';
  plugin: string;
  component: string;
  instance: string;
  kind: Kind;
  point?: Point;
  depth: number;
  scroll: number;
}

function initial(): Location {
  return { tab: 'plugin', plugin: '', component: '', instance: '', kind: 'resource', depth: 1, scroll: 0 };
}

export const useWorkspace = defineStore('workspace', () => {
  const snapshot = shallowRef<Snapshot>();
  const file = ref('default');
  const loading = ref(false);
  const error = ref('');
  const notice = ref('');
  const dock = ref('output');
  const mode = ref('plugins');
  const search = ref('');
  const list = ref(false);
  const current = ref(initial());
  const past = ref<Location[]>([]);
  const future = ref<Location[]>([]);
  const files = ref<Record<string, string>>({});
  const catalog = computed(() => new Map(Object.entries(snapshot.value?.plugins ?? {})));
  const draft = useDraft(
    () => snapshot.value?.plan,
    () => catalog.value,
  );
  const index = computed(() => indexPlan(draft.plan.value, catalog.value));
  const focus = ref('');
  const all = ref(false);
  const addedAt = new Map<string, { x: number; y: number }>();
  const canvasKey = ref(0);
  function canvas(name: string, center = true) {
    const spec = index.value.instances.get(name);
    if (!spec) return;
    if (center || !focus.value) focus.value = name;
    go({ tab: 'canvas', plugin: spec.plugin, component: spec.component, instance: name, point: undefined });
  }
  function add(plugin: string, component: string, position?: { x: number; y: number }) {
    let name = component;
    let suffix = 2;
    while (index.value.instances.has(name)) name = `${component}_${suffix++}`;
    draft.edit({ kind: 'add', name, plugin, component });
    if (!index.value.instances.has(name)) return;
    if (position) addedAt.set(name, position);
    else addedAt.delete(name);
    canvas(name, !position);
    dock.value = problems.value.length > 0 ? 'problems' : 'changes';
  }
  function repairSelection() {
    const fallback = index.value.instances.keys().next().value ?? '';
    if (!index.value.instances.has(focus.value)) focus.value = fallback;
    if (current.value.instance && !index.value.instances.has(current.value.instance)) {
      if (focus.value) canvas(focus.value);
      else openPlugin(current.value.plugin);
    }
    past.value = past.value.filter(validLocation);
    future.value = future.value.filter(validLocation);
  }
  function validLocation(loc: Location) {
    return !loc.instance || index.value.instances.has(loc.instance);
  }
  function step(back: boolean) {
    const count = index.value.instances.size;
    draft.step(back);
    repairSelection();
    if (index.value.instances.size > count) {
      const restored = [...index.value.instances.keys()].at(-1);
      if (restored) canvas(restored, !addedAt.has(restored));
    }
  }
  function reset() {
    draft.clear();
    addedAt.clear();
    repairSelection();
    canvasKey.value++;
  }
  const plugin = computed(() => catalog.value.get(current.value.plugin));
  const instances = computed(() =>
    [...index.value.instances].filter(([, spec]) => spec.plugin === current.value.plugin),
  );
  const instance = computed(() => index.value.instances.get(current.value.instance));
  const problems = computed(() => [error.value, notice.value, ...index.value.problems].filter(Boolean));
  const groups = computed(() => {
    const { kind, instance, point, depth } = current.value;
    return related(
      index.value.groups.filter((g) => g.kind === kind),
      instance,
      point,
      depth,
    );
  });
  const references = computed(() => {
    const { point, instance: name } = current.value;
    return related(index.value.groups, name, point);
  });

  function go(changes: Partial<Location>) {
    past.value.push(current.value);
    future.value = [];
    current.value = { ...current.value, scroll: 0, ...changes };
  }
  function move(back: boolean) {
    const next = (back ? past : future).value.pop();
    if (!next) return;
    (back ? future : past).value.push(current.value);
    current.value = next;
    if (next.tab === 'canvas') focus.value = next.instance;
  }
  function openPlugin(name: string, component?: string) {
    const target = catalog.value.get(name);
    if (!target) return;
    go({ ...initial(), plugin: name, component: component ?? Object.keys(target.manifest.components ?? {})[0] ?? '' });
  }
  function openInstance(name: string, kind?: Kind, point?: Point) {
    const spec = index.value.instances.get(name);
    if (!spec) return;
    const first = index.value.groups.find((g) => ends(g).some((p) => p.name === name));
    go({
      tab: 'graph',
      plugin: spec.plugin,
      component: spec.component,
      instance: name,
      kind: kind ?? first?.kind ?? 'resource',
      point,
      depth: 1,
    });
  }
  function tab(tab: Location['tab']) {
    if (tab === 'canvas') {
      canvas(
        instance.value
          ? current.value.instance
          : (instances.value.find(([, spec]) => spec.component === current.value.component)?.[0] ?? focus.value),
      );
    } else if (tab === 'graph' && !instance.value) {
      const name = instances.value.find(([, spec]) => spec.component === current.value.component)?.[0];
      if (name) openInstance(name);
    } else go({ tab });
  }
  function filter(kind: Kind, point?: Point) {
    go({ tab: 'graph', kind, point, depth: point ? 1 : current.value.depth });
  }
  function matches(name: string, id = '') {
    const entry = catalog.value.get(name);
    const query = search.value.trim().toLowerCase();
    if (!query) return true;
    return (
      entry &&
      [
        id,
        name,
        declaration(entry).title,
        ...Object.keys(entry.manifest.components ?? {}),
        ...Object.values(entry.manifest.definitions).map((d) => d.id),
      ].some((v) => v?.toLowerCase().includes(query))
    );
  }

  function firstTab() {
    return current.value.tab === 'canvas' ? 'changes' : 'output';
  }
  let generation = 0;
  async function load(key = file.value) {
    draft.clear();
    addedAt.clear();
    all.value = false;
    focus.value = '';
    const request = ++generation;
    const previous = snapshot.value;
    const old = current.value;
    const changed = key !== file.value;
    file.value = key;
    loading.value = true;
    error.value = '';
    notice.value = '';
    past.value = [];
    future.value = [];
    snapshot.value = undefined;
    current.value = initial();
    try {
      const response = await fetch(`/__editor/${key}`, { method: 'POST', headers: { 'X-Aurora-Editor': '1' } });
      if (request !== generation) return;
      const data: Snapshot = await response.json();
      if (request !== generation) return;
      if (!response.ok) throw new Error(data.error || response.statusText);
      files.value = data.files;
      snapshot.value = data;
      error.value = data.error ?? '';

      const retain = catalog.value.has(old.plugin);
      const entry =
        (retain ? catalog.value.get(old.plugin) : [...catalog.value.values()].find((p) => p.manifest.components)) ??
        [...catalog.value.values()][0];
      if (!entry) throw new Error(data.error || '当前 Python 环境没有插件目录，请检查工作区安装。');
      const spec = index.value.instances.get(old.instance);
      const compatible = !changed && previous?.python === data.python && previous?.files[key] === data.files[key];
      if (
        compatible &&
        retain &&
        ((!old.instance && (!old.component || Object.hasOwn(entry.manifest.components ?? {}, old.component))) ||
          (spec && spec.plugin === old.plugin && spec.component === old.component))
      ) {
        current.value = { ...old };
        if (old.point && references.value.length === 0) {
          current.value.point = undefined;
          notice.value = '所选端口已无对应关系，已返回实例。';
        }
      } else {
        if (!changed && old.plugin) notice.value = '原选择不在当前计划或目录中，已返回插件库。';
        const components = entry.manifest.components ?? {};
        current.value = {
          ...initial(),
          plugin: entry.name,
          component:
            retain && Object.hasOwn(components, old.component) ? old.component : (Object.keys(components)[0] ?? ''),
        };
      }
      const first = index.value.instances.keys().next().value;
      if (first) {
        focus.value = key === 'default' && index.value.instances.has('cadence') ? 'cadence' : first;
        if (instance.value) focus.value = current.value.instance;
        if (changed || !previous || !retain) {
          canvas(focus.value);
          past.value = [];
          mode.value = 'instances';
          search.value = '';
        }
      } else mode.value = 'plugins';
    } catch (error_) {
      if (request !== generation) return;
      error.value = String(error_);
      mode.value = 'plugins';
    } finally {
      if (request === generation) {
        loading.value = false;
        dock.value = problems.value.length > 0 ? 'problems' : firstTab();
      }
    }
  }
  return {
    canvas,
    focus,
    all,
    addedAt,
    canvasKey,
    add,
    reset,
    step,
    edit: draft.edit,
    changes: draft.changes,
    canUndo: draft.canUndo,
    canRedo: draft.canRedo,
    files,
    snapshot,
    file,
    loading,
    dock,
    mode,
    search,
    list,
    current,
    past,
    future,
    catalog,
    index,
    plugin,
    instances,
    instance,
    problems,
    groups,
    references,
    go,
    move,
    openPlugin,
    openInstance,
    tab,
    filter,
    matches,
    load,
  };
});
