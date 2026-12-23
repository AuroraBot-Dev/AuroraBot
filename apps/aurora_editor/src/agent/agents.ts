import type { Address, AssetFile, Group, Instance, Plugin, Point } from '../shared/plan';

import { binding } from '../shared/draft';

type Index = { groups: Group[]; instances: Map<string, Instance> };

export interface Agent {
  name: string;
  spec: Instance;
  owners: string[];
  members: Set<string>;
}

/** 从阶段向被调用方、从借用方向资源提供方查找。共享地址、生命周期和其他消费者不扩大范围。 */
export function indexAgents({ instances, groups }: Index, lifecycle: string[]) {
  const agents = new Map<string, Agent>();
  const uses = new Map<string, Set<string>>();
  const consumers = new Map<string, string[]>();
  function link(name: string, dependency: string) {
    if (!uses.has(name)) uses.set(name, new Set());
    uses.get(name)?.add(dependency);
  }
  for (const [name, spec] of instances) {
    if (spec.plugin === 'aurora_agent.react' && spec.component === 'react')
      agents.set(name, { name, spec, owners: [], members: new Set([name]) });
  }
  for (const { kind, from, targets } of groups) {
    if (!from || lifecycle.includes(from.port)) continue;
    for (const { to } of targets) {
      if (kind === 'resource') link(to.name, from.name);
      if (kind === 'call' || kind === 'collection') link(from.name, to.name);
    }
  }
  // 调度者与节律通过反向资源引用接入 Agent，owner 是运行身份，可以与实例名不同。
  for (const [name, spec] of instances) {
    if (spec.plugin === 'aurora_bot.runtime' && spec.component === 'runtime') {
      const ref = binding(spec, 'agent');
      if (ref?.export !== 'agent') continue;
      const agent = agents.get(ref.instance);
      if (!agent) continue;
      if (typeof spec.options.owner === 'string') agent.owners.push(spec.options.owner);
      link(agent.name, name);
    }
    if (spec.plugin === 'aurora_bot.cadence') {
      const ref = binding(spec, 'runtime');
      if (ref?.export === 'runtime') link(ref.instance, name);
    }
  }
  for (const agent of agents.values()) {
    for (const name of agent.members) {
      const users = consumers.get(name) ?? [];
      users.push(agent.name);
      consumers.set(name, users);
      for (const dep of uses.get(name) ?? []) {
        if (instances.has(dep) && !agents.has(dep)) agent.members.add(dep);
      }
    }
  }
  return { agents, consumers };
}

export interface Identity {
  id: string;
  type: 'config' | 'definition' | 'plug' | 'slot' | 'state';
  address?: Address;
  points: Point[];
  plugin?: string;
  kind?: string;
  summary?: string;
}

/** 同一 key 的不同位置分行展示。只在反查时保留地址的全部参与者。 */
export function identities(
  agent: Agent,
  index: Index,
  catalog: Map<string, Plugin>,
  enabled: string[],
  assets?: Record<string, AssetFile>,
) {
  const rows: Identity[] = [];
  const ports = new Map<string, Identity>();
  const plugins = new Set<string>();
  const definitions = new Map<string, Pick<Identity, 'kind' | 'plugin' | 'summary'>>();
  for (const plugin of enabled) {
    for (const { id, kind, summary } of Object.values(catalog.get(plugin)?.manifest.definitions ?? {}))
      definitions.set(id, { plugin, kind, summary });
  }
  for (const { address, targets } of index.groups) {
    if (address && targets.some(({ to }) => agent.members.has(to.name))) {
      rows.push({
        type: 'state',
        id: address.key,
        address,
        points: targets.map((t) => t.to),
        ...definitions.get(address.key),
      });
    }
  }
  for (const name of agent.members) {
    const spec = index.instances.get(name);
    if (!spec) continue;
    plugins.add(spec.plugin);
    const config = assets?.[name];
    if (config) {
      const { id } = config;
      const source = id.split('/instances/')[0] ?? id;
      if (!ports.has(id)) ports.set(id, { id, type: 'config', points: [], ...definitions.get(source) });
      ports.get(id)?.points.push({ name, port: 'config', side: 'state' });
    }
    for (const side of ['slot', 'plug'] as const) {
      for (const id of side === 'slot' ? spec.slots : spec.plugs) {
        if (!ports.has(id)) ports.set(id, { type: side, id, points: [], ...definitions.get(id) });
        ports.get(id)?.points.push({ name, side, port: id });
      }
    }
  }
  rows.push(...ports.values());
  const bound = new Set(rows.map((row) => row.id));
  for (const [id, definition] of definitions) {
    if (!bound.has(id) && definition.plugin && plugins.has(definition.plugin))
      rows.push({ type: 'definition', id, points: [], ...definition });
  }
  return rows;
}

export function shortId(id: string) {
  const parts = id.split('/');
  return (parts.at(-1) === 'execute' ? parts.at(-2) : parts.at(-1)) ?? id;
}

const names: Record<string, string> = {
  build_prompt: '构造上下文',
  model_call: '调用模型',
  interpret_response: '解析模型响应',
  executor: '执行工具',
  record_observation: '记录观察',
  serial: '串行调用',
};
export function callTitle(id: string) {
  const key = shortId(id);
  return names[key] ?? key;
}

export function describeLocation(address: Address) {
  return (
    Object.entries(address.location)
      .map(([key, value]) => `${key} = ${value}`)
      .join(' · ') || '全局'
  );
}
