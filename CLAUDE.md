# CLAUDE.md

This file provides guidance for AI coding assistants when working with this repository.

## Repository Overview

This is a unified test management skill for AI-driven test case generation and Mega platform integration.

| Component | Purpose |
|---|---|
| `SKILL.md` | 统一 Skill 定义，包含完整工作流程（生成 + 上传 + 查询） |
| `scripts/` | 所有工具脚本（生成、上传、查询、转换） |
| `references/` | 规范文档（测试设计方法、业务规则、学习规则等） |
| `.memory/` | 持久化记忆（术语库、生成历史、用户偏好） |
| `requirements/` | 需求文档输入（.md + 图片） |
| `test-docs/` | XMind 用例输出 |
| `tmp/` | 中间 JSON 文件（自动生成） |

## Key Facts

### 生成能力
- **无额外依赖**：`generate_xmind.py` 使用标准库。`generate_excel.py` 需要 `openpyxl`。
- 6 阶段工作流：读取需求 → 解析 → 质量门禁 → 歧义处理 → 生成 JSON + XMind → 上传
- 4 种测试设计方法：EP（等价类）、BVA（边界值）、ST（场景法）、EG（错误推测）
- 时间戳格式：14 位 `YYYYmmddHHMMSS`

### Mega 集成
- **依赖**：`python3`、`openssl`、`curl`
- 认证：AES-128-CBC 请求签名（`MEGA_ACCESS_KEY` + `MEGA_SECRET_KEY`），SecretKey 不传输
- 脚本通过 `SCRIPT_DIR.parent` 定位 `.env`，无需硬编码路径
- 上传缓存：`.upload_cache.json` 跟踪已导入文件
- 优先级映射：P1→P0, P2→P1, P3→P2, P4→P3（Mega 使用 P0-P3）
- 用例标题不含编号前缀，优先级通过 `customFields` 上传

### 脚本清单

| 脚本 | 用途 |
|------|------|
| `generate_xmind.py` | JSON → XMind |
| `generate_excel.py` | JSON → Excel + 追溯表 |
| `xmind_to_md.py` | XMind 需求 → Markdown |
| `memory_manager.py` | `.memory/` CRUD |
| `convert_format.py` | 生成格式 → Mega 导入格式 |
| `ms.py` | Mega CLI（纯 Python） |
| `ms.sh` | Mega CLI（Shell） |
| `ms_case_import.py` | 用例导入到 Mega |
| `ms_auto_upload.py` | 自动定位最新用例 + 去重缓存 |
| `ms_batch.py` | 批量写入 |
| `ms_generate.py` | AI 草稿生成 |
| `ms_review_summary.py` | 评审摘要 |
| `ms_case_report.py` | 用例报告（JSON） |
| `ms_case_report_md.py` | 用例报告（Markdown） |
| `cleanup_duplicates.py` | 清理 Mega 中的重复用例 |

## Working with this skill

Start by reading `SKILL.md` — it contains the complete workflow definition.

For reference documents, see `references/` directory for test design methods, parsing rules, and learning rules.
