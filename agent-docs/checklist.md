# 最终检查清单

> 本文件是 [`../AGENTS.md`](../AGENTS.md) 的细则页：三档检查清单——每次改动完成时、提交前、按需（改动涉及该区域时）。
> 不在自动注入范围内，需要时用 `read` 打开。

---

## 每次改动完成时（写完代码就查）

- [ ] 架构：所选风格（单文件 / 分层多文件）与既有代码一致，新文件放对目录（见 [`structure.md`](structure.md)）
- [ ] 注释：只写 non-obvious reason，无残留中间状态、无被注释掉的旧代码（见 [`code.md`](code.md)）
- [ ] 日志：来源只有 `astrbot.api` 的 logger（无 `import logging` / `logging.getLogger` / 第三方日志库），带 `[{PLUGIN_NAME}]` 前缀，异常分类记录，无空 catch；存量文件同样算——跑 `tools/sync-check.sh <项目路径>` 的「代码」栏须为 ✅
- [ ] README：涉及用户可见变更时已同步，且面向用户书写
- [ ] 配置：新增配置项已按扁平 `{key: {...}}` 写进 `_conf_schema.json` 并同步代码读写
- [ ] 持久化：用户数据写在插件数据目录（`StarTools.get_data_dir()`），没有写进插件自身目录（更新/重装会覆盖）
- [ ] 验证：`python -c "import main"` 无语法错误（或 ruff 格式通过）；项目已有测试则跑到全绿，**本次未新增测试**（除非用户要求）

## 提交前（只在 commit 前查一次，不提交就不用过）

- [ ] CHANGELOG：`[Unreleased]` 已同步且**只写相对上一版的变化**，同一变化合并为一条，保留他人既有记录
- [ ] CHANGELOG 内容合规（不是格式合规）：逐条过 [`changelog.md`](changelog.md) 的「30 秒自检」——反引号遮住后句子仍成立、无类/函数/文件路径/源码后缀/缓存并发/日志埋点/重构依赖等实现细节、读者能据此决定要不要升级；纯内部改动已删除
- [ ] 提交信息：Conventional Commits + 内容标准——type 按「使用者得到什么」选、scope 一个模块词或无、subject ≤ 28 汉字只讲一件事、正文只在 diff 看不出来时才写、空话已删（见 [`commit.md`](commit.md)）
- [ ] 提交粒度：一个提交只做一件事，文档与代码同提交，无半成品 / 中间态
- [ ] 提交前展示：已给出文件清单、`git diff --stat`、2–3 个候选标题，并取得本轮明确确认
- [ ] 推送：未在本轮取得 push 授权不得推送，commit 后即停手汇报

## 按需检查（只在改动涉及该区域时）

- [ ] 改了 `views/` → 通信只走 bridge、脚本外部 `type="module"`、bridge 有兜底报错、未用 `localStorage`/`target="_blank"`、上传限了大小、显示名已钉住（metadata `views.title` 或 i18n，别回落成目录名）（细则见 [`views.md`](views.md)）
- [ ] 改了 `metadata.yaml` → `category` 是推荐分类 ID、`tags` 全量且一标签一概念、`repo` 合规；用了新版能力已写 `astrbot_version` 下限；README 头部只列重点（细则见 [`metadata.md`](metadata.md)）
- [ ] 发版 → 只改 `metadata.yaml` 的 `version`（与 CHANGELOG 版本段、tag 一致），并同步 `@register`、README 徽章、i18n
- [ ] 新建项目 → 未自行创建 `LICENSE`、README 无许可证章节
- [ ] 改了 README → 头部首行 `<img src="logo.png" alt="插件名" width="160" />`（中英两版都有、`alt` 已填）；配置 > 4 项时按类别分组、单类 ≥ 4 项折叠；未写分步安装
- [ ] 改了 CHANGELOG 折叠 → `[Unreleased]` 与最近 5 段展开，第 6 段起各自 `<details>`，每个 `<summary>` 是「版本号 (日期) — 一句话重点」（不只有日期、不罗列全部条目），带 `⚠️ 破坏性变更` 的永不折叠（细则见 [`changelog-format.md`](changelog-format.md)）
- [ ] 首次进入项目 → 项目特定内容已回填，无残留占位

> **本项目回填**：发版只改 `metadata.yaml` 的 `version` + `CHANGELOG.md`（无 `@register`、无 README 徽章，README 中文单语）；另有渲染相关三条见 [`../AGENTS.md`](../AGENTS.md) 第 9 节。
