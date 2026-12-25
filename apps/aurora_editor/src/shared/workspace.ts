import type { Call, Point, Snapshot } from './plan';

import { computed, ref, shallowRef } from 'vue';

import { defineStore } from 'pinia';

import { useDraft } from './draft';
import { callsAt, declaration, indexPlan, related, same, serialSlot } from './plan';

interface Location {
  plugin: string;
  component: string;
  instance: string;
  point?: Point;
}

function initial(): Location {
  return { plugin: '', component: '', instance: '' };
}

export function post(path: string, body?: object) {
  return fetch(`/__editor/${path}`, {
    method: 'POST',
    headers: { 'X-Aurora-Editor': '1', 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

export const useWorkspace = defineStore('workspace', () => {
  const snapshot = shallowRef<Snapshot>();
  const file = ref('');
  const generation = ref(0);
  const writing = ref(false);
  const saved = ref(false);
  const project = ref(false);
  const loading = ref(false);
  const error = ref('');
  const notice = ref('');
  const dock = ref('output');
  const mode = ref('plugins');
  const search = ref('');
  const dark = ref(localStorage.getItem('editor.theme') !== 'light');
  const collapsed = ref(localStorage.getItem('editor.collapsed') !== 'false');
  const detail = ref('');
  const ports = ref(false);
  const source = ref<null | string>(null);
  const portRequest = shallowRef({ slot: '' });
  const dragging = ref('');
  function showDock(name: string) {
    dock.value = name;
    collapsed.value = false;
  }
  /** 仅选择草稿结果面板，保留当前折叠状态。 */
  function selectDraftDock() {
    dock.value = problems.value.length > 0 ? 'problems' : 'changes';
  }
  function showPorts(owner: null | string = null, id = '') {
    source.value = owner;
    portRequest.value = { slot: id };
    ports.value = true;
  }
  function revealSlot(point: Point) {
    const lifecycle = snapshot.value?.lifecycle ?? [];
    if (lifecycle.includes(point.port)) {
      showPorts(null, point.port);
      return;
    }
    if (!source.value && serialSlot(index.value.instances.get(point.name)) === point.port) {
      const entry = index.value.groups.find(
        (g) =>
          g.kind === 'call' &&
          g.from &&
          lifecycle.includes(g.from.port) &&
          g.targets.some((t) => t.to.name === point.name),
      );
      if (entry?.from) {
        showPorts(null, entry.from.port);
        return;
      }
    }
    showPorts(point.name, point.port);
  }
  function browse(name: string) {
    if (!ports.value) {
      locate(name);
      return;
    }
    const spec = index.value.instances.get(name);
    if (spec?.slots.length) {
      canvas(name);
      showPorts(name);
      return;
    }
    const calls = index.value.groups.filter((g) => g.kind === 'call' && g.targets.some((t) => t.to.name === name));
    const slot = (calls.find((g) => g.from?.name === source.value) ?? calls[0])?.from;
    if (!slot) {
      locate(name);
      return;
    }
    canvas(name);
    revealSlot(slot);
  }
  function inspect(point: Point) {
    project.value = true;
    if (point.side === 'slot') {
      revealSlot(point);
      return;
    }
    if (point.side === 'plug') {
      const group = index.value.groups.find((g) => g.kind === 'call' && g.targets.some((t) => same(t.to, point)));
      if (group?.from) {
        revealSlot(group.from);
      }
    }
    go({ point });
    showDock('references');
  }
  const current = ref(initial());
  const past = ref<Location[]>([]);
  const future = ref<Location[]>([]);
  const files = ref<Record<string, string>>({});
  const catalog = computed(() => new Map(Object.entries(snapshot.value?.plugins ?? {})));
  const draft = useDraft(
    () => snapshot.value?.plan,
    () => catalog.value,
  );
  const index = computed(() => indexPlan(draft.plan.value, catalog.value, snapshot.value?.lifecycle));
  function callsFor(name: string, role: string) {
    const plan = draft.plan.value;
    return plan ? callsAt(plan, name, role) : [];
  }
  function wire(name: string, role: string, calls: Call[]) {
    const value = calls.toSorted((a, b) => a.priority - b.priority);
    draft.edit({ kind: 'calls', name, role, value });
    selectDraftDock();
  }
  const focus = ref('');
  const all = ref(false);
  const addedAt = new Map<string, { x: number; y: number }>();
  const canvasKey = ref(0);
  function canvas(name: string, center = true) {
    const spec = index.value.instances.get(name);
    if (!spec) return;
    if (center || !focus.value) focus.value = name;
    detail.value = '';
    go({ plugin: spec.plugin, component: spec.component, instance: name, point: undefined });
  }
  function add(plugin: string, component: string, position?: { x: number; y: number }) {
    project.value = true;
    ports.value = false;
    let name = component;
    let suffix = 2;
    while (index.value.instances.has(name)) name = `${component}_${suffix++}`;
    draft.edit({ kind: 'add', name, plugin, component });
    if (!index.value.instances.has(name)) return;
    if (position) addedAt.set(name, position);
    else addedAt.delete(name);
    canvas(name, !position);
    selectDraftDock();
  }
  function repairSelection() {
    if (source.value !== null && !index.value.instances.has(source.value)) {
      source.value = null;
      portRequest.value = { slot: '' };
    }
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
  const instance = computed(() => index.value.instances.get(current.value.instance));
  const problems = computed(() => [error.value, notice.value, ...index.value.problems].filter(Boolean));
  const canSave = computed(
    () =>
      !!snapshot.value?.bot &&
      !!snapshot.value.revision &&
      !writing.value &&
      !error.value &&
      index.value.problems.length === 0 &&
      draft.changes.value.length > 0,
  );
  const references = computed(() => {
    const { point, instance: name } = current.value;
    return related(index.value.groups, name, point);
  });

  function go(changes: Partial<Location>) {
    past.value.push(current.value);
    future.value = [];
    current.value = { ...current.value, ...changes };
  }
  function move(back: boolean) {
    const next = (back ? past : future).value.pop();
    if (!next) return;
    (back ? future : past).value.push(current.value);
    current.value = next;
    if (next.instance) focus.value = next.instance;
  }
  function openPlugin(name: string, component?: string) {
    const target = catalog.value.get(name);
    if (!target) return;
    if (focus.value) {
      detail.value = name;
    } else {
      go({
        ...initial(),
        plugin: name,
        component: component ?? Object.keys(target.manifest.components ?? {})[0] ?? '',
      });
    }
  }
  function locate(name: string) {
    project.value = true;
    ports.value = false;
    canvas(name);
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

  async function preview(rehearsal?: { fail: null | string; owner: string }) {
    const request = generation.value;
    const revision = snapshot.value?.revision;
    const changes = draft.changes.value;
    const response = await post(`${file.value}/preview`, { revision, changes, rehearsal });
    if (response.status === 413) throw new Error('草稿超过预览大小限制');
    const result = await response.json();
    if (!response.ok || result.error || !(rehearsal ? result.frames : result.toml))
      throw new Error(result.error ?? '无法生成装配副本');
    if (request !== generation.value || changes !== draft.changes.value) throw new Error('草稿已变更，请重新预览');
    return result;
  }

  async function save() {
    if (!canSave.value) return;
    const key = file.value;
    const request = generation.value;
    writing.value = true;
    let revision: string;
    try {
      const response = await post(`${key}/save`, { revision: snapshot.value?.revision, changes: draft.changes.value });
      if (response.status === 413) throw new Error('草稿超过保存大小限制');
      const result = await response.json();
      if (!response.ok || result.error || !result.revision) throw new Error(result.error ?? '无法保存装配');
      revision = result.revision;
    } finally {
      writing.value = false;
    }
    if (request === generation.value) await load(key, revision);
  }

  async function load(key = file.value, savedRevision?: string) {
    if (writing.value) return;
    draft.clear();
    addedAt.clear();
    all.value = false;
    focus.value = '';
    detail.value = '';
    ports.value = true;
    source.value = null;
    portRequest.value = { slot: '' };
    dragging.value = '';
    const request = ++generation.value;
    const previous = snapshot.value;
    const old = current.value;
    const changed = key !== file.value;
    if (changed) {
      project.value = false;
      search.value = '';
      mode.value = 'plugins';
      files.value = {};
    }
    file.value = key;
    loading.value = !!key;
    saved.value = false;
    error.value = '';
    notice.value = '';
    past.value = [];
    future.value = [];
    snapshot.value = undefined;
    current.value = initial();
    if (!key) return;
    try {
      const response = await post(key);
      if (request !== generation.value) return;
      const data: Snapshot = await response.json();
      if (request !== generation.value) return;
      if (!response.ok || !data.files) throw new Error(data.error || response.statusText);
      if (data.bot ? key !== `bot/${data.bot.botId}` : key.startsWith('bot/'))
        throw new Error(data.error || '返回的 Bot 身份与选择不一致');
      files.value = data.files;
      snapshot.value = data;
      error.value = data.error ?? '';

      const retain = !changed && catalog.value.has(old.plugin);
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
        focus.value = first;
        if (instance.value) focus.value = current.value.instance;
        if (changed || !previous || !retain) {
          canvas(focus.value);
          past.value = [];
          mode.value = 'assets';
          search.value = '';
        }
      } else mode.value = 'plugins';
    } catch (error_) {
      if (request !== generation.value) return;
      error.value = String(error_);
      mode.value = 'plugins';
    } finally {
      if (request === generation.value) {
        if (savedRevision) {
          if (error.value) error.value = `装配已写入，重新读取失败。\n${error.value}`;
          else if (snapshot.value?.revision === savedRevision) saved.value = true;
          else notice.value = '装配已写入，磁盘版本随后发生变化，请核对。';
        }
        loading.value = false;
        dock.value = focus.value ? 'changes' : 'output';
        if (problems.value.length > 0) showDock('problems');
      }
    }
  }
  return {
    generation,
    writing,
    saved,
    canSave,
    save,
    project,
    canvas,
    callsFor,
    preview,
    wire,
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
    dark,
    collapsed,
    showDock,
    selectDraftDock,
    detail,
    ports,
    source,
    portRequest,
    showPorts,
    inspect,
    locate,
    browse,
    dragging,
    current,
    past,
    future,
    catalog,
    index,
    plugin,
    instance,
    problems,
    references,
    go,
    move,
    openPlugin,
    matches,
    load,
  };
});
