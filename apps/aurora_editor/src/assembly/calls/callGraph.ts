import type { Group, Instance, Target } from '../../shared/plan';

import { serialSlot, slotTargets } from '../../shared/plan';

export interface Slot {
  id: string;
  targets: Target[];
  visible: boolean;
}

export interface Card {
  id: string;
  name: null | string;
  depth: number;
  slots: Slot[];
  plugs: Set<string>;
}

export interface Link {
  source: string;
  slot: string;
  target: Target;
}

export const coreId = ':core';
export const toolSlot = 'org.aurora.tools:components/executor/children';

/** 同一实例只建一个节点。仅 Serial 确定调用 children，其他实例的插槽单独查看。 */
export function callGraph(
  groups: Group[],
  instances: Map<string, Instance>,
  source: null | string,
  ids: string[],
  focus: string,
) {
  const cards = new Map<string, Card>();
  const links: Link[] = [];
  function add(name: null | string, depth: number, slots: string[]) {
    const id = name ?? coreId;
    const card: Card = {
      id,
      name,
      depth,
      plugs: new Set(),
      slots: slots.map((slot) => ({
        id: slot,
        visible: depth > 0 || !focus || focus === slot,
        targets: slotTargets(groups, name, slot),
      })),
    };
    cards.set(id, card);
    return card;
  }
  add(source, 0, ids);
  for (const card of cards.values()) {
    for (const slot of card.slots) {
      if (!slot.visible) continue;
      for (const target of slot.targets) {
        const { name, port } = target.to;
        const serial = serialSlot(instances.get(name));
        const child = cards.get(name) ?? add(name, card.depth + 1, serial ? [serial] : []);
        child.plugs.add(port);
        links.push({ source: card.id, slot: slot.id, target });
      }
    }
  }
  return { cards, links };
}

export function arrangeCalls(cards: Map<string, Card>) {
  const columns: Card[][] = [];
  for (const card of cards.values()) (columns[card.depth] ??= []).push(card);
  let x = 0;
  const positions = new Map<string, { x: number; y: number }>();
  for (const column of columns) {
    const heights = column.map(
      (card) =>
        76 +
        card.plugs.size * 70 +
        card.slots.reduce((sum, s) => sum + 36 + (s.visible ? s.targets.length * 37 : 0), 0) +
        (card.slots.length === 1 ? 74 : 0),
    );
    let y = -heights.reduce((a, b) => a + b, 0) / 2;
    for (const [index, card] of column.entries()) {
      positions.set(card.id, { x, y });
      y += heights[index] ?? 0;
    }
    x += column[0]?.id === coreId ? 258 : 352;
  }
  return positions;
}
