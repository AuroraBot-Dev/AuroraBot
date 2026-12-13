import type { Kind, Point, Snapshot } from './plan';

import { computed, ref, shallowRef } from 'vue';

import { defineStore } from 'pinia';

import { declaration, ends, indexPlan, related } from './plan';

interface Location {
  tab: 'graph' | 'manifest' | 'plugin';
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
  const file = ref('catalog');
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
  const index = computed(() => indexPlan(snapshot.value?.plan));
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
    if (tab === 'graph' && !instance.value) {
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

  let generation = 0;
  async function load(key = file.value) {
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
      if (!data.plan || changed) mode.value = 'plugins';
    } catch (error_) {
      if (request !== generation) return;
      error.value = String(error_);
      mode.value = 'plugins';
    } finally {
      if (request === generation) {
        loading.value = false;
        dock.value = problems.value.length > 0 ? 'problems' : 'output';
      }
    }
  }
  return {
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
