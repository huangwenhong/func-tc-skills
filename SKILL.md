---
name: test-manage
description: 端到端测试管理平台。从需求文档生成测试用例（JSON + XMind），并可上传到 Mega 测试平台。支持查询、评审、缺陷关联。当用户提到"生成测试用例"、"上传用例"、"查询用例"、"初始化"时触发。
environment:
  required:
    - MEGA_BASE_URL
    - MEGA_ACCESS_KEY
    - MEGA_SECRET_KEY
  optional:
    - MEGA_PROJECT_ID
    - MEGA_ORGANIZATION_ID
compatibility: Requires Python 3, openssl, curl
security:
  requiresSecrets: true
  sensitiveEnvironment: true
  externalNetworkAccess: true
  notes: 使用 ACCESS_KEY 和 SECRET_KEY 进行 AES-128-CBC 签名认证。SecretKey 仅在本地签名，不传输。
---

# 端到端测试管理

从需求文档自动生成专业测试用例，并上传到 Mega 测试平台。

## 目录约定（重要）

本 skill 支持安装到全局 skills 目录后服务**多个项目**，目录分为三层：

| 层 | 内容 | 位置 |
|---|---|---|
| **Skill 目录**（逻辑，全局共享） | `SKILL.md`、`scripts/`、`references/` | skill 安装位置，只读 |
| **项目根目录**（跨版本共享） | `.memory/`、`.env` | 当前工作目录 |
| **版本目录**（按版本隔离） | `requirements/`、`test-docs/`、`docs/tmp/`、`.upload_cache.json` | `<version>/`，如 `v2.3.6/` |

目录结构示例：

```
项目根目录/
├── .memory/              ← 项目经验（跨版本共享）
├── .env                  ← API 配置
├── v2.3.6/               ← 版本目录
│   ├── requirements/     ← 需求文档 + 图片
│   ├── test-docs/        ← XMind 用例输出
│   ├── docs/tmp/         ← 中间文件 + 格式转换临时文件
│   └── .upload_cache.json
└── v2.4.0/               ← 另一个版本
    ├── requirements/
    └── ...
```

执行规则：

1. **所有脚本调用都在项目根目录下执行**，脚本路径使用 skill 安装路径。例如 skill 安装在 `S` 目录时：`python S/scripts/generate_xmind.py -o <version>/test-docs/xxx.xmind -f <version>/docs/tmp/xxx.json`。下文中的 `python scripts/...` 均指 skill 目录下的脚本。
2. **数据路径相对版本目录**：`requirements/`、`test-docs/`、`docs/tmp/`、`.upload_cache.json` 均在 `<version>/` 下，绝不写入 skill 目录。
3. **记忆按项目隔离**：`memory_manager.py --project .` 在项目根目录创建/读写 `.memory/`，不同项目的术语、偏好、歧义决策互不干扰。
4. **上传缓存按版本隔离**：`ms_auto_upload.py` 以 `<version>/docs/tmp/` 与 `<version>/.upload_cache.json` 定位。
5. **`.env` 例外**：Mega 连接配置（AK/SK/地址）放在项目根目录全局共用。

## 核心能力

- **深度解析**：4 种测试设计方法（EP/BVA/ST/EG）系统性覆盖需求
- **质量内建**：覆盖率验证 + 优先级分布检查 + 自检门禁，生成前拦截缺陷
- **需求追溯**：自动建立需求↔用例双向追溯矩阵，量化覆盖率
- **自主学习**：持久化记忆 + 历史趋势分析 + 歧义决策复用，越用越准
- **平台集成**：自动上传用例到 Mega，支持查询/评审/缺陷关联
- **交互式确认**：快速模式，关键节点人工把关

## 质量标准

