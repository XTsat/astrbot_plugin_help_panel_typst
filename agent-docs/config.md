# 配置 Schema（_conf_schema.json）

> 本文件是 [`../AGENTS.md`](../AGENTS.md) 的细则页：`_conf_schema.json` 的字段格式、类型取值与 WebUI 呈现规则。
> 不在自动注入范围内，需要时用 `read` 打开。

---

- 新增配置项 → 先在 `_conf_schema.json` 补 schema，再在代码中实现读写；schema 里有的项必须在 README 配置表中出现（漏写 = 文档不全）
- **格式是扁平字典**：顶层 key 就是配置项 key，值是该配置项的 schema 节点（见下方示例）。**没有 `fields` 数组、没有 `schemaVersion` 之类的自造外壳**——AstrBot 直接把整个 JSON 当「key → 节点」解析，套错外壳等于没有配置项
- 常用节点字段：`type`（必填，`string`/`text`/`int`/`float`/`bool`/`object`/`list`/`dict`/`template_list`）、`description`（WebUI 显示的配置名）、`hint`（右侧问号里的补充说明）、`default`、`options`+`labels`+`subtitles`（下拉选项）、`slider`（`{"min","max","step"}`，仅 int/float）、`secret`（密钥类字符串遮罩显示）、`invisible`、`items`（`object`/`dict` 的子 schema）、`_special`（用户/会话选择器、`select_provider` 模型选择器等）
- 让用户选模型：`"provider_id": {"type": "string", "description": "用哪个提供商", "default": "", "_special": "select_provider", "hint": "留空 = 用当前会话的对话模型"}`。**留空必须能用**（回落当前会话模型）；解析与失败处理见 [`llm.md`](llm.md)。
- 配置分组用 `object` 嵌套表达（子 schema 放 `items`），WebUI 会按层级展示；**不要在 schema 里发明分组字段**。什么时候分组、怎么折叠见下方「分组与折叠」
- 配置项在文档（README 配置表、CHANGELOG）中引用时，**中文名在前、英文 key 在后**：统一写成「中文名（`key`）」形式，例如「超时时间（`timeout`）」「转发图片到其它群（`forward_image`）」；中文名取自 `_conf_schema.json` 的 `description` 字段（`hint` 是问号提示，不要用它当配置名），`key` 用反引号包裹。
- 配置持久化：`self.config["rules"]` 读写 → `self.config.save_config()` 保存
- 数据文件存于 `astrbot/data/plugin_data/<插件名>/`（通过 `StarTools.get_data_dir("插件名")` 获取路径）。**不要写进插件自身目录**：插件目录在更新/重装时会被整体覆盖，用户数据会直接丢失
- 写操作持 `asyncio.Lock`，读写用 `encoding="utf-8"` + `ensure_ascii=False`
- 原子写入：先写 `.tmp` 再 replace

最小可用示例（`_conf_schema.json`；≤4 项且单一用途时平铺即可，不必为了分组而分组）：

```json
{
  "timeout": {
    "type": "int",
    "description": "请求超时时间（秒）",
    "hint": "超过该时长未响应即判定失败并重试",
    "default": 30,
    "slider": {"min": 1, "max": 300, "step": 1}
  },
  "api_key": {
    "type": "string",
    "description": "API Key",
    "secret": true,
    "default": ""
  },
  "rules": {
    "type": "template_list",
    "description": "规则列表",
    "default": []
  },
  "notify_admin": {
    "type": "bool",
    "description": "失败时通知管理员",
    "default": true
  }
}
```

## 分组与折叠

**每个类别单独成一个 `object` 组**——组是分类的载体，不是布局技巧：

- **组名与 README 配置表的分类标题同名、一一对应**，不同名即 bug。词表收敛在 `基础` / `触发` / `输出` / `数据` / `高级` / `调试`，别每个插件自创：每个组都要多一份 `config.<组名>.description` 的 i18n。
- **单组 ≥2 项才成组**：1 项的类别并入相邻组；≤4 项且单一用途的插件直接平铺，不必为了分组而分组。
- **嵌套最多 2 层**（类别 → 子类别）：插件配置对话框宽 900px，每层嵌套吃掉约 40px（`padding-left` + 卡片内外边距），第 3 层起右侧放不下「配置名 + 控件」。
- **默认全部展开**。只有组内全是调数值 / 无副作用项的组才写 `"collapsed": true`，且折叠组 ≤3 个——折叠状态只在当前页面实例内记住，重开对话框回到 schema 默认，「默认折叠」是**每次打开都要重新点一次**，收得越多成本越高。
- 折叠组里每一项取默认值时插件都必须能正常工作：凭据（`api_key` / `token`）、目标对象选择器（群 / 会话 / 模型）、功能开关属于「必须为非空 / 为真 / 选中」才可用，落进折叠组说明**分类错了**——先把该类别独立成展开组，其次让整组保持展开，不要为了折叠去挪项。
- 加 `enabled` 之类的总开关前，先确认平台级插件启停（插件卡片上的开关）是否够用；够用就别加——没有这个配置项，才没有「开关放哪」的问题。
- 组标题取 `description`、副标题取 `hint`（`obvious_hint: true` 让 hint 前置 ‼️）；`invisible: true` 是彻底隐藏，**不能代替折叠**。

