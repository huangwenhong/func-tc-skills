# 端到端测试管理平台

先拉取项目全量用例做基线，再对比需求点增量生成“新增/修改”测试用例，自动回写 Mega 测试平台；需求删除功能时识别废弃用例，用户确认后删除。

## 核心能力

- **基线增量**：先拉取项目全量用例做基线，对比需求点只生成“新增/修改”，沉淀项目经验；需求删功能时识别废弃用例（整条废弃→确认后删除，部分步骤废弃→修改）
- **深度解析**：4 种测试设计方法（EP/BVA/ST/EG）系统性覆盖需求
- **质量内建**：覆盖率验证 + 优先级分布检查 + 自检门禁
- **自主学习**：持久化记忆，越用越准
- **知识沉淀**：需求点 + 全量用例蒸馏为模块知识卡片，用户确认后供生成复用
- **检查点引擎**：事实与猜测分离、按用户目标链路排风险拆 A/B/C 批次、C01-C14 覆盖方向查漏
- **平台集成**：自动上传用例到 Mega，支持查询/评审/缺陷关联
- **图片识别**：支持 UI 设计稿、原型图、流程图等图片需求

> **整合说明**：本仓库已整合 generate-test-cases Skill——保留其检查点引擎、用例结构化四大原则、交付物命名规范与 XMind 直出交付约定（详见 SKILL.md），并迁入历史 `.memory/`、`requirements/`、`test-docs/` 资产与 `tmp/cases_*.json` 用例源数据；需求输入与中间产物仍按版本目录隔离，XMind 交付物统一归档到根目录 `test-docs/<年份>/<两位数月份>/`。**generate-test-cases(1) 已彻底废弃，本仓库为用例生成/维护/校验的唯一工作目录。**

---

## 快速开始

### 第零步：初始化项目目录

```
初始化
```

工具会在当前项目根目录下创建：

| 创建内容 | 用途 |
|---------|------|
| `.memory/` | 项目经验（跨版本共享） |
| `.env` | Mega API 配置（基于 .env.example 生成，需填写实际值） |

初始化完成后，编辑 `.env` 填写 Mega 连接信息即可。

### 第一步：触发生成

```
生成测试用例
```

工具会询问版本号（如 `v2.3.6`），然后自动创建版本目录：

```
v2.3.6/
├── requirements/     ← 将需求文档和图片放入这里
└── docs/tmp/         ← 中间文件 + 临时文件
```

XMind 交付物输出到项目根 `test-docs/<年份>/<两位数月份>/`（按生成日期，如 `test-docs/2026/12/`）。

将需求内容写入 `<version>/requirements/` 目录（支持多个 `.md` 文件 + 图片）：

```
requirements/
├── requirement.md        ← 文字需求
├── login-ui.png          ← UI 设计稿（可选）
└── flow-chart.jpg        ← 流程图（可选）
```

支持图片格式：`.png` / `.jpg` / `.jpeg` / `.gif` / `.webp` / `.bmp` / `.svg`

### 第二步：确认并生成

工具会按以下流程执行：

| 阶段 | 行为 | 是否需要操作 |
|------|------|-------------|
| 读取需求 | 扫描 requirements/ 下所有文件 | 自动 |
| 拉取基线 | 确认项目后拉取全量用例做对比基线 | 确认拉取/仅相关模块/跳过 |
| 解析需求 | 识别模块、需求、规则，对比基线分类新增/修改/复用；需求明确删功能时识别废弃用例 | 确认摘要 |
| 质量预审 | 检查覆盖率和优先级分布 | 有问题时询问 |
| 生成文档 | 输出 JSON + XMind（仅新增/修改增量） | 自动 |
| 上传确认 | 展示目标项目，提醒上传去向后询问 | 确认/更换项目/跳过 |
| 需求关联 | 上传后询问是否创建版本同名需求并关联本次增量用例 | 选择是/否 |
| 废弃删除 | 有废弃候选时逐条展示（标题+caseId+需求依据），确认后才删除 | 全部删/部分删/保留 |

