export interface Component {
  options?: string;
  summary?: string;
  resources?: string[];
  inputs?: string[];
  optional_inputs?: string[];
  resource_maps?: string[];
  states?: string[];
  optional_states?: string[];
  plugs: string[];
  slots: string[];
  role_descriptions?: Record<string, Record<string, string>>;
}

interface Contract {
  content?: { properties?: Record<string, { type?: string }>; required?: string[] };
}
interface Declaration {
  title: string;
  entry_point: string;
  requires?: string[];
  summary?: string;
}

export interface Plugin {
  name: string;
  source: string;
  distribution: { name: string; version: string };
  manifest: {
    components?: Record<string, Component>;
    contracts?: Record<string, Contract>;
    definitions: Record<string, { id: string; kind: string; summary?: string }>;
    dynamic?: Record<string, unknown>;
    plugins: Record<string, Declaration>;
  };
}

export function declaration(plugin: Plugin) {
  return (
    Object.values(plugin.manifest.plugins).find((item) => item.entry_point === plugin.name) ?? {
      title: plugin.name,
      entry_point: plugin.name,
    }
  );
}

export interface Resource {
  instance: string;
  export: string;
}
export interface Address {
  key: string;
  scope: string;
  location: Record<string, string>;
}
export interface Instance {
  plugin: string;
  component: string;
  contract: Component;
  options: Record<string, unknown>;
  states: Record<string, Address>;
  resources: Record<string, Record<string, Resource> | Resource>;
  exports: string[];
  plugs: string[];
  slots: string[];
  depends_on: string[];
}

export interface Endpoint {
  instance: string;
  id: string;
}

export interface Call {
  plug: Endpoint;
  priority: number;
}

export function callsAt(plan: Plan, name: string, role: string): Call[] {
  return plan.connections
    .filter(({ slot }) => slot.instance === name && slot.id === role)
    .map(({ plug, priority }) => ({ plug: { instance: plug.instance, id: plug.id }, priority }))
    .toSorted((a, b) => a.priority - b.priority);
}

export interface Plan {
  plugins: string[];
  instances: Record<string, Instance>;
  connections: (Call & { slot: Endpoint })[];
  collections: { collection: string; priority: number; slot: Endpoint; status: 'pending' }[];
}

export interface AssetFile {
  id: string;
  path: string;
  template: boolean;
  exists: boolean;
  ui: {
    description?: string;
    fields: Record<string, { title: string; widget?: string }>;
    title: string;
  };
}

export interface Bot {
  botId: string;
  displayName: string;
}

export interface Snapshot {
  bot?: Bot;
  root: string;
  python: string;
  files: Record<string, string>;
  plugins: Record<string, Plugin>;
  lifecycle: string[];
  assets?: Record<string, AssetFile>;
  revision?: string;
  plan?: Plan;
  error?: string;
}

export const kinds = { resource: '资源', call: '执行', state: '共享状态', dependency: '依赖', collection: '集合' };
export type Kind = keyof typeof kinds;
export interface Point {
  name: string;
  side: 'collection' | 'export' | 'input' | 'instance' | 'plug' | 'slot' | 'state';
  port: string;
  member?: string;
}

export interface Group {
  kind: Kind;
  from?: Point;
  address?: Address;
  targets: { priority?: number; to: Point }[];
}
export interface Target {
  owner: string;
  to: Point;
  priority?: number;
}

/** 生命周期按槽实例分组，只有同一实例内的优先级可比较。 */
export function slotTargets(groups: Group[], source: null | string, slot: string): Target[] {
  const targets: Target[] = [];
  for (const { kind, from, targets: attached } of groups) {
    if ((kind !== 'call' && kind !== 'collection') || from?.port !== slot || (source !== null && from.name !== source))
      continue;
    for (const target of attached) targets.push({ ...target, owner: from.name });
  }
  return source === null ? targets : targets.toSorted((a, b) => (a.priority ?? 0) - (b.priority ?? 0));
}

export function serialSlot(spec?: Instance) {
  if (spec?.plugin === 'aurora_control' && spec.component === 'serial') return spec.slots[0];
  return undefined;
}

export function collectionRules(options: Record<string, unknown> = {}) {
  const rows = [];
  if (Array.isArray(options.tools)) {
    for (const tool of options.tools) if (typeof tool?.id === 'string') rows.push(`指定工具 · ${tool.id}`);
  }
  if (Array.isArray(options.include)) for (const pattern of options.include) rows.push(`匹配 · ${pattern}`);
  if (Array.isArray(options.exclude)) for (const pattern of options.exclude) rows.push(`排除 · ${pattern}`);
  return rows;
}

