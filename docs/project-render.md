# 渲染契约与缓存（本项目回填）

> 本文件是 [`../AGENTS.md`](../AGENTS.md) 的项目细则页：payload / sys_inputs 契约、模板契约、静态缓存判定与常见陷阱、字体与背景图规则。
> **改渲染相关代码前必读**；数据流与目录结构见 [`project.md`](project.md)。

---

## 渲染契约（payload / sys_inputs）

`utils/view.py` 写出的 payload 按布局模式分支，模板依赖以下键：

- `command` / `command_detail`：`title`、`mode`、`prefixes`、`fonts`、`plugin_count`、`enabled_count`、`category_columns`
- `plugin_detail`：`title`、`mode`、`prefixes`、`fonts`、`plugin`、`admin_commands`、`normal_commands`、`event_listeners`
- `event` / `filter`：`title`、`mode`、`prefixes`、`fonts`、`plugin_count`、`giants`、`columns`、`singles`
- **分页与卡片拆开**：页眉/页脚高度在结尾的 `#context` 里量出来，再算出「一页正文可用高度」`limit = max_page_height - 页眉 - 页脚`，通过 `make_body(limit) → render_page_body(limit)` 一路传给 `category_card` / `plugin_card` / `render_singles_section` / `render_plugin_detail`。卡片默认整张换页（`must_break = limit > 0pt and 卡片高 > limit`，为 `false` 时不会被拆成两半），只有单卡高过一页正文时才把外层与内层 block 一起设成 `breakable: true`。漏传 `limit`（或让内层 block 保持 `breakable: false`）会让超长内容越过页脚画到页面外——历史 bug 就是这么来的。Typst 里带默认值的参数是命名参数，必须写 `limit: limit`，位置传参会报 `unexpected argument`。
- 所有模式统一注入 `colors`（激活配色 + 禁用灰化色板：卡片底色为深色时自动换用 `DISABLED_COLORS_DARK`，否则用 `DISABLED_COLORS`）、`system_name`（人格名，空串时模板不渲染该列）、`page_width`（页面总宽度，pt，模板据此设置 `#set page`；缺键按 830pt 兜底）、`content_columns`（卡片内部小块并排列数：页宽 ≥ 830pt 为 3，更窄为 2；缺键按 3 兜底）与 `plugin_two_lines`（插件行双行模式，缺键按 false 兜底）

`core/worker.py` 向模板传入 `sys_inputs`：恒有 `json_string`、`timestamp`；搜索时额外有 `query_regex`（`re.escape` 后的原始关键词）；背景相关为 `bg_image`（相对模板目录的路径）、`hero_header`（`"true"/"false"`）；品牌资源为 `logo_image`（相对模板目录的路径，空串表示文件缺失）；另有 `max_page_height`（按 `split_height × 72 / ppi` 换算成 pt，模板据此控制页脚上提与分页）。改 `view.py` / `worker.py` / `base.typ` 时保持键名一致。

**协议约定**：`sys_inputs` 的值一律按字符串传（Typst 侧 `sys.inputs.at(...)` 取回后由模板顶部集中解析成 bool / 数组）；payload 里的键模板必须用 `.at(key, default: ...)` 兜底，缺键不得导致整页编译失败。

## 模板契约（templates/base.typ）

- `templates/base.typ` 只消费 `payload` 与 `sys_inputs`；新增字段在 `utils/view.py` 注入，模板侧对缺失字段提供默认值（旧缓存 JSON 不应导致编译崩溃）。
- 修改 payload 键名时，同步 `view.py`、`worker.py`、`base.typ` 三处。
- **协议解析集中在模板顶部**：`sys_inputs` 的字符串布尔（`hero_header`）与数组（`prefixes`）在文件头部解析成 `hero_header_enabled` / `primary_prefix` 等变量，后续只用变量；不要在渲染路径里散做 `== "false"` 比较。
- **Typst 不能探测文件是否存在**（`image()` 缺文件 = 硬编译错误，无 try/catch）：需要模板引用的可选资源（如品牌徽标）由 Python 侧探测后注入相对路径，缺失时注入空串，模板按空串跳过，保证整页仍能编译。

## 缓存机制

- 静态模式 → 文件名映射见 **`InternalCFG.CACHE_FILES`**（`command` / `command_detail` / `event` / `filter`）。
- KV key：`typst_cache_{mode}`；缓存文件以 `CACHE_FILES` 的值命名（如 `cache_menu_command.json/.png/.webp`，超高图为 `_partN.webp`）。
- 缓存命中 = **内容 hash（JSON 的 MD5）+ 配置快照 + PNG 图片头有效** 三重比对（`_check_cache`）；命中后还会复查对应 WebP 是否存在。
- 配置快照包含：`InternalCFG.CACHE_SENSITIVE_CONFIGS` 中的配置项、当前生效的 `effective_fonts` / `effective_colors`、背景图指纹（路径 + 大小 + mtime）、模板指纹（路径 + 大小 + mtime）。
- **新增布局相关配置时必须加入 `CACHE_SENSITIVE_CONFIGS`**（或显式注入快照），否则缓存不会失效。

## 缓存相关陷阱