### 第三步：获取结果

- **XMind 文件**：`test-docs/<年份>/<两位数月份>/<交付物命名>.xmind`（基础名+测试用例，根节点名=文件名；纯交付加 `--no-tags`）
- **JSON 文件**：`<version>/docs/tmp/cases_<时间戳>.json`

### 第四步：上传到 Mega

生成完成后会询问是否上传，也可以在之后手动触发：

```
上传用例到测试平台
```

---

## 目录结构

本工具可作为全局 skill 服务多个项目，目录分三层：

- **Skill 目录**（逻辑，全局共享）：`SKILL.md`、`scripts/`、`references/`
- **项目根目录**（跨版本共享）：`.memory/`、`.env`、`test-docs/`（交付物归档，按年份/月份）
- **版本目录**（按版本隔离）：`<version>/requirements/`、`<version>/docs/tmp/`、`<version>/.upload_cache.json`

即：项目经验、API 配置与交付物归档跨版本共享，每个版本的需求、中间文件独立存放。

完整结构示例：

```
项目根目录/
├── .env                   ← Mega API 配置
├── .memory/               ← 项目经验（跨版本共享）
├── test-docs/             ← 交付物归档（按年份/月份）
│   └── 2026/12/           ← <年份>/<两位数月份>
├── v2.3.6/                ← 版本目录
│   ├── requirements/      ← 需求文档 + 图片
│   ├── docs/tmp/          ← 中间文件 + 格式转换临时文件
│   └── .upload_cache.json ← 上传缓存
└── v2.4.0/                ← 另一个版本
    ├── requirements/
    └── ...
```

Skill 安装目录（只读，全局共享）：

```
skill目录/
├── SKILL.md               ← Skill 定义
├── .env.example           ← API 配置模板
├── scripts/               ← 工具脚本
│   ├── generate_xmind.py      # JSON → XMind
│   ├── generate_excel.py      # JSON → Excel
│   ├── xmind_to_md.py         # XMind 需求 → Markdown
│   ├── xmind_to_ms.py         # XMind 用例 → Mega 导入格式
│   ├── memory_manager.py      # 记忆管理
│   ├── convert_format.py      # JSON → Mega 导入格式（备选）
│   ├── ms.py                  # Mega CLI
│   ├── ms.sh                  # Mega CLI (Shell)
│   ├── ms_case_import.py      # 用例导入（成功后记录用例ID）
│   ├── ms_case_delete.py      # 废弃用例删除（默认dry-run，确认后--yes）
│   ├── knowledge_build.py     # 知识库结构聚合（基线+需求来源→蒸馏中间件）
│   ├── ms_demand_create.py    # 创建需求（迭代）并关联本次增量用例
│   ├── ms_auto_upload.py      # 自动上传定位
│   ├── ms_batch.py            # 批量写入
│   ├── ms_generate.py         # AI 草稿生成
│   ├── ms_review_summary.py   # 评审摘要
│   ├── ms_case_report.py      # 用例报告(JSON)
│   ├── ms_case_report_md.py   # 用例报告(Markdown)
│   └── cleanup_duplicates.py  # 去重清理
└── references/            ← 规范文档
```

---

## 适用端（标签）说明

工具会在首次生成时询问测试用例适用的端，可选 PC / APP / C端 / 小程序等。选择会被记住，下次自动使用。若需求文档已写明适用端，工具直接读取，不询问。

---

## 记忆系统

首次运行后，`.memory/` 文件夹自动创建：

```
.memory/
├── user-preferences.json     # 用户偏好
├── terminology.json          # 领域术语库
├── generation-history.json   # 历史生成记录
└── ambiguity-decisions.json  # 歧义处理决策
```

记忆管理命令：
```
查看偏好          # 查看当前保存的用户偏好
更新术语表        # 手动维护领域术语
清除记忆          # 重置所有记忆（慎用）
```

### 项目知识库

