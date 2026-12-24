import type { PanelState } from '../types/workbench';

export function botName(state: PanelState): string {
  return state.bot?.display_name ?? '未提供 Bot 身份';
}

export function botDetails(state: PanelState): string {
  return state.bot ? `${state.bot.bot_id} · ${state.url}` : state.url;
}

export function targetLabel(state: PanelState, instance = state.instance): string {
  return `${botName(state)} / Agent ${instance || '未选择'} · ${botDetails(state)}`;
}

export function targetName(state: PanelState, instance = state.instance): string {
  return `${state.bot?.display_name ?? (state.url || '未连接')} / Agent ${instance || '未选择'}`;
}
