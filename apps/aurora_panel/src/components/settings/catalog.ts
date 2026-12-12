import type { ConfigurationFile } from '@aurorabot/client';

import type { Component } from 'vue';

import { BookOpen, Cpu, FolderCog, Globe, MessagesSquare, Plug, Puzzle, SlidersHorizontal, Wrench } from '@lucide/vue';

export interface SettingsFile extends ConfigurationFile {
  title: string;
  labels: Record<string, string>;
}
export interface Section {
  id: string;
  title: string;
  icon: Component;
  terms?: string;
  files?: SettingsFile[];
}

const groups = [
  { id: 'models', title: '模型与角色', icon: Cpu },
  { id: 'context', title: '对话与上下文', icon: MessagesSquare },
  { id: 'tools', title: '工具与 MCP', icon: Wrench },
  { id: 'memory', title: '长期记忆', icon: BookOpen },
  { id: 'world', title: '世界与节律', icon: Globe },
  { id: 'extensions', title: '扩展配置', icon: Puzzle },
] as const;
type Group = (typeof groups)[number]['id'];
interface Presentation {
  group: Group;
  title: string;
  labels?: Record<string, string>;
}

/** 只提供显示信息，文件路径、字段值和可用配置均来自当前连接。 */
const presentations: Record<string, Presentation> = {
  'org.aurora.model:configs/profiles': {
    group: 'models',
    title: '模型配置',
    labels: {
      provider: '供应商',
      model: '模型名称',
      credential: '凭证变量名',
      reasoning_effort: '推理强度',
      'capabilities.streaming': '流式响应',
      'capabilities.tool_calls': '工具调用',
      'capabilities.file_input': '文件输入',
    },
  },
  'org.aurora.model:configs/bindings': { group: 'models', title: '角色绑定', labels: { reasoning: '推理模型' } },
  'org.aurora.agent:configs/input_budget': {
    group: 'context',
    title: '输入预算',
    labels: { max_chars: '最大输入字符数' },
  },
  'org.aurora.agent:configs/compaction': {
    group: 'context',
    title: '历史压缩',
    labels: {
      tool_result_chars: '工具结果字符数',
      summary_chars: '摘要字符数',
      timeout_seconds: '压缩超时（秒）',
    },
  },
  'org.aurora.agent:configs/model_call': { group: 'context', title: '模型调用', labels: { streaming: '流式输出' } },
  'org.aurora.agent:configs/react_defaults': {
    group: 'context',
    title: '系统提示',
    labels: { system_prompt: '系统提示词' },
  },
  'org.aurora.agent:configs/react': { group: 'context', title: '运行限制' },
  'org.aurora.tools:configs/executor': { group: 'tools', title: '工具执行', labels: { timeout: '执行超时（秒）' } },
  'org.aurora.mcp:configs/default': { group: 'tools', title: 'MCP 服务' },
  'org.aurora.bot:configs/actions': { group: 'tools', title: '动作记录', labels: { max_chars: '动作记录字符数' } },
  'org.aurora.memory:configs/default': {
    group: 'memory',
    title: '索引',
    labels: {
      embedding_id: '向量空间标识',
      chunk_chars: '分块大小',
      overlap_chars: '相邻块重叠',
      index_version: '索引版本',
    },
  },
  'org.aurora.bot:configs/world_view': {
    group: 'world',
    title: '世界视图',
    labels: {
      max_chars: '视图字符数',
      archive_max_chars: '归档字符数',
      events: '世界事件',
      environment: '环境观察',
      notes: '工作笔记',
      actions: '动作记录',
    },
  },
  'org.aurora.world:configs/sources': { group: 'world', title: '事件来源' },
  'org.aurora.bot:configs/cadence': { group: 'world', title: '主动节律' },
};

export function settingsSections(files: ConfigurationFile[]): { items: Section[]; title: string }[] {
  const backend: Section[] = [];
  for (const group of groups) {
    const members: SettingsFile[] = [];
    for (const file of files) {
      const spec = Object.hasOwn(presentations, file.id) ? presentations[file.id] : undefined;
      if ((spec?.group ?? 'extensions') !== group.id) continue;
      members.push({ ...file, title: spec?.title ?? file.id, labels: spec?.labels ?? {} });
    }
    if (members.length === 0) continue;
    const title = group.id === 'tools' && members.length === 1 ? (members[0]?.title ?? group.title) : group.title;
    backend.push({ ...group, title, files: members });
  }
  return [
    {
      title: '客户端',
      items: [
        {
          id: 'appearance',
          title: '外观与输入',
          icon: SlidersHorizontal,
          terms: '主题 深色 浅色 跟随系统 侧栏 高度 换行 快捷键 发送',
        },
        { id: 'connection', title: '连接管理', icon: Plug, terms: '后端 地址 令牌 URL API token 实例' },
      ],
    },
    { title: '后端配置', items: backend },
    {
      title: '本机管理',
      items: [
        {
          id: 'local',
          title: '装配与凭证',
          icon: FolderCog,
          terms: 'host.toml assembly.toml .env 密钥 环境变量 数据目录 插件',
        },
      ],
    },
  ];
}

export function searchSection(section: Section, query: string): { file?: SettingsFile; section: Section }[] {
  const matches = (text: string) => text.toLowerCase().includes(query);
  if (!query || matches([section.title, section.terms].join(' '))) return [{ section, file: undefined }];
  return (section.files ?? [])
    .filter((file) =>
      matches(
        [file.title, file.id, file.path, file.state, ...Object.keys(file.labels), ...Object.values(file.labels)].join(
          ' ',
        ),
      ),
    )
    .map((file) => ({ section, file }));
}