| 维度 | 标准 | 检查方式 |
|------|------|----------|
| **需求覆盖** | 每条需求至少关联 1 条用例，覆盖率 ≥ 95% | 追溯矩阵计算 |
| **方法覆盖** | 每条需求至少使用 1 种设计方法，复杂需求 ≥ 2 种 | 方法分布统计 |
| **优先级分布** | P1: 10-15%, P2: 30-40%, P3: 30-40%, P4: 10-20% | 分布比例检查 |
| **步骤可执行** | 每条用例的步骤明确、可操作，预期结果可验证 | AI 自检 |
| **无需求外编造** | 所有用例来源于需求文档，不凭空编造场景 | 追溯关系验证 |
| **术语一致** | 用例中使用的术语与需求文档、`terminology.json` 一致 | 术语对照 |
| **无冗余重复** | 不同设计方法产生的用例无语义重复 | 去重扫描 |

## 交互模式

详见 [INTERACTION-PATTERNS.md](references/INTERACTION-PATTERNS.md)

采用**快速模式**：回车继续，仅在发现问题或异常时询问用户。

### 交互检查点

| 检查点 | 阶段 | 行为 |
|--------|------|------|
| 解析确认 | Phase 2.5 | 摘要 + 有问题时询问 |
| 歧义处理 | Phase 2.6 | 仅关键歧义 |
| 生成预览 | Phase 2.8 | 统计数据 |
| **用例审查** | **Phase 3.5** | **展示摘要，等待用户检查并反馈，严格修改后循环确认** |
| 上传确认 | Phase 5 | 询问是否上传到测试平台 |

## 测试设计方法

> 详细定义与示例见 [TEST-DESIGN-METHODS.md](references/TEST-DESIGN-METHODS.md)

**4 种方法按序叠加使用**：

```
EP 等价类划分 → BVA 边界值分析 → ST 场景法 → EG 错误推测
```

| 方法 | 核心动作 | 触发条件 |
|------|---------|---------|
| **EP 等价类** | 划分有效/无效等价类，无效类单独覆盖 | 有输入范围、格式、枚举约束 |
| **BVA 边界值** | 测试上点、离点、内点 | 有数值/长度/时间边界 |
| **ST 场景法** | 基本流→备选流→异常流各生成用例 | 涉及多步骤业务流程 |
| **EG 错误推测** | 补充特殊字符、极端值、并发场景 | 高风险模块、历史缺陷多 |

## 需求追溯与覆盖率

> 详细规范见 [TRACEABILITY.md](references/TRACEABILITY.md)

- **需求ID**：自动识别 `REQ-xxx`、`F1.2`、`US_042`、`PROJ-123` 等模式；无ID时生成 `MOD_{缩写}_{序号}`
- **双向追溯**：需求→用例 + 用例→需求，Phase 2.8 输出覆盖率统计
- **覆盖率目标**：≥ 95%，未覆盖需求在预览中高亮警告

## 优先级与回归分类

> 详细规则见 [TEST-PRIORITY.md](references/TEST-PRIORITY.md)

| 级别 | 来源 | 回归集 |
|------|------|--------|
| **P1** 核心 | 基本流用例 | 冒烟测试（每次构建） |
| **P2** 主要 | 备选流 + 边界值 | 核心回归（每日/提测） |
| **P3** 次要 | 异常流 + 错误推测 | 全量回归（发版前） |
| **P4** 边缘 | 边缘错误推测 | 全量回归（发版前） |

## .memory 记忆系统

> 完整 Schema 定义见 [MEMORY-SCHEMA.md](references/MEMORY-SCHEMA.md)

```
.memory/
├── project-context.json      # 项目上下文（路径、名称）
├── terminology.json          # 领域术语库（自动学习 + 手动补充）
├── generation-history.json   # 生成历史（质量趋势分析）
├── user-preferences.json     # 用户偏好（交互模式、默认标签）
└── ambiguity-decisions.json  # 歧义决策记录（避免重复询问）
```

**核心机制**：
- 每次生成自动写入 `generation-history.json`（含覆盖率、优先级分布、标签）
- 歧义处理决策写入 `ambiguity-decisions.json`，后续相似歧义自动复用
- 用户修正的术语、偏好自动持久化，下次会话即刻生效

---

## Workflow: 生成测试用例 + 上传

### Phase 0: 项目初始化

