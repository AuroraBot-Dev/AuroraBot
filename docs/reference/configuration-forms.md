# 配置模板与表单

插件继续用 `ConfigSpec` 登记配置、状态地址、模板和校验规则。展示信息写在同一份发行模板的顶层 `[__ui__]` 表里。单文件使用 `plugin.config.toml`，多文件使用 `plugin.config.tomls/` 下各自的模板。

## 最小示例

以下模板无需修改 Panel 就能为已有值生成开关、数字输入和文本输入。

```toml
enabled = true
timeout = 30
name = "Aurora"
```

在文件末尾加上以下内容即可指定标题和控件。声明 `fields` 后，表单只映射列出的路径。要让 Panel 只展示原文，可设置 `fields = {}`。

```toml
[__ui__]
title = "问候设置"
group = "extensions"
description = "多个实例共享此文件。"

[__ui__.fields]
enabled = "启用问候"
timeout = { title = "超时", description = "单位为秒。" }
name = "显示名称"
message = { title = "问候内容", widget = "textarea" }
```

此例中 `message` 没有业务值。只有在用户 TOML 中实际填写该字段后，表单才会显示多行编辑框。可选字段缺省时仍由插件决定其含义。

## 路径与提示

- `title` 和 `description` 提供页面或字段的展示文案。字段值可简写为标题字符串。未指定标题时，页面使用配置 ID，字段使用路径。
- `group` 可选 `models`、`context`、`tools`、`memory`、`world`、`extensions`。缺省或未知的分类进入扩展配置。
- 未声明 `fields` 时，从发行模板的顶层字符串、布尔和数值默认项推断字段名。不会扫描用户额外添加的键来扩大表单范围。
- 用带引号的路径键匹配嵌套表，例如 `"capabilities.streaming" = "流式响应"`。路径按点分段，字段名自身包含点时保留原文。数组、表数组、内联表、日期和超出安全精度的整数也只保留原文。
- `named_tables = true` 表示每个顶层表是一组同结构的具名配置。显式声明相对于表名的字段路径。以[模型模板](../../packages/aurora_model/src/aurora_model/plugin.config.tomls/profiles.toml)为例，`[primary.capabilities]` 和 `[backup.capabilities]` 中的 `streaming` 会分别显示所属模型名。
- `widget` 为字符串控件提供提示。`textarea` 用于多行文本，`credential` 只接受环境变量名。不要将凭证明文写入模板、说明或用户 TOML。其他提示按实际值的基础类型显示。业务校验仍由配置服务负责。

## 初始化与编辑

[配置模板](../../packages/aurora_config/src/aurora_config/templates.py)只在目标缺失时生成业务文件，移除发行模板保留的顶层 `__ui__` 表。已有用户文件不会改写，也不会从中读取界面定义。使用该表的插件需要支持此约定的配置服务，旧加载器会把整份模板当作业务数据。已有插件如果将该表名用于业务，升级前需先解决命名冲突。

[实例级配置](assembly-file.md#实例级配置绑定)复用同一个模板，编辑接口的文件 ID 在原声明 ID 后追加 `/instances/<组名>`，例如 `org.aurora.agent:configs/react_defaults/instances/alice`。公共状态 ID 保持不变。列表用文件路径和标题中的组名区分各份文件，读取和保存均使用列表返回的文件 ID。所有文件仍共享一个修订号。

后端启用 `--edit-config` 后，配置列表按配置 ID 返回可选的 `ui`。读取与保存仍使用用户原文和修订号。Panel 只替换实际修改的标量，其他内容保持原样。缺少描述的旧后端仍可在 Panel 中预览原文。TUI 显示配置标题和相对路径，继续编辑原始 TOML。保存时检查跨文件关联及并发修改，重启后生效。
