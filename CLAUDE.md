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
| `requirements/` | 需求文档输入（.md + 图片），位于 `<version>/`；根目录另有整合自 generate-test-cases 的历史需求存档（只读参考，不入库） |
| `test-docs/` | XMind 交付物归档，位于项目根 `test-docs/<年份>/<两位数月份>/`（按生成日期）；历史交付物已按此结构归档，旧 `<version>/test-docs/` 只读参考 |
| `docs/tmp/` | 中间 JSON 文件（自动生成），位于 `<version>/` |

## Key Facts

### 生成能力
- **无额外依赖**：`generate_xmind.py`、`xmind_to_ms.py` 使用标准库。`generate_excel.py` 需要 `openpyxl`。
- 基线增量工作流：读取需求 → 确认拉取项目全量用例基线（Phase 1.5）→ 解析+对比分类（新增/修改/复用，需求明确删功能时反向识别废弃用例）→ 质量门禁 → 生成 JSON + XMind → 解析 XMind 为 MS 格式 → 新增 add/修改 update 回写 → 创建版本同名需求并关联本次增量用例（Phase 5.7）→ 废弃用例经用户确认后 delete（Phase 5.8）
- 4 种测试设计方法：EP（等价类）、BVA（边界值）、ST（场景法）、EG（错误推测）
- 检查点引擎（`references/CHECKPOINT-ENGINE.md`）：事实与猜测分离、按用户目标链路排风险拆 A/B/C 批次（映射 P1/P2/P3）、C01-C14 覆盖查漏；注意与 requirement-test-design Skill 的 C01-C14 编号不同，不可混用
- 时间戳格式：14 位 `YYYYmmddHHMMSS`

### 交付约定（整合自 generate-test-cases）
- 默认直出 XMind，不生成中间五要素表格/"测试设计.md"；五表仅用户显式要求时输出
- 交付物命名：基础名（项目简称+版本号+优化主题）+后缀，无空格无括号；XMind 根节点名=文件名
- 模块 1:1 映射需求文档章节标题（惯例≤4层），禁用"列表/新增/详情"等通用分类；易单来项目以任务信息表 CSV「缺陷分类」列兜底校验
- 文本风格：标题简洁直白不带"功能测试：验证"前缀；pc 保留 1、2、3 编号；步骤祈使句不加编号；预期可观察、保留精确数值，多预期用字符串数组→同一操作下并列预期子节点（`generate_xmind.py` 已支持，`xmind_to_ms.py`/`convert_format.py` 解析时换行合并）
- 技术追溯内容（需求§/SC-xxx/[待确认]等）仅存 JSON「追溯依据」字段，不渲染任何 XMind 节点；纯交付用 `--no-tags` 不渲染 tag，备注留空不产生 rc
- 用例结构化四大原则：层级严格映射/相似用例整合/连贯步骤合并/标签1:1绑定（见 SKILL.md）

### Mega 集成
- **依赖**：`python3`、`openssl`、`curl`
- 认证：AES-128-CBC 请求签名（`MEGA_ACCESS_KEY` + `MEGA_SECRET_KEY`），SecretKey 不传输
- 脚本通过 `SCRIPT_DIR.parent` 定位 `.env`，无需硬编码路径
- 上传缓存：`.upload_cache.json` 跟踪已导入文件（按版本目录隔离）
- 优先级映射：P1→P0, P2→P1, P3→P2, P4→P3（Mega 使用 P0-P3）
- 用例标题不含编号前缀；优先级通过 `customFields` 上传，等级字段 fieldId 由 `resolve_level_field` 从 `/functional/case/default/template/field/{projectId}` 动态解析（不同项目模板字段 ID 不同，硬编码会导致等级被平台丢弃、列表里不显示），导入后抽样回读 `functionalPriority` 校验
- 需求（迭代）管理：`ms.py demand list/get/create`、`demand-detail list`；`/case/demand/add` 创建需求并通过 `selectIds` 关联用例，传参结构见 `references/ms-api.md` 第 9 节（不做名称查重）；需求只关联本次上传的增量用例（新增+修改，`--case-ids-file`/`--case-ids`），最新全量用例在平台用例列表查看
- 用例ID获取：`/functional/case/add` 上传成功响应的 `$.data.id`，`ms_case_import.py` 上传后自动写入 `*_case_ids.json`
- 基线拉取：`ms_case_pull.py` 分页 `/functional/case/page` + 逐条 `/functional/case/detail/{id}`，归一化后写 `.memory/case-baseline.json`（按 projectId 刷新）
- 增量回写：`ms_case_import.py` 按 `caseId` 路由——空→`/functional/case/add`；非空→先 detail 合并保留其它字段再 `/functional/case/update`（路径可用 `MEGA_FUNCTIONAL_CASE_UPDATE_PATH` 覆盖，`--probe-update` 验证，失败回退 `*_pending_updates.json`）
- 废弃删除：`ms_case_delete.py` 默认 dry-run（逐条回读 detail 核对），用户确认后 `--yes` 才调 `/functional/case/delete/{id}`（`MEGA_FUNCTIONAL_CASE_DELETE_PATH`/`MEGA_FUNCTIONAL_CASE_DELETE_METHOD` 可覆盖）；遇失败即熔断转 `*_pending_deletes.json`，成功后同步 `.memory/case-baseline.json`；删除候选不进 JSON/XMind 管线，单独走 `deprecated_cases_*.json` 清单
- 变更类型贯穿管线：JSON `变更类型`/`平台用例ID` → XMind `id:` 节点 → MS `caseId`/`changeType`（`case_fields.py` 统一处理 `id:` 前缀）
- 项目知识库：`knowledge_build.py` 结构聚合基线+各版本 requirements → `.memory/knowledge/aggregate.json` + 索引骨架；AI 按 `references/KNOWLEDGE-BASE.md` 蒸馏模块卡片，用户确认后 `--mark-distilled`；Phase 2 仅加载 distilled 卡片，基线更新后旧卡标 stale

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
| `ms_case_pull.py` | 拉取项目全量功能用例做基线（分页+详情），写 `baseline_*.json` 与 `.memory/case-baseline.json` |
| `ms_case_import.py` | 用例导入到 Mega，按 `caseId` 路由新增 add/修改 update（修改先 detail 合并保留字段），等级字段动态解析 + 上传后等级校验，记录用例ID到 `*_case_ids.json`；`--dump-fields`/`--dump-tree`/`--plan`/`--probe-update` 诊断 |
| `ms_case_delete.py` | 删除废弃用例（需求删功能后）：默认 dry-run 核对，`--yes` 才执行；遇失败即熔断，结果写 `*_delete_report.json`，成功后同步基线 |
| `knowledge_build.py` | 知识库结构聚合（基线按模块分组+需求来源清单）→ aggregate.json/索引；`--mark-distilled` 标记确认后的卡片；`--show` 索引概要 |
| `ms_demand_create.py` | 创建需求（迭代）并关联本次增量用例（`--case-ids-file` / `--case-ids`） |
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