**`collapsed` 的生效范围（写错静默失效）**：

| 位置 | 可折叠 |
|---|---|
| `type: "object"` 的组（第二层及以下） | ✅ `collapsed: true` 默认收起，点标题展开 |
| 最外层 / 根对象 | ❌ 不可 |
| 叶子项（`string` / `int` / `float` / `bool` / `text` / `secret`） | ❌ 写了无效 |
| `template_list` / `dict` / `list` | ❌ 不可 |

> AstrBot 自己的 `astrbot/core/config/default.py` 里有大量写在**叶子项**上的 `collapsed: true`，那是核心设置页「更多配置」折叠区的机制（搜索时还会自动展开），**对插件配置不适用**——照抄会静默无效。

示例（基础展开、高级默认收起、高级下再嵌一层网络）：

```json
{
  "basic": {
    "type": "object",
    "description": "基础",
    "items": {
      "api_key": {"type": "string", "description": "API Key", "secret": true, "default": ""},
      "timeout": {"type": "int", "description": "超时时间（秒）", "default": 30}
    }
  },
  "advanced": {
    "type": "object",
    "description": "高级设置",
    "hint": "通常无需修改",
    "collapsed": true,
    "items": {
      "max_concurrency": {"type": "int", "description": "并发上限", "default": 3},
      "network": {
        "type": "object",
        "description": "网络",
        "collapsed": true,
        "items": {
          "proxy": {"type": "string", "description": "代理地址", "default": ""},
          "verify_ssl": {"type": "bool", "description": "校验 SSL 证书", "default": true}
        }
      }
    }
  }
}
```

验收：只看组标题能说出插件有哪些能力 / 每个折叠组里没有决策项 / README 分类名与 schema 组名一致 / 叶子项上没有 `collapsed`。

## README 配置板块怎么写

- **配置表是备查资料，不是配置入口**：用户在 WebUI 插件详情页的设置里直接改配置、改完即时生效，很少专门翻 README 找配置项——所以阈值放低（能折叠就折叠），说明列写短，只讲「这一项控制什么」。
- 配置少就不分类：**≤ 4 项**直接一张表，不为了对称硬拆小节。
- 更多就按类别分组：每类一个 `###` 子标题 + 该类一张表，顺序按用户上手顺序（基础/常用在前，进阶/排障在后）；分类要与 `_conf_schema.json` 的真实结构对得上（顶层 key 与 `object` 分组），不要写出 WebUI 里根本不存在的分组。
- **单类 ≥ 4 项就折叠**（不必等到单类 > 10 行），或属于纯参考内容（逐字段明细、平台对照表、模板变量）时，把该类整表包进 `<details>` 折叠，`<summary>` 自解释（类别名 + 项数）：

```markdown
<details>
<summary>高级设置（12 项）</summary>

| 配置项 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| 并发上限（`max_concurrency`） | int | 3 | 同时处理的任务数量上限，超出后排队 |

</details>
```

- **关键配置不进折叠**：首次使用必须填的（API Key、必填地址、功能总开关）留在外面；折叠只装「不读也能用」的参考内容。
- **折叠在 WebUI 会降级**：AstrBot 插件详情页内嵌的 README 会过滤 `details`/`summary` 标签（README 弹窗与 GitHub 正常折叠），折叠块在那里变成普通文字、表格照常显示——因此折叠内容必须自洽可读，不能靠折叠藏必要信息。
- 表格列固定「配置项 / 类型 / 默认值 / 说明」；配置项写「中文名（`key`）」（规则见本文「配置 Schema」节），类型全篇统一（写 schema 的 `type`，或写 WebUI 里的中文类型），不要一张表里混用两种写法。
