# 代码规范

> 本文件是 [`../AGENTS.md`](../AGENTS.md) 的细则页：技术栈与依赖、插件骨架、命名、类型、注释、日志、错误处理、并发、回复与权限，以及指令注册与配置读取的写法。
> 不在自动注入范围内，需要时用 `read` 打开。

---

> **本项目回填（覆盖模板基线）**：代码保持 **3.10 兼容语法**（`list[str]` / `X | None`，不用 3.11+ 语义），`metadata.yaml` 声明 `astrbot_version: ">=4.9.2"`；模板的 Python 3.12+ / AstrBot ≥ 4.14.7 基线**不跟进**。本项目也不使用 `@register`，插件身份与版本一律以 `metadata.yaml` 为准，下文骨架示例里的 `@register(...)` 按此转换。

## 技术栈与依赖

- **Python 3.12+**（AstrBot ≥ v4.14.7 的运行要求；更早的 4.x 曾是 3.10，现版本已不支持）
- **AstrBot API**：`astrbot.api.star`（Context, Star, register, StarTools）、`astrbot.api.event`（filter, AstrMessageEvent）、`astrbot.api`（logger, AstrBotConfig）
- **依赖管理**：`requirements.txt` 中声明，复杂依赖优先 **惰性 import**（在方法内 import，避免启动时强制加载）
- **禁止引入**：不引入与原功能无关的依赖；非必要不新增 `requirements.txt` 声明
- **日志库**：唯一来源是 `from astrbot.api import logger`（AstrBot 官方插件文档要求「使用 `astrbot.api` 的 logger，而不是 `logging` 模块」）。**禁止** `import logging` / `logging.getLogger(...)` / `logging.basicConfig(...)`，也禁止 `loguru` 等第三方日志库、禁止把日志库写进 `requirements.txt`。理由与分层项目的写法见下文「日志」
- AstrBot 运行时已自带的依赖（如 `aiohttp`、`certifi`）可在惰性 import 中引用，import 失败时优雅降级

## 插件骨架

本项目骨架见 `main.py` 与 [`../docs/project.md`](../docs/project.md) 的分层说明（模板的 `scaffold/` 不随插件分发）。通用要点：

- 入口是 `Star` 子类，用 `@register(PLUGIN_NAME, 作者, 描述, 版本)` 注册；`__init__` 收 `Context` 与 `AstrBotConfig`。
- 命令用 `@filter.command_group` / `@xxx_group.command` 注册；管理类命令加 `@filter.permission_type(filter.PermissionType.ADMIN)`。
- `@register` 的版本参数**不是版本源**——插件版本以 `metadata.yaml` 的 `version` 为准（见 [`changelog.md`](changelog.md)）。

## 命名约定

| 元素 | 约定 |
|------|------|
| 模块级常量 | `UPPER_SNAKE`（`DEFAULT_TIMEOUT`、`MAX_CONCURRENCY`） |
| 私有方法 | `_` 前缀 + `snake_case`（`_rebuild_media_component`） |
| Web API 方法 | `api_` 前缀 |
| 命令方法 | `cmd_` 前缀 |
| 类名 | `PascalCase`（`MsgForward`、`ModelStatusPlugin`） |
| 文件名 | `snake_case`（`main.py`、`_conf_schema.json`） |

## 类型与语法

- Python 3.12+ 现代联合类型写法（`dict \| None`、`list[dict]`、`tuple[str, str]`）
- 函数签名**必须完整类型注解**（参数 + 返回类型）；用 `yield` 返回结果的命令/事件处理方法标注为 `AsyncGenerator[MessageEventResult, None]`
- 禁止 `Any` 作为类型注解（除非调用方签名强制要求）
- 禁止 `# type: ignore`（无理由的类型作弊）

## 注释规范

- **注释只写 non-obvious reason**：解释「为什么这么做」，而不是「做了什么」（代码本身应自文档化）
  - 坏：`# 设置超时时间为30秒`（代码已写 `timeout = 30`）
  - 好：`# 30秒超时，因为上游API的SLA承诺P99为25秒`