1. **模板改动靠指纹失效**：模板自身的 mtime/大小已纳入快照，换模板文件会自动重编；但只改模板**引用的**资源（`resources/` 下的图片、字体）时指纹不变，仍需清掉对应 KV key 与 `cache_menu_*` 文件再验证。
2. **新增渲染模式**：必须同时登记 `InternalCFG.CACHE_FILES`（决定缓存文件名与并发锁）、在 `main.py` 绑定指令、在 `utils/view.py` 生成 payload、在 `templates/base.typ` 消费新字段；漏登记会落到 `cache_unknown` 且无锁。
3. **`RenderMode` 枚举是历史遗留**：当前调度使用字符串 mode，以 `CACHE_FILES` 为准，不要只改枚举就以为新增了模式。四个静态模式现已与枚举成员对齐（新增模式仍需按上一条四处登记）。
4. **静态产物是「临时 stem + 原子替换」**：编译先写 `temp_<uuid>.png/.webp`，成功后 `os.replace` 成 `cache_menu_*`；不要再改回「编译前先删旧文件」，那会删掉在途请求正在发送的图片。
5. `rendering.timeout_compile` 与 `rendering.max_concurrent_tasks` 已接入渲染路径（编译外层全局信号量 + `wait_for` 超时）；不要绕过信号量直接调用 `execute_render_task`。`wait_for` 的预算是 `timeout_compile + InternalCFG.COMPILE_POSTPROCESS_GRACE`：同一个 worker 任务里既跑 Typst 编译又跑切片/WebP 转码，转码是确定性的 Pillow 工作量，页数多时单靠编译预算会把正常渲染判成超时（事件面板十几页很常见）。
6. **预热只读不写第二套缓存**：`core/prewarm.py` 一律经 `renderer.render(data_pipeline, mode)` 走正常静态路径（同样的 hash/快照校验、同样的原子替换）；`prewarm_enabled` / `prewarm_interval` 只控制何时触发，**不改变出图**，因此不要加入 `CACHE_SENSITIVE_CONFIGS`。
7. **进程池启动方式可切**：`_compile_once` 统一经 `TypstRenderer._new_process_pool()` 建池，不要直接 `ProcessPoolExecutor(max_workers=1)`。默认 fork（快）；`rendering.compile_use_spawn` 打开后走 spawn，用于规避「主进程加载了自带线程池的原生库（onnxruntime / OpenBLAS 等）→ fork 出的 worker 在 libc 内 segfault → BrokenProcessPool」这一类宿主环境崩溃。两条路径的产物必须一致，改动编译参数时都要测。该开关**不影响出图内容**，不要加入 `CACHE_SENSITIVE_CONFIGS`。

## 字体

- 搜索路径 = `resources/fonts` + 自定义字体目录（`custom_font_path`，留空为数据目录 `fonts/`）+ 系统字体目录。**扫描与编译共用** `FontManager.get_search_paths()`，改路径逻辑时两边自动一致。
- `typst.Fonts(font_paths=...)` 扫描字体家族；选择框排除固定表情字体 `DefaultCFG.EMOJI_FONT`。
- 渲染字体列表 = 用户选定且可用的字体 + 兜底（`DefaultCFG.DEFAULT_FONT_ORDER`）+ **固定追加** `Noto Color Emoji`（`get_render_font_list`，保证列表非空）。
- Schema 同步：`FontManager.update_json_schema` 只改写内存 live schema（`config.schema`），不写磁盘 `_conf_schema.json`，使新字体/预设无需重载即出现在面板；`prune_invalid_config_items` 清理已失效选择。
- `appearance.rescan_fonts` 是**一次性开关**：插件初始化/卸载时扫描字体，随后自动复位为 false。
- 新增字体格式支持 → 同步 `font.py` 的扫描过滤、`README.md` 的字体说明，并确认 `typst` 编译侧支持。

## 背景图 / Hero

- 解析优先级：`header_background`（单文件）→ `background_dir`（自定义目录）→ 数据目录 `backgrounds/`。
- 只扫描目录**根层**的栅格图片（`.png/.jpg/.jpeg/.webp/.gif`，即 `InternalCFG.BACKGROUND_IMAGE_EXTS`，仅 Typst 能解码的格式），排除 `cache_` / `temp_` 前缀，并校验图片头与扩展名一致；扩展名按**小写**比较（Linux 区分大小写，`.PNG` 也算），`header_background` 同样受该白名单约束，不支持时回退目录扫描。
- `background_random` 在**每批次渲染开始时只随机一次**（`render()` 内的局部变量 `bg_image`，不存实例属性），快照与本次编译使用同一个值；不要在模板或 worker 内再次随机，也不要把背景图放回 `self` 上（并发请求会互相覆盖）。
- **随机背景跟着「重编」轮换**：静态缓存校验时用 `_cached_background()` 取上次那张图（要求开启随机、未显式指定单图、仍在 `_background_scan_dirs()` 候选目录内且文件完好），命中即沿用，只有真要重编时才用本批次新随机到的 `bg_image`。原理：背景指纹是快照的一部分，若每次请求都重新随机，快照永远对不上，静态缓存等于失效（每次都整页重编）。临时路径（搜索/详情）不查缓存，仍每次随机。
- 背景图变更通过快照指纹自动使缓存失效；`hero_header` 关闭或无背景图时回到经典白色卡片布局。
- 背景图注入依赖 Typst `root`：`root = commonpath(模板目录, 数据目录, 插件根目录, 背景图)`。`插件根目录` 必须在内，否则模板里的 `../resources` 徽标会越出沙箱；跨盘符（Windows）或无共同父目录时**只放弃背景图**并回落到插件根目录（整页仍编译），不要假设背景一定可用。