> 触发条件：用户说"初始化"、首次运行

#### 0.1 初始化配置文件

**`.env`**：若项目根目录下不存在 `.env`，基于 SKILL.md 同目录下的 `.env.example` 文件内容，在项目根目录生成 `.env`，并提醒用户填写实际值。生成后提示：

```
已生成 .env 配置文件，请编辑填写实际的 Mega 连接信息：
  - MEGA_BASE_URL
  - MEGA_ACCESS_KEY
  - MEGA_SECRET_KEY
未配置将无法上传用例。
```

#### 0.2 初始化记忆系统

```bash
python scripts/memory_manager.py --action init --project .
```

#### 0.3 输出初始化结果

完成后向用户展示初始化摘要：

```markdown
✅ 项目初始化完成

已创建：
  - .memory/         （项目经验，跨版本共享）
  - .env             （基于 .env.example 生成，请填写实际值）

⚠️ 已存在（跳过）：.env, .memory/
（仅展示实际跳过的项目，全部新建则不显示此行）

下一步：
  1. 编辑 .env 填写 Mega 连接信息（未配置将无法上传用例）
  2. 说"生成测试用例"开始工作（会询问版本号并创建版本目录）
```

> **注意**：摘要中应区分"新创建"和"已存在跳过"的项目，让用户清楚知道哪些是本次创建的。

### Phase 0.5: 创建版本目录

> 触发条件：用户说"生成测试用例"时，或用户指定版本号时

1. **询问版本号**：使用 **AskUserQuestion** 询问用户本次需求的版本号（如 `v2.3.6`、`v2.4.0`），用户输入原样作为目录名
2. **创建版本目录结构**：在项目根目录下创建 `<version>/` 及其子目录（已存在则跳过）：

```
<version>/
├── requirements/     ← 需求文档输入（.md / .xmind / 图片）
├── test-docs/        ← XMind 用例输出
├── docs/             ← 文档输出
│   └── tmp/          ← 中间文件 + 格式转换临时文件
```

3. **提示用户放入需求**：若 `<version>/requirements/` 为空，提醒用户：

```markdown
已创建版本目录 `<version>/`

请将需求文档和图片放入 `<version>/requirements/` 目录，然后继续。
```

### Phase 1: 读取需求
1. **XMind 预处理**：扫描 `<version>/requirements/` 目录下所有 `.xmind` 文件，调用 `python scripts/xmind_to_md.py <xmind路径>` 转换为同名的 `.md` 文件（已存在同名 `.md` 且比 `.xmind` 新则跳过）
2. 直接读取 `<version>/requirements/` 目录下所有 `.md` 文件，按文件名排序，文件间以 `---` 分隔，拼接为完整需求文本
3. 读取 `<version>/requirements/` 目录下所有图片文件（`.png`、`.jpg`、`.jpeg`、`.gif`、`.webp`、`.bmp`、`.svg`），与需求文本一起作为多模态输入
4. 以上述内容进入 Phase 2 解析

### Phase 2: 解析需求
1. **加载记忆并应用**：
   - 读取 `terminology.json` → 解析时统一术语
   - 读取 `ambiguity-decisions.json` → 相似歧义自动复用历史决策
   - 读取 `generation-history.json` → 提取历史优先级分布作为基线，识别历史常见遗漏场景类型并主动补充
   - 读取 `user-preferences.json` → 应用用户步骤粒度、标题风格等偏好
2. **提取需求ID**：识别或生成需求唯一标识
3. **结构识别**：功能模块、验收条件、业务规则
4. **系统性测试设计**（按 EP→BVA→ST→EG 顺序叠加）
5. **去重扫描**：不同方法产生的用例可能语义重复，合并等价用例
   - **状态变体去重**：若某条规则已被一个清晰的用例验证，不要再以"不同数据状态"为由生成同等验证目标的变体用例
   - **场景修饰词变体去重**：不要在已有用例的基础上，通过添加"混合时""同时存在时"等场景修饰词生成新用例
