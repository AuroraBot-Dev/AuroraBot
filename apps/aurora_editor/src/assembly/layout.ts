import type { Node, NodeChangeset } from '@xyflow/vue';

import { ref, watch } from 'vue';

import { useWorkspace } from '../shared/workspace';

function read(key: string): unknown {
  try {
    const value = sessionStorage.getItem(key);
    return value === null ? undefined : JSON.parse(value);
  } catch {
    return undefined;
  }
}

function save(key: string, value: unknown) {
  try {
    if (value === undefined) sessionStorage.removeItem(key);
    else sessionStorage.setItem(key, JSON.stringify(value));
  } catch {
    // 浏览器禁用会话存储时仍允许调整布局。
  }
}

export function usePaneWidth(side: 'left' | 'right', initial: number, min: number, max: number) {
  const key = `editor.width.${side}`;
  const saved = read(key);
  const size = ref(typeof saved === 'number' && saved >= min && saved <= max ? saved : initial);
  watch(size, (value) => save(key, value));
  return size;
}

export function usePositions(layer: 'calls' | 'resources') {
  const w = useWorkspace();
  function key(id: string) {
    return `editor.position.${JSON.stringify([
      w.snapshot?.root,
      w.files[w.file] ?? w.file,
      layer,
      layer === 'calls' ? w.source : null,
      id,
    ])}`;
  }
  function position(id: string, fallback: Node['position']) {
    const value = read(key(id)) as null | Partial<Node['position']>;
    if (
      value &&
      typeof value.x === 'number' &&
      Number.isFinite(value.x) &&
      typeof value.y === 'number' &&
      Number.isFinite(value.y)
    )
      return { x: value.x, y: value.y };
    return fallback;
  }
  function remember(changes: NodeChangeset<Node>) {
    for (const change of changes.getByType('position')) {
      if (change.dragging === false && change.position) save(key(change.id), change.position);
    }
  }
  function reset(nodes: Node[]) {
    for (const { id } of nodes) save(key(id), undefined);
  }
  return { position, remember, reset };
}
