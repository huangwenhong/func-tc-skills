# CLAUDE.md

This file provides guidance for AI coding assistants when working with this repository.

## Repository Overview

This is a unified test management skill for AI-driven test case generation and Mega platform integration.

| Component | Purpose |
|---|---|
| `SKILL.md` | 统一 Skill 定义，包含完整工作流程（生成 + 上传 + 查询） |
| `scripts/` | 所有工具脚本（生成、上传、查询、转换） |
| `references/` | 规范文档（测试设计方法、业务规则、学习规则等） |
| `.memory/` | 持久化记忆（术语库、生成历史、用户偏好），位于项目根目录 |
| `requirements/` | 需求文档输入（.md + 图片），位于 `<version>/` |
| `test-docs/` | XMind 用例输出，位于 `<version>/` |
| `docs/tmp/` | 中间 JSON 文件（自动生成），位于 `<version>/` |

## Key Facts

### 生成能力
- **无额外依赖**：`generate_xmind.py`、`xmind_to_ms.py` 使用标准库。`generate_excel.py` 需要 `openpyxl`。
- 6 阶段工作流：读取需求 → 解析 → 质量门禁 → 歧义处理 → 生成 JSON + XMind → 解析 XMind 为 MS 格式并上传
- 4 种测试设计方法：EP（等价类）、BVA（边界值）、ST（场景法）、EG（错误推测）
- 时间戳格式：14 位 `YYYYmmddHHMMSS`

### Mega 集成
- **依赖**：`python3`、`openssl`、`curl`
- 认证：AES-128-CBC 请求签名（`MEGA_ACCESS_KEY` + `MEGA_SECRET_KEY`），SecretKey 不传输
- 脚本通过 `SCRIPT_DIR.parent` 定位 `.env`，无需硬编码路径
- 上传缓存：`.upload_cache.json` 跟踪已导入文件（按版本目录隔离）
- 优先级映射：P1→P0, P2→P1, P3→P2, P4→P3（Mega 使用 P0-P3）
- 用例标题不含编号前缀；优先级通过 `customFields` 上传，等级字段 fieldId 由 `resolve_level_field` 从 `/functional/case/default/template/field/{projectId}` 动态解析（不同项目模板字段 ID 不同，硬编码会导致等级被平台丢弃、列表里不显示），导入后抽样回读 `functionalPriority` 校验
- 需求（迭代）管理：`ms.py demand list/get/create`、`demand-detail list`；`/case/demand/add` 创建需求并通过 `selectIds` 关联用例，传参结构见 `references/ms-api.md` 第 9 节（不做名称查重）
- 用例ID获取：`/functional/case/add` 上传成功响应的 `$.data.id`，`ms_case_import.py` 上传后自动写入 `*_case_ids.json`

### 脚本清单

| 脚本 | 用途 |
|------|------|
| `generate_xmind.py` | JSON → XMind |
| `generate_excel.py` | JSON → Excel + 追溯表 |
| `xmind_to_md.py` | XMind 需求 → Markdown |
| `xmind_to_ms.py` | XMind 用例文档 → Mega 导入格式（上传前以 XMind 为准） |
| `memory_manager.py` | `.memory/` CRUD |
| `convert_format.py` | 生成 JSON → Mega 导入格式（不经 XMind 的备选路径） |
| `ms.py` | Mega CLI（纯 Python），含 demand 资源 |
| `ms.sh` | Mega CLI（Shell），含 demand 资源 |
| `ms_case_import.py` | 用例导入到 Mega，等级字段动态解析 + 上传后等级校验，成功后记录用例ID到 `*_case_ids.json`；`--dump-fields`/`--dump-tree`/`--plan` 只读诊断 |
| `ms_demand_create.py` | 创建需求（迭代）并关联用例 |
| `ms_auto_upload.py` | 自动定位最新用例 + 去重缓存（多版本，缓存按版本隔离） |
| `ms_batch.py` | 批量写入 |
| `ms_generate.py` | AI 草稿生成 |
| `ms_review_summary.py` | 评审摘要 |
| `ms_case_report.py` | 用例报告（JSON） |
| `ms_case_report_md.py` | 用例报告（Markdown） |
| `cleanup_duplicates.py` | 清理 Mega 中的重复用例 |

## Working with this skill

Start by reading `SKILL.md` — it contains the complete workflow definition.

For reference documents, see `references/` directory for test design methods, parsing rules, and learning rules.