说「构建项目知识库」，工具会把需求点（各版本 requirements）+ 全量用例（基线）蒸馏为模块知识卡片，存 `.memory/knowledge/`：

```bash
# K1 结构聚合（模块分组/用例统计/需求来源清单）
python scripts/knowledge_build.py [--project-id <id>]

# K2/K3 由 AI 逐模块蒸馏卡片 → 你审查确认

# K4 确认后标记生效（之后生成自动参考）
python scripts/knowledge_build.py --mark-distilled "<模块路径key>"
python scripts/knowledge_build.py --show
```

卡片含功能清单、需求点（带版本来源）、业务规则、需求↔用例追溯、覆盖缺口、术语坑点；基线更新后旧卡片自动标过期，仅重蒸馏过期模块。详见 `references/KNOWLEDGE-BASE.md`。

---

## 反馈与学习

生成后可以直接提出修改意见（工具自动学习），也可以直接在 XMind 中手动调整用例——上传以最终 XMind 为准：

| 你说的 | 工具做的 |
|--------|---------|
| "这条用例逻辑不对" | 重新生成 + 记录歧义模式 |
| "P3 太多了" | 询问是否调整默认优先级分布 |
| "这个功能下线了，对应用例删掉" | 识别废弃用例（整条废弃→删除清单，部分步骤→修改），逐条确认后删除 |
| "还缺并发场景" | 增补用例 + 记录常见遗漏 |
| "这里应该叫 XXX" | 询问是否写入术语表 |
| "步骤太细，合并一下" | 询问是否记住粒度偏好 |

---

## Mega 集成

### 环境配置

编辑 `.env` 文件：

```bash
MEGA_BASE_URL=http://your-meterphere-server:8081
MEGA_ACCESS_KEY=your_access_key
MEGA_SECRET_KEY=your_secret_key
MEGA_PROJECT_ID=your_project_id
MEGA_ORGANIZATION_ID=100001
```

### 常用查询命令

```bash
python scripts/ms.py project list
python scripts/ms.py functional-module list <projectId>
python scripts/ms.py functional-case list '<JSON>'
python scripts/ms.py reviewed-summary <projectId>
python scripts/ms.py case-report-md <projectId> <caseId>
```

### 拉取项目基线（生成前）

```bash
# 拉取项目全量功能用例做基线，沉淀到 .memory/case-baseline.json
python scripts/ms_case_pull.py <projectId> --version <version>

# 仅拉相关模块（更快）
python scripts/ms_case_pull.py <projectId> --version <version> --module <模块名>

# 查看已沉淀的基线概要
python scripts/memory_manager.py --action read-baseline --project . --project-id <projectId>
```

### 上传用例

```bash
# 自动定位最新未上传文件（跨所有版本目录 <version>/docs/tmp/，并兼容旧的项目根 tmp/）
python scripts/ms_auto_upload.py

# 只在指定版本内定位
python scripts/ms_auto_upload.py --version v2.3.6

# 指定文件（纯文件名跨版本查找；带版本路径直接定位）
python scripts/ms_auto_upload.py --file cases_20260609160000.json
python scripts/ms_auto_upload.py --file v2.3.6/docs/tmp/cases_20260609160000.json

# 以 XMind 用例文档为准解析为 Mega 导入格式（编写完用例后执行）
python scripts/xmind_to_ms.py test-docs/<年份>/<月份>/<交付物命名>.xmind <version>/docs/tmp/tmp_import.json

# 修改回写前验证更新接口（可选）
python scripts/ms_case_import.py <projectId> --probe-update <caseId>

# 导入到 Mega（新增 add / 修改 update，按 caseId 自动路由）
python scripts/ms_case_import.py <projectId> <templateId> <version>/docs/tmp/tmp_import.json

# 标记已上传（写入所属版本的 <version>/.upload_cache.json，缓存按版本隔离）
python scripts/ms_auto_upload.py --mark-uploaded <version>/docs/tmp/cases_<时间戳>.json
```

