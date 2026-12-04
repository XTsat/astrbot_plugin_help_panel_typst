"""大模型相关的业务流程 (搜索 / 详情 / 候选兜底 / 摘要)

main.py 里的 LLM 工具与「查不到时让模型挑」都走这里, 保证两条入口用的是
同一份取数与同一套文案; 这里只依赖 core / utils / domain, 不反向依赖入口。
"""

import asyncio

from astrbot.api import logger

from ..domain import InternalCFG, PluginMetadata, RenderNode, TypstPluginConfig
from ..utils import calculate_hash
from .analyzer import BaseAnalyzer
from .llm import LLMService, SummaryStore, summarize_timeout
from .llm_text import (
    build_catalog,
    choose_plugins_prompt,
    parse_choice,
    parse_json_names,
    render_detail_text,
    render_search_text,
    sanitize_summary,
    summary_prompt,
)


class HelpAssistant:
    """把分析器取到的结构化数据翻译成模型可用的文本"""

    def __init__(
        self,
        *,
        cfg: TypstPluginConfig,
        llm: LLMService,
        summaries: SummaryStore,
        analyzers: dict[str, BaseAnalyzer],
    ) -> None:
        self.cfg = cfg
        self.llm = llm
        self.summaries = summaries
        self.analyzers = analyzers

    # ---- 搜索 ----

    async def search(self, keyword: str, scope: str = "command") -> str:
        """按关键词搜索指定视角的面板

        scope: command(指令) / event(事件) / filter(过滤器); 未知取值按指令处理。
        搜不到时 (且开启自然语言兜底) 让模型从插件目录里挑候选, 再回一张结果文本。
        """
        analyzer = self._analyzer(scope)
        plugins = await asyncio.to_thread(analyzer.get_plugins, keyword)
        if plugins:
            return render_search_text(plugins, keyword, scope_label=self._label(scope))

        if not self._nl_available():
            return render_search_text([], keyword, scope_label=self._label(scope))

        candidates = await self.pick_plugins(keyword)
        if not candidates:
            return render_search_text([], keyword, scope_label=self._label(scope))
        return render_search_text(
            candidates,
            keyword,
            scope_label=self._label(scope) + "（按语义匹配的候选）",
        )

    # ---- 详情 ----

    async def detail(self, target: str) -> str:
        """按插件名 / 编号取详情文本

        名字查不到时走自然语言兜底: 用户说「那个发图的插件」也能落到具体插件上。
        """
        text = (target or "").strip()
        if not text:
            return "请提供插件名或面板编号。"

        analyzer = self._analyzer("command")
        if text.isdigit():
            found = await asyncio.to_thread(analyzer.get_plugin_by_order, int(text))
        else:
            found = await asyncio.to_thread(analyzer.get_plugin_by_name, text)
            if not found and self._nl_available():
                candidates = await self.pick_plugins(text)
                if len(candidates) == 1:
                    found = candidates

        if not found:
            return f"未找到插件「{text}」。可以先用 search 按关键词搜一下。"
        plugin = found[0]
        cached = self.summaries.get(plugin.name, self._plugin_hash(plugin))
        return render_detail_text(plugin, cached)

    # ---- 自然语言兜底 ----

    async def pick_plugins(self, question: str) -> list[PluginMetadata]:
        """让模型从已安装插件里挑候选 (失败返回空列表, 由调用方回落到原提示)"""
        text = (question or "").strip()
        if not text or not self._nl_available():
            return []

        analyzer = self._analyzer("command")
        plugins = await asyncio.to_thread(analyzer.get_plugins, None)
        if not plugins:
            return []

        catalog = build_catalog(plugins)
        if not catalog:
            return []

        answer = await self.llm.complete(
            choose_plugins_prompt(text, catalog),
            system_prompt=(
                "你是一个插件目录检索助手。只输出插件ID清单, 不解释、不寒暄。"
            ),
        )
        if answer is None:
            # 失败语义: 明确记一笔, 调用方据此回落到「未找到」而不是假装成功
            logger.warning("[HelpTypst] 自然语言兜底失败, 已回落到普通提示")
            return []

        by_name = {plugin.name: plugin for plugin in plugins}
        names = parse_choice(answer, set(by_name))
        if not names:
            # 模型偶尔返回 JSON 数组, 再试一次 (仍然只认清单里真实存在的名字)
            names = [n for n in parse_json_names(answer) if n in by_name]
        picked = [by_name[name] for name in names]
        if picked:
            names_text = "、".join(plugin.name for plugin in picked)
            logger.info(f"[HelpTypst] 自然语言兜底命中: {names_text}")
        return picked

    # ---- 摘要 ----

    async def summary(self, plugin: PluginMetadata) -> str | None:
        """插件一句话摘要: 命中缓存直接用, 未命中则请求一次模型并落盘

        失败返回 None (面板回落到插件原始描述), 不阻塞出图。
        """
        if not self.llm.enabled:
            return None
        # 作者已经写清楚简介时不花钱: 模型摘要通常不如原文准确
        if len(plugin.desc.strip()) >= InternalCFG.LLM_SUMMARY_MIN_DESC:
            return None

        content_hash = self._plugin_hash(plugin)
        cached = self.summaries.get(plugin.name, content_hash)
        if cached:
            return cached

        answer = await self.llm.complete(
            summary_prompt(plugin),
            system_prompt="你是一个插件说明撰写助手。只输出一句话, 不解释、不寒暄。",
            timeout=summarize_timeout(self.cfg.llm.timeout),
        )
        if answer is None:
            return None
        text = sanitize_summary(answer)
        if not text:
            return None
        await self.summaries.put(plugin.name, content_hash, text)
        return text

    # ---- 内部 ----

    def _nl_available(self) -> bool:
        return self.llm.enabled and self.cfg.llm.nl_fallback

    def _analyzer(self, scope: str) -> BaseAnalyzer:
        return self.analyzers.get(scope) or self.analyzers["command"]

    @staticmethod
    def _label(scope: str) -> str:
        return {
            "event": "事件监听",
            "filter": "过滤器",
        }.get(scope, "插件")

    @staticmethod
    def _plugin_hash(plugin: PluginMetadata) -> str:
        """摘要的失效依据: 名称/版本/描述/指令名变了就重新生成"""
        parts = [
            plugin.name,
            plugin.version,
            plugin.desc,
            ",".join(_flatten_node_names(plugin.nodes)),
        ]
        return calculate_hash("\n".join(parts))


def _flatten_node_names(nodes: list[RenderNode]) -> list[str]:
    """展平节点名 (含分组子节点), 只用于算摘要指纹"""
    names: list[str] = []
    for node in nodes or []:
        names.append(str(node.name))
        names.extend(_flatten_node_names(getattr(node, "children", None) or []))
    return names


def panel_mode_help() -> str:
    """面板图工具的参数说明 (与 InternalCFG.CACHE_FILES 的真实取值保持一致)"""
    names = "、".join(InternalCFG.CACHE_FILES.keys())
    return f"面板类型，可选：{names}"