- **禁止残留 intermediate attempts**：不保留被注释掉的旧代码、TODO 但未完成的方案、调试输出
- 方法级 docstring 用中文说明用途/参数/返回（仅对 `_` 开头私有方法可省略，如果用途足够明显）
- 代码分区用 `# ---- 分区名 ----` 分隔条

## 日志

- **日志来源唯一**：`from astrbot.api import logger`。**禁止** `import logging` / `logging.getLogger(...)`（含「SDK 缺失时退回标准库」这类降级分支），**禁止** `loguru` 等第三方库——它按调用位置路由到 `astrbot.plugin.<插件名>`，自建 logger 会让插件详情页的独立日志等级与筛选失效。
- **存量同样受检**：老代码、fork 带进来的代码没有豁免。`tools/sync-check.sh <项目路径>` 会扫全仓 `.py`（跳过 `.git`、`__pycache__`、`venv`/`.venv`、`node_modules`、`site-packages`、`build`/`dist`），要求至少一处 `from astrbot.api import logger`，且全仓没有 `import logging` / `logging.getLogger(` / `loguru`；输出「代码」栏为 `❗日志存量` 即不合格，与版本落后无关。改到哪一段就迁哪一段，直到该栏变 ✅。
- **要脱离 AstrBot 单测的层**：留一个可注入出口（如 `core/logger.py` 的 `get_logger()`/`set_logger()`），由 `main.py` 在 `initialize()` 注入，未注入时写 stderr 兜底。这条规则靠 `tools/sync-check.sh` 的「代码」栏巡检守住，**不写测试**去锁。
- 统一 `logger.info/warning/error`，**必须带 `[{PLUGIN_NAME}]` 前缀**
- 错误信息带 emoji 前缀（`❌`、`⚠️`）
- 精确捕获异常类型（`asyncio.TimeoutError`），禁止空 `except: pass`（除非注释说明理由）
- 异常分类记录：ValueError = 非法参数，OSError = 文件/IO 错误；单规则失败不影响其它规则

## 错误处理与防御性编程

- 面对不规范的输入必须优雅 fallback（参考 `_get_safe_plugin_info` 风格）
- 外部 IO 必须 try/except 并记录日志，**不允许静默吞异常**
- 配置值防御式校验：`max(1, int(...))`、`(TypeError, ValueError)` → 默认值
- 降级链路清晰：首选方案 → 兜底方案 → 占位文本

## 并发

- 异步方法使用 `async/await`，**禁止阻塞事件循环**
- 并发限制用 `asyncio.Semaphore(MAX_CONCURRENCY)` + `asyncio.as_completed`，`finally` 中取消未完成任务
- 渲染/计算重活必须走 `asyncio.to_thread` 或子进程
- `ProcessPoolExecutor` 即用即销（`with ProcessPoolExecutor(...)`），子进程结束强制释放内存

## 回复消息

- 统一 `yield event.plain_result(...)`
- 用户可读输出用中文 + emoji 图标风格

## 权限控制

- 管理类命令加 `@filter.permission_type(filter.PermissionType.ADMIN)`

## 指令注册

```python
@filter.command_group("pfx")           # 指令前缀 /pfx
def pfx_group(self) -> None:
    pass

@pfx_group.command("sub")              # 子命令 /pfx sub
@filter.permission_type(filter.PermissionType.ADMIN)
async def cmd_sub(
    self, event: AstrMessageEvent
) -> AsyncGenerator[MessageEventResult, None]:
    yield event.plain_result("结果")
```

## 事件监听

```python
@filter.event_message_type(filter.EventMessageType.ALL)
async def on_message(
    self, event: AstrMessageEvent
) -> AsyncGenerator[MessageEventResult, None]:
    # 处理全部消息（若不 yield，则标注 -> None）
    pass
```

## 命令表格式（README 中呈现）

| 命令 | 权限 | 说明 |
|------|------|------|
| `/pfx help` | 全部 | 显示帮助 |
| `/pfx sub` | 管理员 | 子功能说明 |
| `/pfx sub <参数>` | 管理员 | 带参说明 |

## 配置读取模式

```python
DEFAULT_SETTINGS = {
    "timeout": 30,
    "max_retries": 3,
}

# 合并：只保留已知字段，丢弃未知字段
settings = {k: self.config.get(k, v) for k, v in DEFAULT_SETTINGS.items()}
```