export function same(a: Point, b: Point) {
  return a.name === b.name && a.side === b.side && a.port === b.port && a.member === b.member;
}
export function optionSchema(instance: Instance, plugin?: Plugin) {
  const key = instance.contract.options;
  return key ? plugin?.manifest.contracts?.[key]?.content : undefined;
}

export function indexPlan(plan?: Plan, catalog?: Map<string, Plugin>, lifecycle: string[] = []) {
  const groups = new Map<string, Group>();
  const problems: string[] = [];
  const instances = new Map(Object.entries(plan?.instances ?? {}));
  function link(kind: Kind, from: Point, to: Point, priority?: number) {
    const id = JSON.stringify([kind, from]);
    if (!groups.has(id)) groups.set(id, { kind, from, targets: [] });
    groups.get(id)?.targets.push({ to, priority });
    for (const point of [from, to]) {
      const spec = instances.get(point.name);
      if (!spec) problems.push(`${kinds[kind]} · 找不到实例 ${point.name}（${from.name} → ${to.name}）`);
      else if (point.side === 'export' && !spec.exports.includes(point.port))
        problems.push(`${to.name}.resources.${to.port} 引用了不存在的导出 ${point.name}.${point.port}`);
      else if (point.side === 'plug' && !spec.plugs.includes(point.port))
        problems.push(`${point.name} 未声明插头 ${point.port}`);
      else if (point.side === 'slot' && !spec.slots.includes(point.port) && !lifecycle.includes(point.port))
        problems.push(`${point.name} 未声明插槽 ${point.port}`);
    }
  }
  for (const [name, spec] of instances) {
    const schema = optionSchema(spec, catalog?.get(spec.plugin));
    for (const key of schema?.required ?? []) {
      if (!Object.hasOwn(spec.options, key)) problems.push(`${name}.options.${key} 缺少必需选项`);
    }
    for (const role of spec.contract.inputs ?? []) {
      if (!Object.hasOwn(spec.resources, role)) problems.push(`${name}.resources.${role} 缺少必需输入`);
    }
    for (const role of spec.contract.states ?? []) {
      if (!Object.hasOwn(spec.states, role)) problems.push(`${name}.states.${role} 缺少必需状态`);
    }
    for (const [port, value] of Object.entries(spec.resources)) {
      const map = spec.contract.resource_maps?.includes(port);
      if (!map && !spec.contract.inputs?.includes(port) && !spec.contract.optional_inputs?.includes(port)) {
        problems.push(`${name}.resources.${port} 未在组件输入中声明`);
        continue;
      }
      const refs = map ? Object.entries(value) : [[undefined, value] as const];
      for (const [member, ref] of refs) {
        if (typeof ref.instance !== 'string' || typeof ref.export !== 'string') {
          problems.push(`${name}.resources.${port} 与组件的资源声明不符`);
          continue;
        }
        link(
          'resource',
          { name: ref.instance, side: 'export', port: ref.export },
          { name, side: 'input', port, member },
        );
      }
    }
    for (const before of spec.depends_on) {
      link('dependency', { name: before, side: 'instance', port: '' }, { name, side: 'instance', port: '' });
    }
    for (const [port, address] of Object.entries(spec.states)) {
      const id = JSON.stringify([
        address.key,
        address.scope,
        Object.keys(address.location)
          .toSorted()
          .map((key) => [key, address.location[key]]),
      ]);
      if (!groups.has(id)) groups.set(id, { kind: 'state', address, targets: [] });
      groups.get(id)?.targets.push({ to: { name, port, side: 'state' } });
    }
  }
  for (const { slot, plug, priority } of plan?.connections ?? []) {
    link(
      'call',
      { name: slot.instance, port: slot.id, side: 'slot' },
      { name: plug.instance, port: plug.id, side: 'plug' },
      priority,
    );
  }
  for (const { slot, collection, priority } of plan?.collections ?? []) {
    link(
      'collection',
      { name: slot.instance, port: slot.id, side: 'slot' },
      { name: collection, port: 'pending', side: 'collection' },
      priority,
    );
  }
  for (const group of groups.values()) group.targets.sort((a, b) => (a.priority ?? 0) - (b.priority ?? 0));
  return { groups: [...groups.values()], problems, instances };
}

/** 同槽调用和共享地址需要保留所有参与方。普通连线只显示选中端点的邻居。 */
function adjacent(groups: Group[], matches: (point: Point) => boolean): Group[] {
  const result: Group[] = [];
  for (const group of groups) {
    if (group.from && matches(group.from)) {
      result.push(group);
      continue;
    }
    const targets = group.targets.filter(({ to }) => matches(to));
    if (targets.length > 0) result.push(group.address || group.kind === 'call' ? group : { ...group, targets });
  }
  return result;
}

export function related(groups: Group[], name: string, point?: Point) {
  return adjacent(groups, (end) => (point ? same(end, point) : name === end.name));
}
