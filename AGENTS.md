# AGENTS.md — 项目工作说明

> 本文件是任何 AI 编码助手（agent）进入本项目时的**必读**入口：身份、必须遵守的硬规则、细则索引。规范正文按主题外置——**模板细则页在 `agent-docs/`，本项目自有细则在 `docs/`**，**动手前按索引读对应页**（不在自动注入范围内，`read` 打开）。
> 适用项目：`astrbot_plugin_help_panel_typst`（AstrBot 插件，Python；入口类 `HelpTypst`，日志前缀 `[HelpTypst]`，指令 `/helps` `/helpss` `/events` `/filters` `/typst`）。
>
> **模板版本**：v0.4.2（2026-12-04） —— 本行标记本文件对应的 `astrbot-plugin` 模板版本。回填项目内容时**不要改动本行**；只有从上游合并到新版本时才把它更新为合并到的版本。
> **来源**：本文件是 [agent-templates](https://github.com/XTsat/agent-templates) 的 `templates/astrbot-plugin/AGENTS.md` 副本，最新版见该仓库 `main` 分支。
> 用户说「更新 AGENTS」时：拉取来源模板最新版 → 跑上游 `tools/sync-check.sh <本项目路径>` 拿缺失清单（版本号一致 ≠ 正文齐全，核对同目录 `check-anchors.txt`）→ 与本地逐节比对（**含 `agent-docs/` 各模板细则页与 `docs/` 各项目细则页**）→ 合并（保留本项目已回填的插件名、命令前缀、目录结构与项目特有约定）→ 展示 diff 与改动清单，等用户确认后落盘，并把头部「模板版本」改为合并到的版本。**`agent-docs/` 必须整个带走**——缺页 = 那一类规则静默失效。**禁止整文件覆盖**。
>
> 与上游 v0.4.2 的已回填差异（合并时不得被上游措辞覆盖，冲突时以本文件与 `docs/project*.md` 为准）：
> - 日志前缀固定为 `[HelpTypst]`（上游写 `[{PLUGIN_NAME}]`）。
> - 语法与运行基线：代码保持 **3.10 兼容语法**；上游客栈基线为 Python 3.12+ / AstrBot ≥ 4.14.7，本项目**不跟进**该下限，而是按实际用到的能力定 `metadata.yaml` 的 `astrbot_version`（当前 `>=4.29.2`，见下方 `views/` 一条）。
> - 不使用 `@register`，插件身份与版本以 `metadata.yaml` 为准（`agent-docs/code.md` 的骨架示例按此转换）。
> - README 为**中文单语**四板块格式（上游要求 `README.md` + `README_en.md` 双语）；本项目无版本徽章。
> - 历史 CHANGELOG（v0.4.3 及以前）沿用旧内联格式，**保持不动**（不为了统一而重写历史）。老版本折叠已启用，但当前 `CHANGELOG.md` 仍是 v0.3.2 口径的「`[Unreleased]` + 最近 **3** 段展开」；上游 v0.4.2 改为「最近 **5** 段展开 + `<summary>` 必带一句话重点」——**下次发版时按 5 段口径执行**，历史段不回溯补重点句，也不回溯补 `⚠️` 标记（当时未按该格式记录）。
> - WebUI 页面目录用上游默认的 `views/preview/`（`pages/` 兼容目录已移除）：`views/` 只在 AstrBot ≥ 4.29.2 被识别，因此 `metadata.yaml` 的 `astrbot_version` 同步抬到 `>=4.29.2`（对更早核心属破坏性变更）——遇到本项目正文里 `astrbot_version` 下限与上游基线（≥ 4.14.7）的差异，以本条为准。显示名由 `metadata.yaml` 的 `views[].title` 钉住，i18n 只保留 `views.preview.*`。
> - 渲染子进程池**即用即销**：`pool.shutdown(wait=False, cancel_futures=True)`，不用 `with`——超时/取消时阻塞等待子进程会卡住事件循环；`agent-docs/code.md` 的 `with ProcessPoolExecutor(...)` 写法在本项目不适用。
> - 大模型能力已接入（可选、默认关闭，配置在 `llm` 分组）：两个方向都在用——**插件调模型**（`core/llm.py` 的 `LLMService`，用于「查不到时让模型挑候选」与「详情页一句话摘要」）与**模型调插件**（`main.py` 里 4 个 `@filter.llm_tool`）。改这类能力前先读 [`agent-docs/llm.md`](agent-docs/llm.md) 与 [`agent-docs/llm-tools.md`](agent-docs/llm-tools.md)：失败一律降级不静默、工具名必须带 `hpt_` 前缀、工具 docstring 就是给模型的提示词（写错会让插件加载失败）。

---

## 1. 项目概览

`astrbot_plugin_help_panel_typst` 把 AstrBot 的插件与指令、事件监听、函数工具（含 MCP）、过滤器渲染成图片界面：

- `/helps` 卡片式帮助面板（分类卡片 + 全局编号），支持 `<编号>` 插件详情与 `s <关键词>` 搜索。
- `/helpss` 详细面板：分类 → 插件 → 指令三级信息。
- `/events` 事件监听 + 函数工具（含 MCP）；`/filters` 过滤器详情。
- 外观：Hero 品牌横幅（背景图 + 人格名统计）、4 套内置主题 + 10 个分类色槽、可自定义分类规则；Typst 渲染成 PNG → WebP，超高图自动切片。

> 历史名称 `astrbot_plugin_help_typst` 仍保留在默认忽略列表与部分文档路径中（升级兼容）。判断当前插件身份以 `metadata.yaml` 的 `name` 为准。

文件清单、目录树、运行时数据目录、装配与数据流、配置与分类规则见 [`docs/project.md`](docs/project.md)；两种架构风格的取舍与各层职责见 [`agent-docs/structure.md`](agent-docs/structure.md)。

## 2. 目录结构与架构

本项目固定采用**分层多文件风格**（不是单文件风格）：后续能力按职责落入既有分层，不因模板更新改回单文件。硬约束：依赖方向单向 `main.py → core → utils / domain`；`utils → domain`；`domain` 内部只允许 `config.py` 引用 `constants.py`。

- 新增常量（阈值、超时、文件名、映射表）→ `domain/constants.py` 的 `InternalCFG` / `DefaultCFG`，**禁止散落硬编码**。
- 新增配置项 → `_conf_schema.json` + `domain/config.py` dataclass 字段 + `load()` 兜底，默认值回落 `DefaultCFG`。
- 数据模型 → `domain/schemas.py`，用 `SafeStr` / `SafeName` 清洗，`model_config` 设 `extra="ignore"`。

两种架构风格的取舍与各层职责见 [`agent-docs/structure.md`](agent-docs/structure.md)；本项目的实际目录树、运行时数据目录与数据流见 [`docs/project.md`](docs/project.md)。

## 3. 技术栈与依赖

- Python：代码保持 **3.10 兼容语法**（`list[str]`、`X | None`），不依赖 3.11+ 语义；实际运行环境由 AstrBot 决定（上游客栈基线 3.12+ / AstrBot ≥ 4.14.7，本项目不跟进）。
- AstrBot **>= 4.29.2**（见 `metadata.yaml`；`views/` 页面自该版本起被识别）：`astrbot.api.star`（`Context` / `Star` / `StarTools`）、`astrbot.api.event`（`filter` / `AstrMessageEvent`）、`astrbot.api`（`logger` / `AstrBotConfig`）、`core.star.*`、`core.agent.mcp_client.MCPTool`。
- `typst >= 0.14.7`（`typst.compile()` 编译、`typst.Fonts` 扫描字体）与 `pydantic`（V2）写进 `requirements.txt`；**Pillow** 由 AstrBot 运行环境提供，**不在** `requirements.txt`；项目不依赖 `fonttools`。
- 依赖只进 `requirements.txt`，复杂/较重的依赖**惰性 import**；禁止无关依赖，禁止把日志库写进 `requirements.txt`；依赖缺失必须优雅降级，不能让插件加载失败。细则见 [`agent-docs/code.md`](agent-docs/code.md)。

## 4. 核心代码规范

硬规则（不可让步，细则见 [`agent-docs/code.md`](agent-docs/code.md)）：

- **日志唯一来源** `from astrbot.api import logger`：禁止 `import logging` / `logging.getLogger(...)`（含「SDK 缺失时退回标准库」这类降级分支），禁止 `loguru` 等第三方日志库；日志必须带 **`[HelpTypst]`** 前缀。**存量代码同样受检**：不因「历史遗留 / fork 带进来的旧写法」豁免，跑 `tools/sync-check.sh <项目路径>` 的「代码」栏，`❗日志存量` 即不合格。
- **类型**：函数签名全量注解；禁止 `Any`；禁止无理由 `# type: ignore`；新增指令方法用 `cmd_` 前缀并标注 `AsyncGenerator[MessageEventResult, None]`（历史 `show_menu` / `show_events` / `show_filters` 保持不变）。
- **并发**：禁止阻塞事件循环；数据分析、编译、图片处理走 `asyncio.to_thread` 或子进程；渲染路径的 `ProcessPoolExecutor` 即用即销（`shutdown(wait=False, cancel_futures=True)`），静态渲染按 mode 持 `asyncio.Lock`。
- **视图**：页面对后端只走 bridge，禁止裸 `fetch` / `new EventSource`（沙箱 iframe 里必然 401）；取不到 bridge 要有中文兜底提示。
- **错误**：外部 IO 必须 try/except 并记录日志；禁止静默吞异常、禁止空 `except: pass`；配置值防御式校验统一走 `domain/config.py` 的 `_as_int` / `_as_float` / `_as_bool`，不要散写 `int()` / `bool()`。
- **注释与 docstring**：注释只写 non-obvious reason；不保留被注释掉的旧代码、半成品 TODO、调试输出；**指令 docstring 就是帮助面板展示描述**，用中文一句话面向使用者书写。
- **模型调用**：取 Provider 走「异步优先、同步回退」；`text_chat` 失败（超时 / 取不到模型 / 不支持图像）**禁止静默当作成功或放行**，必须显式报错或按配置降级；独立问答要隔离会话（`contexts=[]`）。本项目全部模型调用集中在 `core/llm.py`，业务编排在 `core/assistant.py`，不要在别处另写一套取 Provider / 超时 / 缓存。细则见 [`agent-docs/llm.md`](agent-docs/llm.md)。

命名、类型细节、注释、错误处理与降级、并发写法、回复消息、权限、指令注册示例、配置读取模式：见 [`agent-docs/code.md`](agent-docs/code.md)；本项目样式预览放在 `views/preview/`（原生 ES module + bridge，零构建），视图规范见 [`agent-docs/views.md`](agent-docs/views.md)；PR 描述另见 [`agent-docs/notes.md`](agent-docs/notes.md)。

## 5. 配置与数据文件

- `metadata.yaml` 的字段口径与 `category` 市场分类：见 [`agent-docs/metadata.md`](agent-docs/metadata.md)。本项目不使用 `@register`，发版只改 `metadata.yaml` 的 `version` 与 `CHANGELOG.md`。
- `_conf_schema.json` 的字段格式、分组与折叠、默认值：见 [`agent-docs/config.md`](agent-docs/config.md)。
- **schema 是扁平字典**：顶层 key 即配置项 key，禁止 `fields` / `schemaVersion` 之类自造外壳——套错外壳 = 一个配置项都不生成，也不报错。
- **字体与插件下拉的 `options` 由运行时写入内存 Schema**（`FontManager.update_json_schema`），磁盘 `_conf_schema.json` 不被运行时改写；`git diff` 里出现 `options` 差异说明有人手改过，需要人工核对。
- 新增配置项**三处同步**：`_conf_schema.json` + 代码读取 + README 配置表；默认值在 `DefaultCFG` 与 schema 的 `default` **两处**维护。影响布局/出图的新配置项必须加入 `InternalCFG.CACHE_SENSITIVE_CONFIGS`，否则缓存不会失效。
- **用户数据只能落插件数据目录** `StarTools.get_data_dir()`（`data/plugin_data/astrbot_plugin_help_panel_typst/`）；**禁止写进插件自身目录**——更新/重装会覆盖插件目录，数据直接丢。配置写入走 `_save_config_patch`（只传本次改动的键）。
- 让用户选模型用 `_special: "select_provider"`，**留空 = 当前会话的对话模型**；解析见 [`agent-docs/llm.md`](agent-docs/llm.md)（本项目 `llm.provider_id` 已按此实现）。
- 依赖新版才有的字段或能力时，必须在 `metadata.yaml` 的 `astrbot_version` 写下限——旧版对未知字段**静默忽略**，填了不生效且不报错。
- **页面显示名**：独立插件页的侧边栏 / 悬停卡片 / 详情页标题只认 `metadata.yaml` 的 `views[].title`，**不声明就回落成页面目录名**；单为显示名（`title` / `description`）不必抬高 `astrbot_version`——旧版静默回落、页面与功能照常（本项目已因 `views/` 目录本身要求 `>=4.29.2`，不涉及这条豁免）。本项目已用 `views/preview/` 并在 `metadata.yaml` 声明了 `views`（`name` 必须等于目录名 `preview`），改动显示名时同步 `views[].title` 与 i18n 的 `views.preview.*`，细则见 [`agent-docs/metadata.md`](agent-docs/metadata.md)。
- 配色、分类规则与持久化细节见 [`docs/project.md`](docs/project.md)；渲染契约与缓存机制见 [`docs/project-render.md`](docs/project-render.md)。

## 6. 指令注册与命令清单

指令组 / 子命令 / 事件监听的注册示例、README 命令表格式：见 [`agent-docs/code.md`](agent-docs/code.md)。硬约束：**管理类命令必须加** `@filter.permission_type(filter.PermissionType.ADMIN)`。**LLM 工具不继承命令权限**：把功能注册成 `@filter.llm_tool` 时，写操作必须在函数体内自己 `event.is_admin()` 判权，细则见 [`agent-docs/llm-tools.md`](agent-docs/llm-tools.md)。

| 指令 | 权限 | 说明 |
|---|---|---|
| `/helps` | 任意 | 卡片式帮助面板（别名 `/功能` `/菜单` `/帮助`）；支持 `<编号>`、`<插件名>`、`@插件名`、`s <关键词>` |
| `/helpss` | 任意 | 详细帮助面板（插件下展开指令标签组），参数同上 |
| 引用面板图 + 纯数字 | 任意 | 回复面板图只发一个数字 → 该编号的插件详情 |
| `/events` | 任意 | 事件监听 + 函数工具（含 MCP）列表（别名 `/事件` `/事件监听`），支持 `s <关键词>` |
| `/filters` | 任意 | 过滤器详情（别名 `/过滤器` `/过滤`），支持 `s <关键词>` |
| `/typst font` | 管理员 | 扫描字体并自重载插件 |
| `/typst warm` | 管理员 | 立即预热四个静态面板的缓存图 |

> 另注册 4 个 **LLM 工具**（不是指令，只在开启「大模型能力」时激活）：`hpt_search` / `hpt_detail` / `hpt_panel` / `hpt_help`，见 [`docs/project-commands.md`](docs/project-commands.md)。

本项目**只注册一个事件处理器**（`on_quote_reply` + `QuoteOrderFilter`），其触发条件、查询意图解析、编号快照与 `_panel_memo` 协议见 [`docs/project-commands.md`](docs/project-commands.md)。新增/修改指令时同步该页与 README 命令表。

## 7. 文档维护规范（强制）

**未同步 `README.md` 与 `CHANGELOG.md` = 任务未完成。** 细则按主题外置，动手前读对应页：

| 你要做的事 | 先读 |
|---|---|
| 写 / 改 `CHANGELOG.md`（流程、写作硬标准、版本号时机） | [`agent-docs/changelog.md`](agent-docs/changelog.md) |
| CHANGELOG 分组格式、加粗、破坏性标记、老版本折叠 | [`agent-docs/changelog-format.md`](agent-docs/changelog-format.md) |
| 写 / 改 `README.md`（写作视角、表头与四大板块、双语） | [`agent-docs/readme.md`](agent-docs/readme.md) |
| 写 / 改 `metadata.yaml`（`category` 分类等） | [`agent-docs/metadata.md`](agent-docs/metadata.md) |
| 写 / 改 `_conf_schema.json`（字段、分组折叠） | [`agent-docs/config.md`](agent-docs/config.md) |
| 写 / 改 `views/preview/`（bridge、沙箱、配色、i18n） | [`agent-docs/views.md`](agent-docs/views.md) |
| 写代码（命名、日志、并发、指令、配置读取） | [`agent-docs/code.md`](agent-docs/code.md) |
| 调用大模型 / Provider（取模型、text_chat、流式、多模态、失败语义） | [`agent-docs/llm.md`](agent-docs/llm.md) |
| 让模型调用插件功能（`@filter.llm_tool`、工具描述、权限、命名冲突） | [`agent-docs/llm-tools.md`](agent-docs/llm-tools.md) |
| 定目录结构、分层、新文件放哪 | [`agent-docs/structure.md`](agent-docs/structure.md)、[`docs/project.md`](docs/project.md) |
| 写 PR 描述 | [`agent-docs/notes.md`](agent-docs/notes.md) |
| 提交信息（type / scope / subject / 正文 / 粒度）、版本号与验证 | [`agent-docs/commit.md`](agent-docs/commit.md) |
| 收尾自查（每次改动 / 提交前 / 按需） | [`agent-docs/checklist.md`](agent-docs/checklist.md) |

> **CHANGELOG 硬标准（写在这里，不必翻页）**：每条必须能回答「使用者手上的版本到这个版本，他**感知到**什么不同」。出现类名/函数名/模块名、文件路径、源码后缀、缓存与并发策略、日志埋点、重构或依赖升级 = **不合规——格式再对也不合规**。纯内部改动不记入。逐条判据、正反例与 30 秒自检见 [`agent-docs/changelog.md`](agent-docs/changelog.md) 的「写作硬标准」。

**本项目回填口径**（与上游细则不同处，以此为准）：README 只维护中文单语版，不写语言切换链接、不放许可证章节、不加版本徽章；CHANGELOG 的 v0.4.3 及以前历史段沿用旧内联格式不改写（老版本折叠已按上游规则启用，历史段不回溯补 `⚠️` 标记与 summary 重点句，折叠阈值见文件头回填差异）；发版时只改 `metadata.yaml` 的 `version` 与 `CHANGELOG.md`（无 `@register`）。

**多会话并行**：改 `CHANGELOG.md` / `README.md` 这类共享文件前必须先读取当前内容，只做定位式追加，**严禁整文件覆盖**（会盖掉他人条目）。完整协议见 [`agent-docs/changelog.md`](agent-docs/changelog.md) 的「多会话并行开发」节——**该文件缺失时本句只是残缺提醒，协议本身失效**（上表任一文件缺失同理，`agent-docs/` 须整个带走）。

## 8. 提交与发布流程

- **功能完整做完就主动展示提交方案**：任务目标全部达成、验证命令跑通、README / CHANGELOG 已同步、改动可单独描述与回滚时，**不等用户先开口**：待提交文件清单 + `git diff --stat` + **2–3 个候选提交标题**（注明侧重并标出推荐项）。
- **功能未完整就不提提交**：中间态、验证未过、有未完成子项或待用户拍板取舍时，只汇报进度与下一步，不提示提交、也不问「要不要提交」。判定口径见 [`agent-docs/commit.md`](agent-docs/commit.md)「何时展示提交方案」。
- **用户选定标题（或自拟并确认）后才 commit**；**禁止自动推送**：commit 后停手汇报，不得顺势 push；推送须复述用户本轮原话、展示待推提交（hash + 标题）与目标分支/tag，取得本轮确认后才推；授权一次性，不延续（确认 commit ≠ 授权 push）。
- **版本号只在准备发布时递增**：日常提交不碰 `metadata.yaml` 的 `version`；一次发版汇总多个提交后才确认版本号，并同步 CHANGELOG 与 `metadata.yaml`。
- **测试默认不写**：不主动新建测试文件、不为每次改动补测试、不把测试当提交门槛——只有用户明确要求「写测试 / 加单测」时才写。**禁止为「防止某实现被改回去」写测试**锁死内部细节，那会让正常重构变红。
- 提交信息内容标准（type 用法、scope、subject 长度、正文与 footer、粒度、正反例）、SemVer 档位与验证命令见 [`agent-docs/commit.md`](agent-docs/commit.md)。
- 本项目验证：`python -m compileall -q .`、`python -m ruff format .`；改 `views/preview/` 静态资源后跑 `node --check views/preview/app.js`；涉及渲染的改动手工核对缓存失效逻辑（清 KV 与 `cache_menu_*` 后重测）。

## 9. 最终检查清单

三档清单（每次改动完成时 / 提交前 / 按需）见 [`agent-docs/checklist.md`](agent-docs/checklist.md)。本项目额外三条：日志前缀为 `[HelpTypst]`；README 与 CHANGELOG 已同步（面向用户、保留他人条目）；新增渲染路径相关改动已核对 `CACHE_FILES` / `CACHE_SENSITIVE_CONFIGS` / 模板契约三处一致性。

## 10. 本项目细则索引（回填）

| 你要做的事 | 先读 |
|---|---|
| 了解装配、目录树、运行时数据目录、核心数据流、预热、配置与分类规则 | [`docs/project.md`](docs/project.md) |
| 改渲染契约（payload / sys_inputs / 模板）、缓存判定与陷阱、字体与背景图 | [`docs/project-render.md`](docs/project-render.md) |
| 改指令、查询意图、引用回复解析、编号快照、命令清单 | [`docs/project-commands.md`](docs/project-commands.md) |
