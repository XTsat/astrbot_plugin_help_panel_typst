"""大模型调用层 (插件是调用方)

只做四件事: 取 Provider、发一次 text_chat、按内容哈希缓存、失败记日志。
「怎么问」写在 core/llm_text.py, 「问完干什么」写在 main.py —— 本模块不碰业务。

会话隔离: 这里的问答一律 `contexts=[]` 且不传 `session_id`, 绝不把插件内部
问答写进用户聊天历史。
"""

import asyncio
import json
import time
from pathlib import Path

from astrbot.api import logger
from astrbot.api.star import Context

from ..domain import DefaultCFG, InternalCFG, TypstPluginConfig
from ..utils import calculate_hash


class LLMService:
    """Provider 解析 + 单次问答 + 内容哈希缓存"""

    def __init__(self, context: Context, config: TypstPluginConfig) -> None:
        self.context = context
        self.cfg = config
        # 缓存键 → (过期时间戳, 模型输出)。只存成功结论, 失败不进缓存
        self._cache: dict[str, tuple[float, str]] = {}

    @property
    def enabled(self) -> bool:
        return bool(self.cfg.llm.enabled)

    # ---- Provider ----

    async def _using_provider(self, umo: str | None) -> object | None:
        """当前会话的对话模型: 异步优先, 同步回退 (旧版只有同步入口)"""
        getter = getattr(self.context, "get_using_provider_async", None)
        if callable(getter):
            try:
                return await (getter(umo=umo) if umo else getter())
            except Exception as e:
                logger.error(f"[HelpTypst] 获取对话模型失败: {e}")
                return None
        sync_getter = getattr(self.context, "get_using_provider", None)
        if callable(sync_getter):
            try:
                return sync_getter(umo) if umo else sync_getter()
            except Exception as e:
                logger.error(f"[HelpTypst] 获取对话模型失败: {e}")
        return None

    async def _resolve_provider(self, umo: str | None) -> object | None:
        """按配置指定的 provider_id 取模型; 留空或找不到时回落到会话模型"""
        provider_id = self.cfg.llm.provider_id
        if provider_id:
            lister = getattr(self.context, "get_all_providers", None)
            try:
                providers = lister() if callable(lister) else []
            except Exception as e:
                logger.warning(f"[HelpTypst] 读取模型列表失败, 改用会话模型: {e}")
                providers = []
            for provider in providers or []:
                conf = getattr(provider, "provider_config", None) or {}
                if str(conf.get("id", "")) == provider_id:
                    return provider
            logger.warning(
                f"[HelpTypst] 找不到配置的模型 {provider_id}, 改用当前对话模型"
            )
        return await self._using_provider(umo)

    # ---- 问答 ----

    async def complete(
        self,
        prompt: str,
        *,
        system_prompt: str = "",
        umo: str | None = None,
        timeout: float | None = None,
    ) -> str | None:
        """发一次问答, 失败返回 None (调用方必须显式处理, 不许当成功)

        timeout 为 None 时用配置里的 llm.timeout; 图片等参数一律不传,
        纯文本问答不需要多模态能力。
        """
        if not self.enabled:
            return None

        cache_key = calculate_hash(f"{system_prompt}\x00{prompt}")
        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached

        provider = await self._resolve_provider(umo)
        if provider is None:
            logger.warning("[HelpTypst] 没有可用的对话模型, 已跳过模型问答")
            return None

        chat = getattr(provider, "text_chat", None)
        if not callable(chat):
            logger.error("[HelpTypst] 当前模型不支持文本问答 (缺少 text_chat)")
            return None

        wait = self.cfg.llm.timeout if timeout is None else timeout
        try:
            response = await asyncio.wait_for(
                chat(prompt=prompt, system_prompt=system_prompt, contexts=[]),
                timeout=max(1.0, float(wait)),
            )
        except asyncio.TimeoutError:
            logger.error(f"[HelpTypst] 模型问答超时 ({wait:.0f}s), 已降级")
            return None
        except Exception as e:
            # 不静默: 取不到模型 / 不支持 / 网络错误都要留下痕迹
            logger.error(f"[HelpTypst] 模型问答失败: {e}")
            return None

        text = str(getattr(response, "completion_text", "") or "").strip()
        if not text:
            logger.error("[HelpTypst] 模型返回空内容, 已降级")
            return None

        logger.debug(
            f"[HelpTypst] 模型问答完成: {len(text)} 字, "
            f"输出片段: {text[: InternalCFG.LLM_LOG_TEXT_LIMIT]}"
        )
        self._cache_put(cache_key, text)
        return text

    # ---- 缓存 ----

    def _cache_get(self, key: str) -> str | None:
        item = self._cache.get(key)
        if item is None:
            return None
        expire_at, text = item
        if expire_at < time.monotonic():
            self._cache.pop(key, None)
            return None
        return text

    def _cache_put(self, key: str, text: str) -> None:
        # 上限兜底: 长期运行时按插入顺序淘汰最早的一条
        if len(self._cache) >= InternalCFG.LLM_CACHE_MAX_ENTRIES:
            oldest = next(iter(self._cache), None)
            if oldest is not None:
                self._cache.pop(oldest, None)
        self._cache[key] = (time.monotonic() + InternalCFG.LLM_CACHE_TTL, text)


class SummaryStore:
    """插件一句话摘要的落盘缓存

    模型生成的摘要按「插件名 + 内容指纹」存进数据目录, 插件没变就直接复用:
    详情页每次出图都调一次模型既慢又费钱, 而摘要本身就是不常变的内容。
    文件写成 `{版本: 1, items: {插件名: {hash, text}}}`, 与其它缓存文件同目录。
    """

    NAME_FILE = "llm_summary.json"
    VERSION = 1

    def __init__(self, data_dir: Path) -> None:
        self.path = data_dir / self.NAME_FILE
        self._items: dict[str, dict[str, str]] = {}
        self._loaded = False
        self._lock = asyncio.Lock()

    def get(self, name: str, content_hash: str) -> str | None:
        """命中返回摘要; 内容指纹变了视为未命中 (插件升级后要重新生成)"""
        self._load()
        item = self._items.get(name)
        if not item or item.get("hash") != content_hash:
            return None
        return item.get("text") or None

    async def put(self, name: str, content_hash: str, text: str) -> None:
        async with self._lock:
            self._load()
            self._items[name] = {"hash": content_hash, "text": text}
            await asyncio.to_thread(self._dump)

    def _load(self) -> None:
        if self._loaded:
            return
        self._loaded = True
        try:
            if not self.path.exists():
                return
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            items = raw.get("items") if isinstance(raw, dict) else None
            if isinstance(items, dict):
                self._items = {
                    str(k): {str(k2): str(v2) for k2, v2 in v.items()}
                    for k, v in items.items()
                    if isinstance(v, dict)
                }
        except Exception as e:
            # 缓存坏了只影响「有没有摘要」, 重新生成即可, 不能让详情页失败
            logger.warning(f"[HelpTypst] 读取摘要缓存失败: {e}")
            self._items = {}

    def _dump(self) -> None:
        payload = {"version": self.VERSION, "items": self._items}
        tmp = self.path.with_name(f"{self.path.name}.tmp")
        try:
            tmp.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            tmp.replace(self.path)
        except OSError as e:
            logger.warning(f"[HelpTypst] 写入摘要缓存失败: {e}")
            tmp.unlink(missing_ok=True)


def summarize_timeout(total: float) -> float:
    """摘要比工具问答更可有可无: 上限压到 12s, 不让详情页干等太久"""
    return min(float(total), DefaultCFG.MAX_LLM_TIMEOUT, 12.0)