6. **歧义检测**：识别不明确的需求描述；与 `ambiguity-decisions.json` 比对
7. **覆盖率预计算**：统计需求→用例映射，标记未覆盖需求
8. 参考 [PARSING-RULES.md](references/PARSING-RULES.md)

### Phase 2.5: 【检查点1】解析确认
使用 **AskUserQuestion** 确认解析结果：

```markdown
已识别 X 个模块，Y 条需求，Z 条规则

ℹ️ 标签：使用上次选择「{default_tag}」（或首次询问）

仅在发现警告或无 default_tag 时询问用户
无警告且有 default_tag 则自动继续
```

> **重要**：标签问题在此阶段完成后，**后续所有阶段不得再次询问适用端**。

### Phase 2.6: 歧义处理
对检测到的歧义需求逐一询问：
- 仅询问影响 P1/P2 的关键歧义，其他歧义自动采用 AI 理解并标注

### Phase 2.8: 【检查点2】质量预审 & 生成预览

**质量自检（不通过则修正后再展示）**：
```
□ 覆盖率 ≥ 95%（未覆盖需求列表高亮）
□ P1 占比 10-15%
□ P2 占比 30-40%
□ 每条需求至少关联 1 种设计方法
□ 无需求外编造的场景
□ 无语义重复用例
```

```markdown
将生成 X 条用例 | 覆盖率 ZZ% | P1:X P2:X P3:X P4:X

仅在质量自检不通过时询问
通过则回车继续
```

### Phase 3: 生成文档
1. **分配优先级**：根据用例类型自动判断 P1-P4
2. **关联需求ID**：每个用例记录来源需求
3. **用例写作规范**：
   - 标题格式：`动作 + 对象 + 条件/场景`，禁用模糊词（"正常""正确"）
   - 步骤粒度：每步只做一件事，步骤只写操作，禁止在步骤中使用"验证""检查"等验证类动词
   - 步骤编号：每条操作以 `N. ` 起始，对应预期结果使用**相同编号**
   - 预期结果：必须可验证，包含具体数据/状态
   - 前置条件：仅当需要特定环境准备时填写
   - 业务规则扩充（BUSINESS-RULES.md）属于合理推断范围，不受"无编造"约束
   - 应用 `user-preferences.json` 中存储的步骤粒度、标题风格偏好
4. 将用例组织为 JSON 数组，写入 `<version>/docs/tmp/cases_<时间戳>.json`（14位 `YYYYmmddHHMMSS`）
5. 调用 `python scripts/generate_xmind.py -f <version>/docs/tmp/cases_<时间戳>.json` 生成 XMind 文件，输出路径固定为 `<version>/test-docs/testcases_<时间戳>.xmind`

### Phase 3.5: 【检查点3】用户审查用例

> 生成文档后，必须先经过用户审查确认，才能进入上传环节

#### 3.5.1 展示用例摘要

生成完成后，向用户展示用例摘要供审查：

```markdown
已生成 X 条用例，文件位置：
  - JSON：<version>/docs/tmp/cases_<时间戳>.json
  - XMind：<version>/test-docs/testcases_<时间戳>.xmind

用例摘要：
  - 模块数：X | 用例总数：X
  - 优先级分布：P1:X  P2:X  P3:X  P4:X
  - 覆盖率：XX%（未覆盖需求：N 条）

请检查用例内容，如有问题请描述具体修改点（可多次修改），确认无误后回复“确认”或“没问题”。
```

#### 3.5.2 接收用户反馈并修改

用户描述问题后，**严格按照用户描述的异常点修改用例**：

- 用户指出具体用例编号或标题 → 定位并修改对应用例
- 用户描述问题现象（如“这条逻辑不对”“缺少XX场景”） → 按描述修正或增补
- 用户要求删除 → 从 JSON 中移除对应用例
- 用户要求调整优先级/步骤/预期结果 → 按描述修改

**修改规则**：
1. 严格按照用户描述修改，不自行发挥、不扩大修改范围
2. 修改后重新计算优先级分布和覆盖率
3. 每次修改后立即更新 JSON 文件（覆盖写入同一文件）
4. 同步重新生成 XMind 文件

