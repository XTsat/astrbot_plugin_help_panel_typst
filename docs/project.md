# 项目结构与数据流（本项目回填）

> 本文件是 [`../AGENTS.md`](../AGENTS.md) 的项目细则页：本项目的核心文件清单、目录树、运行时数据目录、分层约束、核心数据流与配置/分类规则。
> 模板通用规则见 [`structure.md`](../agent-docs/structure.md)；渲染与缓存见 [`project-render.md`](project-render.md)。

---

## 核心文件清单

| 文件 | 必选 | 职责 |
|---|---|---|
| `main.py` | ✅ | 插件入口：注册指令、组装组件、请求编排与消息收发（含自我重载） |
| `metadata.yaml` | ✅ | 插件元信息（name、version、author、desc、repo、astrbot_version、tags） |
| `_conf_schema.json` | ✅ | WebUI 配置 Schema；字体/插件下拉 `options` 在运行时同步到内存 Schema，**不改写磁盘文件** |
| `README.md` | ✅ | 中文文档（功能、指令、配置、其它），面向使用者 |
| `CHANGELOG.md` | ✅ | 变更日志，顶部固定 `[Unreleased]` |
| `LICENSE` | 既有 | 许可证文件（上游规则：仅在用户明确指定时新建；README 不写许可证章节） |
| `logo.png` | ✅ | 插件图标 |
| `requirements.txt` | ✅ | 运行时依赖（`typst`、`pydantic`） |
| `domain/` `utils/` `core/` | ✅ | 分层业务代码（见下） |
| `templates/base.typ` | ✅ | Typst 渲染模板：消费 JSON payload 与 sys_inputs |
| `resources/` | ✅ | 内置字体与背景图 |
| `views/preview/` | 可选 | 样式预览页静态资源（`index.html` / `app.js` / `style.css`），数据来自 `main.py` 注册的 Web API |
| `.astrbot-plugin/i18n/` | 可选 | 提示文案的多语言文件（`zh-CN.json` / `en-US.json`），无对应文件时回落中文 |
| `preview/` | 可选 | README 用图统一存放处：功能预览图与首图 `hero_preview.png` |

## 目录树

```
main.py              # [入口] 注册指令、组装组件、请求编排与消息收发（含自我重载）
domain/              # [数据定义层] 最底层，不做跨层依赖
  constants.py       #   InternalCFG / DefaultCFG / RenderMode（阈值、默认值、映射、主题色板、两列高度估算系数）
  config.py          #   TypstPluginConfig 及各子配置 + load() 兜底 + 分类匹配 + 配色解析
  schemas.py         #   RenderNode / PluginMetadata（SafeStr/SafeName 输入清洗）
utils/               # [通用工具层] 禁止 import core/ 或 main
  hash.py            #   calculate_hash（MD5，用于缓存内容哈希）
  font.py            #   FontManager：字体扫描、schema 同步、字体列表清洗
  image.py           #   图片头/扩展名校验、尺寸读取、PNG → WebP 切片
  schema.py          #   运行时同步插件屏蔽项下拉（字体下拉在 font.py）
  query.py           #   查询意图解析：编号 / @插件名 / s 关键词 / 引用消息里的编号
  view.py            #   HelpHint(文案) / MsgRecall(发送撤回) / TypstLayout(布局 JSON)
core/                # [核心业务层] 纯 Python 逻辑
  analyzer.py        #   BaseAnalyzer + Command/Event/Filter 分析器（组装 RenderNode 树）
  renderer.py        #   TypstRenderer：路径策略、缓存、背景图解析、子进程调度
  worker.py          #   RenderTask + execute_render_task（typst.compile，即用即销）
  preview.py         #   PreviewService：样式预览页的取数、试渲染、应用配置与内存缓存
  llm.py             #   LLMService（取 Provider / 单次问答 / 内容哈希缓存）+ SummaryStore（摘要落盘）
  llm_text.py        #   提示词与「给模型看的文本」（候选清单 / 搜索结果 / 详情 / 摘要清洗）
  assistant.py       #   HelpAssistant：搜索、详情、自然语言兜底、摘要的业务编排
  style_pack.py      #   样式包导出/导入（一个 JSON = 主题 + 分类规则 + 版式），复用 preview 的收敛链路
  prewarm.py         #   PrewarmService：启动后与插件条目变化时的静态缓存预热（后台任务 + 指纹比对）
  order_index.py     #   OrderSnapshotStore：「编号 → 插件名」快照（引用回复按发图那一刻的编号解析）
templates/base.typ   # 渲染模板
views/preview/       # 样式预览页静态资源（app.js / index.html / style.css）
.astrbot-plugin/     # 插件元数据与多语言文案（i18n/）
resources/fonts/     # 内置字体（LXGW Neo XiHei、Noto Color Emoji）
resources/images/    # 内置背景图（安装时导入数据目录 backgrounds）
preview/             # README 用图（功能预览图与首图）
_conf_schema.json    # 配置面板 schema
metadata.yaml        # 插件元信息与版本号
```

