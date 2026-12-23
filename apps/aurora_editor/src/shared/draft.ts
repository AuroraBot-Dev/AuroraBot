import type { Call, Instance, Plan, Plugin, Resource } from './plan';

import { computed, shallowRef } from 'vue';

import { callsAt } from './plan';

type Edit =
  | { component: string; kind: 'add'; name: string; plugin: string }
  | { kind: 'bind'; name: string; role: string; value: null | Resource }
  | { kind: 'calls'; name: string; role: string; value: Call[] }
  | { kind: 'option'; name: string; role: string; value: boolean | number | string };

export function inputs(spec: Instance) {
  return [...(spec.contract.inputs ?? []), ...(spec.contract.optional_inputs ?? [])];
}

export function binding(spec: Instance, role: string): Resource | undefined {
  const value = spec.resources[role];
  if (value && typeof value.instance === 'string' && typeof value.export === 'string')
    return { instance: value.instance, export: value.export };
}

function apply(plan: Plan, edit: Edit, catalog: Map<string, Plugin>): Plan {
  const { name } = edit;
  const current = plan.instances[name];
  let instance: Instance;
  if (edit.kind === 'add') {
    const manifest = catalog.get(edit.plugin)?.manifest;
    const contract = manifest?.components?.[edit.component];
    if (
      !manifest ||
      !contract ||
      !Object.hasOwn(manifest.components ?? {}, edit.component) ||
      !plan.plugins.includes(edit.plugin) ||
      Object.hasOwn(plan.instances, name)
    )
      return plan;
    const ids = (ports: string[]) => ports.flatMap((key) => manifest.definitions[key]?.id ?? []);
    instance = {
      plugin: edit.plugin,
      component: edit.component,
      contract,
      options: {},
      states: {},
      resources: {},
      depends_on: [],
      exports: contract.resources ?? [],
      slots: ids(contract.slots),
      plugs: ids(contract.plugs),
    };
  } else if (!current) return plan;
  else if (edit.kind === 'calls') {
    const { role, value } = edit;
    if (JSON.stringify(callsAt(plan, name, role)) === JSON.stringify(value)) return plan;
    const slot = { instance: name, id: role };
    const replacements = value.map((call) => ({ ...call, slot }));
    let i = 0;
    const connections = plan.connections.flatMap((wire) =>
      wire.slot.instance === name && wire.slot.id === role ? (replacements[i++] ?? []) : wire,
    );
    return { ...plan, connections: [...connections, ...replacements.slice(i)] };
  } else if (edit.kind === 'bind') {
    const { role, value } = edit;
    if (!inputs(current).includes(role)) return plan;
    if (value && !plan.instances[value.instance]?.exports.includes(value.export)) return plan;
    const prev = binding(current, role);
    if (prev?.instance === value?.instance && prev?.export === value?.export) return plan;
    const resources = value ? { ...current.resources, [role]: value } : { ...current.resources };
    if (!value) Reflect.deleteProperty(resources, role);
    instance = { ...current, resources };
  } else {
    if (current.options[edit.role] === edit.value) return plan;
    instance = { ...current, options: { ...current.options, [edit.role]: edit.value } };
  }
  return { ...plan, instances: { ...plan.instances, [name]: instance } };
}

type Change = Exclude<Edit, { kind: 'calls' }> | (Extract<Edit, { kind: 'calls' }> & { previous: Call[] });

export function describe(edit: Change) {
  if (edit.kind === 'add') return `新增 ${edit.name} · ${edit.plugin} / ${edit.component}`;
  if (edit.kind === 'calls') {
    const label = (c: Call) => `${c.plug.instance} · ${c.plug.id.split('/').slice(-2).join('/')}`;
    const find = (list: Call[], c: Call) =>
      list.find((v) => v.plug.instance === c.plug.instance && v.plug.id === c.plug.id);
    const details = edit.previous.filter((c) => !find(edit.value, c)).map((c) => `断开 ${label(c)}`);
    for (const call of edit.value) {
      const old = find(edit.previous, call);
      if (!old) details.push(`接入 ${label(call)} [${call.priority}]`);
      else if (old.priority !== call.priority) details.push(`${label(call)} [${old.priority} → ${call.priority}]`);
    }
    return `${edit.name} · ${edit.role}   ${details.join('，') || '同级顺序调整'}\n  ${edit.value.map(label).join(' → ') || '未接线'}`;
  }
  if (edit.kind === 'option') return `${edit.name}.options.${edit.role} = ${JSON.stringify(edit.value)}`;
  return `${edit.name}.resources.${edit.role} ← ${edit.value ? `${edit.value.instance}.${edit.value.export}` : '断开'}`;
}

/** 原计划始终不变，允许中间步骤存在缺失的必需输入。 */
export function useDraft(base: () => Plan | undefined, catalog: () => Map<string, Plugin>) {
  const history = shallowRef<{ edit: Edit; plan: Plan }[]>([]);
  const redoStack = shallowRef<Edit[]>([]);
  const plan = computed(() => history.value.at(-1)?.plan ?? base());
  const changes = computed(() => {
    const latest = new Map<string, Change>();
    for (const { edit } of history.value) {
      const original = base()?.instances[edit.name];
      const id = JSON.stringify([edit.kind, edit.name, edit.kind === 'add' ? '' : edit.role]);
      if (edit.kind === 'calls') {
        const source = base();
        const calls = source ? callsAt(source, edit.name, edit.role) : [];
        if (JSON.stringify(calls) === JSON.stringify(edit.value)) latest.delete(id);
        else latest.set(id, { ...edit, previous: calls });
      } else if (
        edit.kind === 'bind' &&
        JSON.stringify(original ? binding(original, edit.role) : undefined) === JSON.stringify(edit.value ?? undefined)
      )
        latest.delete(id);
      else if (edit.kind === 'option' && original?.options[edit.role] === edit.value) latest.delete(id);
      else latest.set(id, edit);
    }
    return [...latest.values()];
  });
  function edit(change: Edit, redo = false) {
    if (!plan.value) return;
    const next = apply(plan.value, change, catalog());
    if (next === plan.value) return;
    history.value = [...history.value, { edit: change, plan: next }];
    if (!redo) redoStack.value = [];
  }
  function step(back: boolean) {
    if (back) {
      const last = history.value.at(-1);
      if (!last) return;
      history.value = history.value.slice(0, -1);
      redoStack.value = [...redoStack.value, last.edit];
    } else {
      const next = redoStack.value.at(-1);
      if (!next) return;
      redoStack.value = redoStack.value.slice(0, -1);
      edit(next, true);
    }
  }
  function clear() {
    history.value = [];
    redoStack.value = [];
  }
  return {
    plan,
    changes,
    edit,
    step,
    clear,
    canUndo: computed(() => history.value.length > 0),
    canRedo: computed(() => redoStack.value.length > 0),
  };
}