#### 3.5.3 修改后重新展示

每次修改后，向用户展示变更摘要并等待确认：

```markdown
已修改 X 处：
  - [修改] “XXX” → 调整了预期结果
  - [删除] “YYY” 用例
  - [新增] “ZZZ” 用例

当前用例总数：X | 优先级分布：P1:X P2:X P3:X P4:X

请继续检查，确认无误后回复“确认”。
```

**循环直到用户确认**：用户回复“确认”“没问题”“可以了”等肯定语后才进入 Phase 4。

### Phase 4: 更新记忆（自学习闭环）

> 完整学习规则见 [LEARNING-RULES.md](references/LEARNING-RULES.md)

1. **生成历史**：写入 `generation-history.json`
2. **歧义决策**：将 Phase 2.6 中用户的歧义处理决策写入 `ambiguity-decisions.json`
3. **新术语**：如解析中发现新术语，更新 `terminology.json`
4. **用户偏好**：保存默认标签等到 `user-preferences.json`
5. **质量趋势**：与历史记录对比，生成趋势摘要
6. **沉淀业务规则**：若本次需求涉及新功能类型，追加到 [BUSINESS-RULES.md](references/BUSINESS-RULES.md)

### Phase 5: 上传到 Mega

用户审查确认后，展示摘要并询问是否上传：

```markdown
用例已通过审查，共 X 条（JSON + XMind）

是否上传到测试平台？
1. 是，上传到 Mega
2. 否，跳过上传
```

用户选择上传后，执行以下子流程：

#### 5.0 校验 API 配置

读取项目根目录下的 `.env` 文件，检查必需环境变量是否已配置：

```
检查项：
  - MEGA_BASE_URL 不为空且不是占位符
  - MEGA_ACCESS_KEY 不为空且不是占位符
  - MEGA_SECRET_KEY 不为空且不是占位符
```

**校验失败时**，停止上传并提醒用户：

```markdown
⚠️ Mega API 未配置

检测到 .env 中以下配置项为空或仍为占位符：
  - MEGA_BASE_URL
  - MEGA_ACCESS_KEY
  - MEGA_SECRET_KEY

请先编辑项目根目录下的 .env 文件，填写实际的 Mega 连接信息后再上传。
```

校验通过后才继续执行 5.1-5.5。

#### 5.1 确定目标项目
```bash
python scripts/ms.py project list
```
- 优先使用 `MEGA_PROJECT_ID` 环境变量
- 未设置则查询或询问用户

#### 5.2 查询模板 ID
```bash
python scripts/ms.py functional-template list <projectId>
```

#### 5.3 格式转换
```bash
python scripts/convert_format.py <version>/docs/tmp/cases_<时间戳>.json <version>/docs/tmp/tmp_import.json
```

格式转换规则：

| 源字段 | 目标字段 | 规则 |
|---|---|---|
| `模块` `["A","B"]` | `module` | 用 `/` 连接 → `"A/B"` |
| `用例标题` | `title` | 直接使用，**不含编号前缀** |
| `优先级` | `level` | P1→P0, P2→P1, P3→P2, P4→P3 |
| `需求ID` | `id` | 生成 TC001 并累加 |
| `前置条件` | `precondition` | 去掉 `pc:` 开头，无则为 `""` |
| `步骤[].操作` | `steps` | 去掉序号，提取为数组 |
| `步骤[].预期` | `expected` | 去掉序号，提取为数组 |

#### 5.4 上传
```bash
python scripts/ms_case_import.py <projectId> <templateId> <version>/docs/tmp/tmp_import.json
```

#### 5.5 记录缓存
```bash
python scripts/ms_auto_upload.py --mark-uploaded <version>/docs/tmp/cases_<时间戳>.json
```

### Phase 6: 用户反馈学习（上传后可选）

上传后用户仍可提出修改，触发修改 + 重新上传流程：

