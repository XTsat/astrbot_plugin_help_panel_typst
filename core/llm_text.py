"""大模型的提示词与结果文本 (纯函数, 不碰 Provider)

单独成文件的原因: 提示词措辞、候选清单格式与「给模型看的文本」都是可读性资产,
改文案不该动到调用逻辑; 也方便在没装模型时单独跑通格式。

本模块的函数既服务 LLM 工具 (模型调插件), 也服务自然语言兜底 (插件调模型)。
"""

import json
import re

from ..domain import InternalCFG, PluginMetadata, RenderNode


def _clip(text: str, limit: int) -> str:
    """按字符截断并补省略号 (模型看到的清单不需要长描述)"""
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: limit - 1] + "…"


# ---- 候选清单 / 自然语言兜底 ----


def build_catalog(plugins: list[PluginMetadata]) -> str:
    """插件目录清单: 每行 `插件ID | 展示名 | 描述`

    只给模型「认名字」用, 不带指令树——清单会整段进 prompt, 越短越省 token。
    """
    lines: list[str] = []
    for plugin in plugins[: InternalCFG.LLM_CATALOG_MAX_PLUGINS]:
        desc = _clip(plugin.desc, InternalCFG.LLM_CATALOG_DESC_LIMIT)
        parts = [plugin.name, plugin.display_name or plugin.name]
        if desc:
            parts.append(desc)
        lines.append(" | ".join(parts))
    return "\n".join(lines)


def choose_plugins_prompt(question: str, catalog: str) -> str:
    """让模型从目录里挑候选插件 (只输出插件 ID, 便于解析)"""
    return (
        "下面是 AstrBot 已安装的插件清单, 每行格式为「插件ID | 展示名 | 描述」。\n"
        "用户想找的插件没有按名字/关键词查到, 请你判断清单里哪些插件最可能是他要找的。\n"
        "规则:\n"
        "1. 只输出插件ID, 每行一个, 最多 3 个, 按可能性从高到低排列;\n"
        "2. 插件ID 必须与清单中的完全一致, 不要编造, 不要输出展示名;\n"
        "3. 一个都不像就只输出 NONE, 不要解释。\n\n"
        f"清单:\n{catalog}\n\n"
        f"用户的话: {question}"
    )


def parse_choice(text: str, valid_names: set[str]) -> list[str]:
    """解析模型返回的插件ID 列表

    只认清单里真实存在的名字: 模型编出来的名字一律丢弃, 不给「猜错插件」的机会。
    """
    picked: list[str] = []
    for line in (text or "").splitlines():
        name = line.strip().strip("-*`'\" ")
        if not name:
            continue
        if name.upper() == "NONE":
            continue
        # 模型可能带上前缀或解释, 取第一个匹配到真实插件名的片段
        if name in valid_names:
            candidate = name
        elif len(name) >= 3:
            # 太短的片段 (如「天气」) 会命中一堆插件, 只接受足够长的包含关系
            candidate = next(
                (valid for valid in valid_names if name in valid),
                "",
            )
        else:
            candidate = ""
        if candidate and candidate not in picked:
            picked.append(candidate)
        if len(picked) >= 3:
            break
    return picked


# ---- 摘要 ----


def summary_prompt(plugin: PluginMetadata) -> str:
    """插件一句话摘要的提示词 (只输入插件元信息与指令名)"""
    commands = _command_names(plugin.nodes)
    detail = [f"插件ID: {plugin.name}"]
    if plugin.display_name:
        detail.append(f"展示名: {plugin.display_name}")
    if plugin.desc:
        detail.append(f"原始描述: {_clip(plugin.desc, 120)}")
    if commands:
        detail.append("它提供的指令: " + "、".join(commands[:10]))
    return (
        "根据下面的信息, 用一句不超过 30 个汉字的中文说明「这个插件能帮用户做什么」。\n"
        "要求: 直接说用途, 不要出现「该插件」「本插件」「这是一个」这类套话; "
        "不要编造信息里没有的能力; 只输出这一句话, 不要引号和解释。\n\n"
        + "\n".join(detail)
    )


def sanitize_summary(text: str) -> str:
    """清洗模型输出: 取首行, 去掉引号与常见套话前缀, 限制长度"""
    first = (text or "").strip().splitlines()
    line = first[0].strip() if first else ""
    line = line.strip("\"'“”‘’《》 ")
    for prefix in ("该插件", "本插件", "这个插件", "此插件"):
        if line.startswith(prefix):
            line = line[len(prefix) :].lstrip("是能可以:： ")
            break
    return _clip(line, InternalCFG.LLM_SUMMARY_MAX_CHARS)


# ---- 给模型看的文本结果 ----


def _command_names(nodes: list[RenderNode], parent_admin: bool = False) -> list[str]:
    """展平指令树的指令名 (只取名, 给模型认功能用)"""
    names: list[str] = []
    for node in nodes:
        if node.is_group:
            names.extend(_command_names(node.children, parent_admin))
            continue
        label = f"{node.name}{node.params or ''}"
        if parent_admin or node.tag == "admin":
            label += "(管理员)"
        names.append(label)
    return names