## 运行时数据目录

`StarTools.get_data_dir()`（按 `metadata.yaml` 的 `name` 定位，当前为 `data/plugin_data/astrbot_plugin_help_panel_typst/`）下的运行期文件：

```
fonts/        # 自定义字体目录（custom_font_path 留空时使用）
backgrounds/  # 缺省背景图目录；安装时自动导入 resources/images 中的栅格图，已存在文件不覆盖
cache_menu_{command,command_detail,event,filter}.json/.png/.webp(_partN)   # 静态缓存
temp_<uuid>.json/.png/.webp(_partN)                                        # 搜索/详情临时文件
order_index.json                                                           # 各静态面板最近一次的「编号 → 插件名」快照
llm_summary.json                                                           # 插件一句话摘要缓存 (仅开启大模型能力时生成)
```

- 插件初始化时：扫描字体、同步内存 Schema（字体/预设/屏蔽插件下拉）、清洗非法字体选项、导入内置背景图。
- 插件卸载时：清理 `temp_*`，并再次扫描字体以刷新配置面板的字体选项（仅内存）。

## 分层约束

依赖方向**严格单向**：`main.py → core → utils / domain`；`utils → domain`；`domain/` 只依赖自身（内部 `config.py` 可引用 `constants.py`）。

1. **新增常量**（阈值、超时、文件名、映射表）→ `domain/constants.py` 的 `InternalCFG` 或 `DefaultCFG`，**禁止散落硬编码**。
2. **新增配置项** → `_conf_schema.json` 补 schema + `domain/config.py` dataclass 字段 + `load()` 兜底逻辑；默认值回落到 `DefaultCFG`。
3. **数据模型** → `domain/schemas.py`，用 `SafeStr` / `SafeName`（带 `BeforeValidator`）做输入清洗，`model_config` 设 `extra="ignore"`。
4. **`utils/` 只向下依赖 `domain/`**；`core/` 可依赖 `utils` 与 `domain`；`domain/` 内部只允许 `config.py` 引用 `constants.py`。

## 核心数据流

```
/helps|/helpss|/events|/filters [编号 | @插件名 | s 关键词]
  ├─ utils/query.parse_query(...) → Query(intent, value)            # 意图解析，不按内容猜测
  └─ main.HelpTypst._handle_request(event, mode, query, order_lookup)  # 分析器/标题取自 _STATIC_PANELS
       ├─ _get_persona_name()                 # Hero 统计第三列（失败返回空串，不影响渲染）
       ├─ data_pipeline(save_path)            # 经 asyncio.to_thread 执行
       │    ├─ order_lookup(n) → 插件名 → get_plugin_by_name()  # 引用场景: 按发图那一刻的编号
       │    ├─ analyzer.get_plugin_by_order(n)    # 编号详情 → 按全局 order 精确命中
       │    ├─ analyzer.get_plugin_by_name(name)  # @插件名详情 → ID/展示名精确命中
       │    ├─ analyzer.get_plugins(query)        # 关键词 → 插件/节点递归剪枝；无参 → 全量
       │    ├─ (详情 / 详细模式) event_analyzer.get_plugin_event_listeners(...)
       │    ├─ font_manager.get_render_font_list(font_order)
       │    └─ layout.dump_layout_json(...)   # 标题/布局/颜色/字体/人格名 → JSON 落盘
       │         └─ 全量面板出图后 order_index.record(mode, plugins)  # 刷新编号快照
       └─ renderer.render(data_pipeline, mode, 搜索关键词, force_temp=意图是详情)
            ├─ 详情 / 搜索 / force_temp → temp_<uuid> 临时路径：不读写缓存，发送后延迟清理
            └─ 只有全量面板 → cache_menu_* 静态路径（命中/未命中判定见 project-render.md）
```

**大模型分支（可选，默认关闭）**：`query` 为空结果时先走 `_llm_empty_fallback`——插件名/关键词查不到才额外请求一次模型，由它从插件目录里挑候选；挑中一个就改写成详情查询重渲染，挑中多个只回候选清单（猜错插件比查不到更糟）。详情页还会在插件简介缺失或过短时用 `assistant.summary()` 补一句模型摘要，结果按 `插件名 + 内容指纹` 落到 `llm_summary.json`，插件没变就不重复请求。模型调用全部走 `core/llm.py` 的 `LLMService`：`contexts=[]` 会话隔离、`asyncio.wait_for` 收口超时、同输入命中内容哈希缓存（失败不缓存）、失败只降级不静默。

****布局模式与缓存模式是两回事**：`plugin_detail` 是「编号 / 插件名」详情页的布局模式，走临时路径、不进静态缓存；静态缓存只对应 `command` / `command_detail` / `event` / `filter` 四种。