| 反馈类型 | 示例 | 动作 |
|----------|------|------|
| 纠正错误 | “这条用例逻辑不对” | 严格修改用例 + 更新文件 + 记录歧义模式 |
| 删减用例 | “P3 太多了” | 删除指定用例 + 更新文件 + 询问是否调整默认分布 |
| 补充场景 | “还缺并发场景” | 增补用例 + 更新文件 + 记录常见遗漏 |
| 修改术语 | “这里应该叫 XXX” | 修改用例 + 询问是否写入术语表 |
| 调整步骤 | “步骤太细了” | 修改用例 + 询问是否记住粒度偏好 |

修改后重新执行格式转换 + 上传，确保 Mega 上的用例与本地最新内容一致。

---

## Workflow: 查询与评审（独立流程）

### 查询类

```bash
python scripts/ms.py organization list
python scripts/ms.py project list
python scripts/ms.py functional-module list <projectId>
python scripts/ms.py functional-template list <projectId>
python scripts/ms.py functional-case list '<JSON>'
python scripts/ms.py api list '<JSON>'
python scripts/ms.py api-case list '<JSON>'
python scripts/ms.py functional-case-review list '{"caseId":"<功能用例ID>"}'
python scripts/ms.py case-review list '{"projectId":"<项目ID>"}'
python scripts/ms.py case-review get <reviewId>
python scripts/ms.py case-review-detail list '{"projectId":"<项目ID>","reviewId":"<评审ID>","viewStatusFlag":false}'
python scripts/ms.py reviewed-summary <projectId> [keyword]
python scripts/ms.py case-report <projectId> <caseId>
python scripts/ms.py case-report-md <projectId> <caseId>
```

### 处理"哪些用例被评审过"

优先用 `reviewed-summary`：
```bash
python scripts/ms.py reviewed-summary <projectId> [keyword]
```

输出：总用例数、已评审/未评审数量、缺陷关联数、每条用例的评审状态。

### 单独上传已有用例文件

用户主动触发（"上传用例"/"上传最新的用例"）：

0. **校验 API 配置**（同 Phase 5.0）：检查 `.env` 中必需环境变量是否已配置，未配置则提醒用户先填写

1. **定位文件**：
```bash
python scripts/ms_auto_upload.py              # 最新的未上传文件
python scripts/ms_auto_upload.py --file <name> # 指定文件
```

2. **格式转换 + 上传 + 记录缓存**（同 Phase 5.2-5.5）

### Swagger / OpenAPI → 接口定义 + 接口用例

```bash
python scripts/ms.py api import-generate <projectId> <moduleId> <openapi-file-or-url>
python scripts/ms.py api batch-create <json-file>
```

---

## 输出格式

### 测试用例 JSON

| 字段 | 必填 | 说明 |
|------|------|------|
| `模块` | ✅ | 数组，最多8层。**末级目录按功能区域分组** |
| `用例标题` | ✅ | `动作 + 对象 + 条件/场景` |
| `优先级` | ✅ | P1/P2/P3/P4 |
| `需求ID` | ✅ | 关联的需求标识 |
| `设计方法` | ✅ | `EP`/`BVA`/`ST`/`EG` 之一或多个 |
| `前置条件` | ❌ | 生成 `pc:` 子节点 |
| `步骤` | ✅ | `[{"操作": "1. ...", "预期": "1. ..."}]` |
| `标签` | ✅ | 测试端标识，如 `PC`、`APP` |

**模块分组规则**：末级目录按**功能区域**归类（列表、新增、编辑、详情、删除、导出、导入、权限），不以单个功能点命名。

### 测试用例 XMind

```
根节点（项目名称）
  └── 模块（最多8层）
        └── tc-P1: 用例标题
              ├── pc: 前置条件（非必填）
              ├── 步骤1
              │     └── 预期结果1
              └── tag: 标签（非必填）
```

---

## 脚本调用

### XMind 需求转 Markdown
```bash
python scripts/xmind_to_md.py <version>/requirements/需求功能点.xmind
```

