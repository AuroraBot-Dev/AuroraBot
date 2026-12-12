import type { StateRecord } from '@aurorabot/client';
import type { CliRenderer } from '@opentui/core';

import { BoxRenderable, InputRenderable, ScrollBoxRenderable, TextRenderable } from '@opentui/core';

import { Workbench } from '../../state/workbench.ts';
import { colors } from '../../theme/colors.ts';
import { text, visibleText } from '../text.ts';

export class StatusPage {
  readonly filter: InputRenderable;
  readonly root: BoxRenderable;
  readonly scroll: ScrollBoxRenderable;
  private readonly content: TextRenderable;
  private displayed?: StateRecord;
  private readonly model: Workbench;
  private readonly renderer: CliRenderer;
  private selected?: string;
  private readonly selection: TextRenderable;
  constructor(renderer: CliRenderer, model: Workbench) {
    this.model = model;
    this.renderer = renderer;
    this.root = new BoxRenderable(renderer, {
      flexDirection: 'column',
      flexGrow: 1,
      minHeight: 0,
      visible: false,
      paddingX: 2,
    });
    this.root.add(text(renderer, '状态浏览 · ↑↓ 选择 · F6 编辑 · Ctrl+N 新地址', { fg: colors.muted, marginY: 1 }));
    this.filter = new InputRenderable(renderer, {
      id: 'state-filter',
      placeholder: '筛选状态 ID 或 location…',
      placeholderColor: colors.muted,
      cursorColor: colors.accent,
      selectionBg: colors.border,
      selectionFg: colors.text,
      backgroundColor: colors.surface,
      textColor: colors.text,
      focusedBackgroundColor: colors.surface,
      focusedTextColor: colors.text,
    });
    this.filter.on('input', () => {
      this.selected = undefined;
      this.render();
    });
    this.root.add(this.filter);
    this.selection = text(renderer, '', { fg: colors.accentLight, wrapMode: 'none', truncate: true });
    this.root.add(this.selection);
    this.scroll = new ScrollBoxRenderable(renderer, {
      id: 'state-scroll',
      flexGrow: 1,
      minHeight: 0,
      scrollX: false,
      scrollbarOptions: {
        showArrows: false,
        trackOptions: { backgroundColor: colors.background, foregroundColor: colors.border },
      },
      contentOptions: { paddingY: 1 },
    });
    this.content = text(renderer, '');
    this.scroll.add(this.content);
    this.root.add(this.scroll);
  }
  current() {
    return this.selected ? this.model.records.get(this.selected) : undefined;
  }
  move(offset: number): void {
    this.render(offset);
  }
  render(offset = 0): void {
    if (!this.root.visible) return;
    const filter = this.filter.value.trim().toLowerCase();
    const records = [...this.model.records].filter(
      ([, record]) =>
        (!record.location.instance_id || record.location.instance_id === this.model.instance) &&
        (!filter || `${record.id} ${JSON.stringify(record.location)}`.toLowerCase().includes(filter)),
    );
    const previous = records.findIndex(([key]) => key === this.selected);
    const index = Math.max(0, Math.min(records.length - 1, previous + offset));
    const key = records[index]?.[0];
    if (this.selected !== key) this.scroll.scrollTo(0);
    this.selected = key;
    const current = this.current();
    const rows = this.renderer.height >= 26 ? 5 : 1;
    const start = Math.max(0, Math.min(index - Math.floor(rows / 2), records.length - rows));
    this.selection.content = visibleText(
      records
        .slice(start, start + rows)
        .map(([address, record], position) => {
          const prefix = address === key ? '▶' : ' ';
          return `${prefix} ${start + position + 1}/${records.length}  ${record.id}  ${JSON.stringify(record.location)}`;
        })
        .join('\n'),
    );
    if (!current) {
      this.content.content = filter ? '暂无匹配状态。' : '暂无状态。';
    } else if (this.displayed !== current) {
      const value = JSON.stringify(current.value, null, 2);
      const preview = value.length > 8000 ? `${value.slice(0, 8000)}\n… 仅预览前 8000 个字符` : value;
      this.content.content = visibleText(`${current.id}\n${JSON.stringify(current.location)}\n\n${preview}`);
    }
    this.displayed = current;
  }
}
