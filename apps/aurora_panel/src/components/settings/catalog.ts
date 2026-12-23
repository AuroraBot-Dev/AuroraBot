import type { ConfigurationFile } from '@aurorabot/client';

import type { Component } from 'vue';

import { BookOpen, Cpu, FolderCog, Globe, MessagesSquare, Plug, Puzzle, SlidersHorizontal, Wrench } from '@lucide/vue';

export interface SettingsFile extends ConfigurationFile {
  title: string;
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

export function settingsSections(files: ConfigurationFile[]): { items: Section[]; title: string }[] {
  const sections = groups.map((group) => ({ ...group, files: [] as SettingsFile[] }));
  for (const file of files) {
    const section =
      sections.find((item) => item.id === file.ui?.group) ?? sections.find((item) => item.id === 'extensions');
    section?.files.push({ ...file, title: file.ui?.title || file.id });
  }
  const backend = sections.filter((section) => section.files.length > 0);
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
        [
          file.title,
          file.id,
          file.path,
          file.state,
          file.ui?.description,
          ...Object.entries(file.ui?.fields ?? {}).flatMap(([key, field]) => [key, field.title, field.description]),
        ].join(' '),
      ),
    )
    .map((file) => ({ section, file }));
}