上传成功后，用例ID（取自响应的 `$.data.id`）自动记录到 `tmp_import_case_ids.json`，随后询问是否创建版本同名需求并关联用例：

```bash
# 创建需求并关联本次增量用例（不做名称查重）
python scripts/ms_demand_create.py <projectId> <版本号> --case-ids-file <version>/docs/tmp/tmp_import_case_ids.json
```

> 需求只关联本次上传的增量用例（新增+修改）；最新全量用例在平台用例列表查看，不重复进需求。

### 删除废弃用例（需求删除功能后）

需求明确声明移除某功能时，生成阶段会反向识别基线中的废弃用例：整条验证目标失效→删除候选；仅部分步骤失效→走修改回写。删除候选写入 `<version>/docs/tmp/deprecated_cases_<时间戳>.json`，**先识别、用户确认后才删除**：

```bash
# 第一步：dry-run 核对（逐条回读平台详情，不发起任何删除）
python scripts/ms_case_delete.py <projectId> <version>/docs/tmp/deprecated_cases_<时间戳>.json

# 第二步：用户逐条确认后执行删除（遇失败即熔断，剩余转 *_pending_deletes.json）
python scripts/ms_case_delete.py <projectId> <version>/docs/tmp/deprecated_cases_<时间戳>.json --yes

# 单条手动删除
python scripts/ms.py functional-case delete <caseId>
```

删除成功后自动同步 `.memory/case-baseline.json`，结果写入 `*_delete_report.json`。删除接口默认 `GET /functional/case/delete/{id}`，路径/方法可用 `MEGA_FUNCTIONAL_CASE_DELETE_PATH` / `MEGA_FUNCTIONAL_CASE_DELETE_METHOD` 覆盖。

### 评审与缺陷查询

```bash
# 哪些用例被评审过
python scripts/ms.py reviewed-summary <projectId>

# 单条用例完整画像
python scripts/ms.py case-report-md <projectId> <caseId>

# 评审单详情
python scripts/ms.py case-review-detail list '{"projectId":"...","reviewId":"...","viewStatusFlag":false}'
```

### 需求（迭代）管理

```bash
# 需求列表 / 详情 / 关联的用例
python scripts/ms.py demand list 关键词
python scripts/ms.py demand get <demandId>
python scripts/ms.py demand-detail list <demandId>

# 创建需求并关联用例（传参结构见 references/ms-api.md 第9节）
python scripts/ms.py demand create '<JSON>'
```

---

## 生成质量说明

每次生成前自动进行 6 项质量检查：

- 需求覆盖率 ≥ 95%
- P1 占比 10-15%，P2 占比 30-40%
- 每条需求至少关联 1 种设计方法
- 无需求文档之外编造的场景
- 无语义重复用例
- 优先级分布合理

---

## 环境要求

- **Python 3**：运行生成和上传脚本
- **openssl**：Mega API 签名（上传时需要）
- **curl**：发送 HTTP 请求（上传时需要）
- **XMind**：查看生成结果（可选）

---

## 常见问题

**Q: 怎么初始化项目目录？**
A: 在项目根目录下说"初始化"，工具会自动创建 `.memory/` 和 `.env`。已存在的不会覆盖。生成用例时会询问版本号并创建对应的版本目录。

**Q: 支持多个需求文件吗？**
A: 支持。将多个 `.md` 文件放在对应版本目录的 `requirements/` 下即可。

**Q: 能否在需求文档里放截图？**
A: 支持。`.png`、`.jpg` 等放在对应版本目录的 `requirements/` 下，支持 UI 设计稿、流程图、原型图等。

**Q: 如何重新生成同一份需求？**
A: 再次触发"生成测试用例"并指定相同版本号，会以新时间戳生成新文件，不覆盖历史结果。

**Q: 上传后用例重复了怎么办？**
A: 运行 `python scripts/cleanup_duplicates.py --yes` 清理重复用例。

**Q: 怎么让工具记住我的偏好？**
A: 在反馈阶段直接说明，工具会询问是否持久化。