**详情必须传 `force_temp=True`**：详情页没有搜索词，若按「关键词为空 = 静态」处理，渲染器会把 `cache_menu_*` 覆盖成详情图，下一次打开面板拿到的就是上一个插件的详情。判断依据只能是意图（`Query.intent`），不要退回「query 是否为空」。

**自动预热**（`core/prewarm.py`）：后台任务走与指令完全相同的数据流（`_build_static_provider` → `_make_data_pipeline` → `renderer.render(..., mode)`），因此预热产物与用户请求产物一致。启动后延迟 `InternalCFG.PREWARM_STARTUP_DELAY` 预热一轮，之后每 `prewarm_interval` 分钟比对插件条目指纹（`compute_plugin_fingerprint`：已安装插件 + 全部 handler），指纹变了才重编；`/typst warm` 可手动强制一轮。指纹只决定「值不值得跑」，内容是否需要重编仍由 `_check_cache` 判定，不要在预热里另建一套缓存判断。

## 配置、配色与分类规则

- 读取配置一律经 `TypstPluginConfig.load()`，缺项回退 `DefaultCFG`；不直接散读 `self.config[...]`。`rendering` / `appearance` 等子配置先 `isinstance(v, dict)` 收窄再取键。
- 防御式校验统一走 `_as_int` / `_as_float` / `_as_bool`（类型异常→默认值、越界截断、布尔只认 `true/false/1/0` 字符串）。
- `ignored_plugins` 统一转为 `set`，缓存快照中排序后再比较。
- 已关闭插件（`star.activated is False`）的展示由两个独立开关决定，**不要合并成一个三态项**：`hide_disabled_in_help`（默认 `False`，`/helps` `/helpss` 里灰化列出，开启后跳过）与 `hide_disabled_in_events`（默认 `True`，`/events` `/filters` 跳过，关闭后灰化列出）。两者都进 `CACHE_SENSITIVE_CONFIGS`。事件/过滤器面板的灰化靠 `RenderNode.disabled`（由分析器按 `star.activated` 打标）＋模板的 `node_disabled` / `node_name_fill` / `node_desc_fill` / `node_mark` 取 `disabled_*` 色板实现；两种面板共用同一套灰化色，不要另起一套。
- 分类规则由 `CategoryConfig.match(title, desc)` 归类：**名称/展示名命中优先**于简短描述/描述命中，同层级**长关键词优先**，长度相同按列表顺序；中文关键词子串匹配，纯英文关键词按整词匹配；全部未命中用兜底分类。缓存快照使用 `CategoryConfig.to_plain()`。
- 颜色来源：内置主题色板在 `DefaultCFG.PRESETS`，分类色槽为 `cat_slot_0`~`cat_slot_9`；分类规则 `color` 支持 `slot_N`、`#RRGGBB`、留空（按顺序自动分配）。新增主题预设只需在 `DefaultCFG.PRESETS` 登记配色，`active_preset` 与字体下拉 `options` 由 `FontManager.update_json_schema` 运行时同步到内存 Schema，不要手改磁盘 schema 的 `options`。

## 样式预览页（views/preview/）

- 静态资源 `index.html` / `app.js` / `style.css`，零构建（原生 ES module），通信只走 bridge（见 [`../agent-docs/views.md`](../agent-docs/views.md)）。目录为 `views/preview/`：AstrBot 自 4.29.2 起识别 `views/`，`metadata.yaml` 的 `astrbot_version` 已同步抬到 `>=4.29.2`；显示名由 `metadata.yaml` 的 `views[].title` 钉住，`name` 必须等于目录名 `preview`。
- 后端接口在 `main.py` 以 `api_` 前缀注册（`api_preview_options`、`api_preview_render`、`api_preview_apply`、`api_preview_style_export` / `api_preview_style_import`），路由必须带插件名前缀。
- 取数、试渲染、应用配置与内存缓存由 `core/preview.py` 负责；样式包导出/导入由 `core/style_pack.py` 负责（复用 preview 的收敛链路，非法颜色/失效字体/不存在的背景图跳过并提示）。
- 改静态资源后至少跑 `node --check views/preview/app.js`，并在插件详情页做一次真实访问验证。

## 持久化

- 插件配置写入统一走 `_save_config_patch`：只传本次改动的键（补丁），优先 `save_config_async(patch)`，旧版本 AstrBot 回落到 `asyncio.to_thread(save_config, patch)`；不要直接改写 `_conf_schema.json` 或整个配置文件。
- 数据目录通过 `StarTools.get_data_dir()` 获取，不写死绝对路径。
- 缓存元数据存于 AstrBot KV（`typst_cache_{mode}`）；图片/JSON 存于数据目录。
- 文件读写统一 `encoding="utf-8"` + `ensure_ascii=False`。
- 新增需要持久化的数据文件时：持 `asyncio.Lock`，先写 `.tmp` 再 `os.replace` 原子替换；写入前先读取并保留其它会话/用户已有内容。
- 临时文件用 `temp_` 前缀，任务结束后清理，避免数据目录堆积。
