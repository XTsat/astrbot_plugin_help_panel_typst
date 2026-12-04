# 指令与查询协议（本项目回填）

> 本文件是 [`../AGENTS.md`](../AGENTS.md) 的项目细则页：指令注册模式、查询意图解析、引用回复协议、README 命令表与当前命令清单。
> 通用注册写法见 [`code.md`](../agent-docs/code.md)；数据流见 [`project.md`](project.md)。

---

## 指令注册模式

```python
@filter.command("helps", alias={"功能", "菜单", "帮助"})
async def show_menu(
    self, event: AstrMessageEvent, query: GreedyStr
) -> AsyncGenerator[MessageEventResult, None]:
    """显示指令菜单"""
    ...


@filter.command_group("typst")
@filter.permission_type(filter.PermissionType.ADMIN)
def typst(self) -> None:
    pass


@typst.command("font")
async def cmd_scan_fonts(self, event: AstrMessageEvent) -> ...:
    """扫描字体并重载插件"""
    ...
```

- 参数用 `GreedyStr` 接收剩余文本，统一交给 `utils/query.parse_query()` 判意图（`s <关键词>` 搜索 / `<数字>` 编号详情 / 其它一律当作插件名详情，`@` 前缀可选）；编号详情按全局 `order` 精确命中，引用场景先查编号快照。`_dispatch_query` 会把 `event` / `filter` 面板的裸文本改判为搜索 —— 那两张面板没有单个插件详情视图。
- 本项目**只注册一个事件处理器**：`on_quote_reply` + `QuoteOrderFilter`，用于「引用面板图 + 只回一个数字」的快捷详情。过滤器必须保持严格：**引用的是机器人自己的图片消息** + 本次消息只含一个 1~4 位数字，三者缺一不可（见 `QuoteOrderFilter` 的 docstring）。只判断「有引用段」会截胡引用别人消息、引用别人图片、引用机器人文字提示等各种正常对话。除此之外不监听其它事件；新增监听器需在此处与命令清单同步说明。
- 面板图是**纯图片**（`chain_result` 只带 `Image`），且发图时拿不到自己消息的 id（`send()` 返回 `None`），因此**无法比对被引用的到底是哪一张图**。`_panel_memo` 按 `unified_msg_origin` 记住「本会话最近发出的面板模式」（TTL 由配置 `quote_reply_ttl` 驱动、0 表示不限制；上限 `PANEL_MEMO_MAX_SESSIONS`），`on_quote_reply` **必须有这条记录才响应**，否则引用机器人发的任意图片（别的插件的图表、表情包）再回数字都会被当成面板编号解析。不要加「没有记录就默认 command」的兜底。
- 编号快照：全量面板出图后由 `core/order_index.py` 记录「编号 → 插件名」，引用回复按**发图那一刻**的快照解析，避免面板更新后编号错位。

## README 命令表格式

README 中的命令表统一为「命令 / 权限 / 说明」三列：

| 命令 | 权限 | 说明 |
|---|---|---|
| `/helps` | 全部 | 显示卡片式帮助面板 |
| `/typst font` | 管理员 | 扫描字体并重载插件 |

## 当前命令清单

| 指令 | 权限 | 说明 |
|---|---|---|
| `/helps` | 任意 | 卡片式帮助面板（别名：`/功能`、`/菜单`、`/帮助`） |
| `/helps <编号>` | 任意 | 指定插件详情页（作者/版本/简介/管理员指令/普通指令/事件监听） |
| `/helps <插件名>` / `/helps @插件名` | 任意 | 按插件名（ID 或展示名）看详情；`normalize_plugin_name` 归一化后比较（大小写 / 中划线 / 空格 / 有无 `astrbot_plugin_` 前缀），字面量精确优先，歧义返回空 |
| `/helps s <关键词>` | 任意 | 搜索指令（关键词高亮） |
| `/helpss` | 任意 | 详细帮助面板，插件下展开指令标签组（别名：`/详细帮助`、`/详细功能`、`/详细菜单`）；同样支持 `<编号>`、`@插件名` 与 `s <关键词>` |
| 引用面板图 + 纯数字 | 任意 | 直接回复面板图只发一个数字 → 该编号的插件详情；面板按被引用的指令判定（含别名），编号按「那张图」的快照解析。仅 `command` / `command_detail` 支持（见 `PLUGIN_ORDER_MODES`），事件/过滤器编号是分组编号，会回一句提示 |
| `/events [s <关键词>]` | 任意 | 事件监听 + 函数工具（含 MCP）列表（别名：`/事件`、`/事件监听`） |
| `/filters [s <关键词>]` | 任意 | 过滤器详情（别名：`/过滤器`、`/过滤`） |
| `/typst font` | 管理员 | 扫描字体并自重载插件 |
| `/typst warm` | 管理员 | 立即预热四个静态面板的缓存图 |

> `<编号>` / `@插件名` 详情仅 `/helps` 与 `/helpss` 支持；`/events`、`/filters` 只接受 `s <关键词>` 搜索。
> 引用回复入口由 `QuoteOrderFilter` 收窄到「引用机器人自己发的图片 + 本次消息只含一个 1~4 位数字」，避免截胡群里正常的引用对话。