### 生成 XMind
```bash
python scripts/generate_xmind.py \
  --title "项目名称" \
  --output "<version>/test-docs/testcases_<时间戳>.xmind" \
  -f "<version>/docs/tmp/cases_<时间戳>.json"
```

### 格式转换 + 上传
```bash
python scripts/convert_format.py <version>/docs/tmp/cases_<时间戳>.json <version>/docs/tmp/tmp_import.json
python scripts/ms_case_import.py <projectId> <templateId> <version>/docs/tmp/tmp_import.json
python scripts/ms_auto_upload.py --mark-uploaded <version>/docs/tmp/cases_<时间戳>.json
```

### 管理记忆
```bash
python scripts/memory_manager.py --action init --project .
python scripts/memory_manager.py --action add-record --project . --data '{...}'
```

---

## 环境变量

### 必需
```bash
MEGA_BASE_URL=          # Mega 实例地址
MEGA_ACCESS_KEY=        # API 访问密钥
MEGA_SECRET_KEY=        # API 密钥（用于本地签名，不传输）
```

### 可选
```bash
MEGA_PROJECT_ID=        # 默认项目 ID
MEGA_ORGANIZATION_ID=100001  # 默认组织 ID
MEGA_DEFAULT_TEMPLATE_ID=    # 默认模板 ID
MEGA_DEFAULT_VERSION_ID=     # 默认版本 ID
```

### 依赖
- `python3`：运行脚本
- `openssl`：本地生成请求签名
- `curl`：发送 HTTP 请求

## 安全注意事项

- `.env` 文件含 API 密钥，已加入 `.gitignore`
- `MEGA_SECRET_KEY` 仅在本地用于签名，不传输到服务器
- 使用最小权限的 API 密钥
- 避免使用硬编码的项目/模板/版本 ID，优先通过环境变量配置

## 约束

### 质量底线
- 所有用例必须关联需求ID，不允许悬空用例
- 所有用例必须标记至少 1 种设计方法
- P1: 10-15%, P2: 30-40%，P3 补足剩余，P4 ≤ 20%
- 覆盖率 ≥ 95%
- 不凭空编造需求中不存在的场景
- 不同设计方法产生的语义重复用例必须合并

### 标签规则
- 需求有显式平台声明时直接读取，无需询问
- 无显式声明时在 Phase 2.5 询问一次，全程不再重复询问
- 用户输入原样写入，禁止翻译、展开或同义替换

### 交互规则
- 仅在发现问题/异常时询问用户
- 无异常时自动继续执行

### 其他
- 文件命名中的时间戳必须使用 14 位 `YYYYmmddHHMMSS`
- 默认输出中文
- 每次生成均从 Phase 1 重新开始，不得读取 `<version>/docs/tmp/` 中已有的 JSON 文件跳过生成步骤

### 初始化规则
- 用户说"初始化"时执行 Phase 0：仅创建 `.env` 和 `.memory/`，不创建用例相关目录
- 用户说"生成测试用例"时执行 Phase 0.5：询问版本号并创建版本目录
- 版本目录已存在时复用，不覆盖已有内容
- 已存在的目录和文件不覆盖、不重写，仅创建缺失部分
- `.env` 已存在时跳过复制，避免覆盖用户已配置的信息

## 参考文档

- [INTERACTION-PATTERNS.md](references/INTERACTION-PATTERNS.md) - 交互模式与问题模板
- [TEST-DESIGN-METHODS.md](references/TEST-DESIGN-METHODS.md) - 核心4种测试设计方法详解
- [TRACEABILITY.md](references/TRACEABILITY.md) - 需求追溯矩阵规范
- [TEST-PRIORITY.md](references/TEST-PRIORITY.md) - 优先级与回归分类
- [PARSING-RULES.md](references/PARSING-RULES.md) - 需求解析规则
- [MEMORY-SCHEMA.md](references/MEMORY-SCHEMA.md) - 记忆文件结构
- [LEARNING-RULES.md](references/LEARNING-RULES.md) - 学习规则
- [BUSINESS-RULES.md](references/BUSINESS-RULES.md) - 业务测试规则