def _command_lines(nodes: list[RenderNode], parent_admin: bool = False) -> list[str]:
    """指令名 + 描述的可读行 (给模型的详情文本用)"""
    lines: list[str] = []
    for node in nodes:
        if node.is_group:
            lines.append(f"[指令组] {node.name}")
            lines.extend(_command_lines(node.children, parent_admin))
            continue
        admin = parent_admin or node.tag == "admin"
        label = f"{node.name}{node.params or ''}"
        if admin:
            label += "(管理员)"
        if node.desc:
            label += f" — {_clip(node.desc, 40)}"
        lines.append(label)
    return lines


def _command_stats(plugin: PluginMetadata) -> tuple[int, list[str]]:
    """(指令总数, 前若干条指令名) —— 搜索结果的紧凑行用它"""
    names = _command_names(plugin.nodes)
    return len(names), names


def render_search_text(
    plugins: list[PluginMetadata],
    keyword: str,
    *,
    total: int | None = None,
    scope_label: str = "插件",
) -> str:
    """搜索结果文本: 供 LLM 工具转述给用户

    带全局编号 (模型可据此再调 detail), 指令只列前几条并说明还有多少。
    """
    if not plugins:
        return f"没有找到与「{keyword}」相关的{scope_label}。" if keyword else ""

    lines: list[str] = []
    shown = 0
    total_cmds = 0
    for plugin in plugins:
        count, names = _command_stats(plugin)
        total_cmds += count
        if shown >= InternalCFG.LLM_RESULT_MAX_PLUGINS:
            continue
        shown += 1
        head = f"#{plugin.order} {plugin.display_name or plugin.name}"
        if plugin.name != (plugin.display_name or ""):
            head += f"（{plugin.name}）"
        if plugin.desc:
            head += f" — {_clip(plugin.desc, 50)}"
        lines.append(head)
        if names:
            listed = names[: InternalCFG.LLM_RESULT_MAX_COMMANDS]
            more = count - len(listed)
            cmd_line = "  指令: " + "、".join(listed)
            if more > 0:
                cmd_line += f" …等共 {count} 条"
            lines.append(cmd_line)

    hidden = len(plugins) - shown
    header = f"「{keyword}」命中 {len(plugins)} 个{scope_label}"
    if hidden > 0:
        header += f"（只列出前 {shown} 个，其余 {hidden} 个未展示）"
    header += f"，共 {total_cmds} 条指令。"
    body = "\n".join(lines)
    text = f"{header}\n{body}"
    return _clip_multiline(text, InternalCFG.LLM_RESULT_MAX_CHARS)


def render_detail_text(plugin: PluginMetadata, summary: str | None = None) -> str:
    """插件详情文本: 作者/版本/分类/简介/指令/事件监听"""
    lines = [f"插件: {plugin.display_name or plugin.name}（{plugin.name}）"]
    if plugin.version:
        lines.append(f"版本: {plugin.version}")
    if plugin.author:
        lines.append(f"作者: {plugin.author}")
    if plugin.category:
        lines.append(f"分类: {plugin.category}")
    if plugin.disabled:
        lines.append("状态: 已在 AstrBot 中禁用")
    if summary:
        lines.append(f"一句话说明: {summary}")
    if plugin.desc:
        lines.append(f"简介: {_clip(plugin.desc, 200)}")

    command_lines = _command_lines(plugin.nodes)
    if command_lines:
        lines.append("指令:")
        lines.extend(
            f"- {line}" for line in command_lines[: InternalCFG.LLM_RESULT_MAX_COMMANDS]
        )
        more = len(command_lines) - InternalCFG.LLM_RESULT_MAX_COMMANDS
        if more > 0:
            lines.append(f"- …还有 {more} 条未列出")
    else:
        lines.append("指令: 无（可能是纯后台插件）")

    if plugin.event_nodes:
        listeners = [
            f"{node.name}{f'（{_clip(node.desc, 30)}）' if node.desc else ''}"
            for node in plugin.event_nodes[:10]
        ]
        lines.append("事件监听: " + "、".join(listeners))

    return _clip_multiline("\n".join(lines), InternalCFG.LLM_RESULT_MAX_CHARS)


def render_panel_text(mode: str, images: int) -> str:
    """面板图发送结果的一句话 (进模型上下文)"""
    if images <= 0:
        return "面板图渲染失败，没有生成任何图片。"
    return f"已把{mode}发到当前会话（共 {images} 张图）。"


def _clip_multiline(text: str, limit: int) -> str:
    """整体超长时截断并明确告知模型「还有内容没给出」"""
    if len(text) <= limit:
        return text
    return text[: limit - 12].rstrip() + "\n…（已截断）"


def parse_json_names(text: str) -> list[str]:
    """兼容模型返回 JSON 数组的情况 (如 `["a", "b"]`)"""
    raw = (text or "").strip()
    if not raw.startswith("["):
        return []
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        return []
    if not isinstance(data, list):
        return []
    return [str(item).strip() for item in data if str(item).strip()]
