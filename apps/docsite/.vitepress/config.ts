import process from 'node:process';

import { defineConfig } from 'vitepress';

const repository = 'https://github.com/AuroraBot-Dev/AuroraBot';

const base = process.env.DOCS_BASE ?? '/';
if (!base.startsWith('/') || !base.endsWith('/')) {
  throw new Error('DOCS_BASE 必须以 / 开头和结尾，例如 /AuroraBot/');
}

export default defineConfig({
  lang: 'zh-CN',
  title: 'AuroraBot',
  titleTemplate: ':title · AuroraBot 文档',
  description: 'AuroraBot 使用指南：首次启动、模型配置、MCP 工具、界面连接与长期任务。',
  base,
  head: [['link', { rel: 'icon', type: 'image/svg+xml', href: `${base}logo.svg` }]],
  ignoreDeadLinks: false,
  srcExclude: ['**/README.md'],
  markdown: {
    container: {
      tipLabel: '提示',
      warningLabel: '注意',
      dangerLabel: '警告',
      infoLabel: '说明',
      detailsLabel: '查看详情',
    },
  },
  themeConfig: {
    logo: { src: '/logo.svg', alt: 'AuroraBot' },
    siteTitle: 'AuroraBot 文档',
    nav: [
      { text: '开始使用', link: '/guide/getting-started' },
      { text: '配置', link: '/guide/configuration' },
      { text: '运行', link: '/guide/operations' },
      { text: '项目文档', link: `${repository}/blob/main/docs/INDEX.md` },
    ],
    sidebar: [
      {
        text: '开始使用',
        items: [
          { text: '选择使用方式', link: '/guide/' },
          { text: '首次启动', link: '/guide/getting-started' },
          { text: 'TUI 与 Panel', link: '/guide/clients' },
        ],
      },
      {
        text: '配置能力',
        items: [
          { text: '配置与数据目录', link: '/guide/configuration' },
          { text: '模型与凭证', link: '/guide/models' },
          { text: 'MCP 工具', link: '/guide/tools' },
          { text: '长期记忆', link: '/guide/memory' },
        ],
      },
      {
        text: '日常运行',
        items: [
          { text: '启动与停止', link: '/guide/operations' },
          { text: '上下文与运行', link: '/guide/context' },
          { text: '故障排查', link: '/guide/troubleshooting' },
        ],
      },
    ],
    socialLinks: [{ icon: 'github', link: repository }],
    search: {
      provider: 'local',
      options: {
        locales: {
          root: {
            translations: {
              button: { buttonText: '搜索文档', buttonAriaLabel: '搜索文档' },
              modal: {
                displayDetails: '显示详细结果',
                resetButtonTitle: '清空搜索',
                backButtonTitle: '返回',
                noResultsText: '没有找到相关内容',
                footer: { selectText: '选择', navigateText: '切换', closeText: '关闭' },
              },
            },
          },
        },
      },
    },
    editLink: {
      text: '在 GitHub 编辑此页',
      pattern: `${repository}/edit/main/apps/docsite/:path`,
    },
    outline: { level: [2, 3], label: '本页内容' },
    docFooter: { prev: '上一页', next: '下一页' },
    sidebarMenuLabel: '目录',
    returnToTopLabel: '返回顶部',
    darkModeSwitchLabel: '主题',
    lightModeSwitchTitle: '切换到浅色模式',
    darkModeSwitchTitle: '切换到深色模式',
    skipToContentLabel: '跳转到内容',
    notFound: {
      title: '页面未找到',
      quote: '可以从首页或搜索继续查找当前文档。',
      linkLabel: '返回首页',
      linkText: '返回首页',
    },
    footer: {
      message: 'AuroraBot · 从首次对话到日常运行',
      copyright: 'AuroraBot 文档 · 使用 VitePress 构建',
    },
  },
});
