---
name: test-manage
description: 端到端测试管理平台。先拉取项目全量用例做基线，再对比需求点增量生成“新增/修改”测试用例（JSON + XMind），自动回写 Mega 测试平台；需求删除功能时识别废弃用例，用户确认后删除。内置测试点结构化分析引擎（检查点引擎）：事实与猜测分离、按用户目标链路排风险、C01-C14 标准覆盖方向查漏。支持查询、评审、缺陷关联。当用户提到"生成测试用例"、"上传用例"、"查询用例"、"初始化"、"测试点分析"、"检查点清单"、"需求转测试点"、"用例评审准备"时触发。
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
| **项目根目录**（跨版本共享） | `.memory/`、`.env`、`test-docs/`（交付物归档，按年份/月份） | 当前工作目录 |
| **版本目录**（按版本隔离） | `requirements/`、`docs/tmp/`、`.upload_cache.json` | `<version>/`，如 `v2.3.6/` |

目录结构示例：

```
项目根目录/
├── .memory/              ← 项目经验（跨版本共享）
├── .env                  ← API 配置
├── test-docs/            ← 交付物归档（跨版本共享）
│   └── 2026/12/          ← <年份>/<两位数月份>，按生成日期归档
├── v2.3.6/               ← 版本目录
│   ├── requirements/     ← 需求文档 + 图片
│   ├── docs/tmp/         ← 中间文件 + 格式转换临时文件
│   └── .upload_cache.json
└── v2.4.0/               ← 另一个版本
    ├── requirements/
    └── ...
```

执行规则：

1. **所有脚本调用都在项目根目录下执行**，脚本路径使用 skill 安装路径。例如 skill 安装在 `S` 目录时：`python S/scripts/generate_xmind.py -o test-docs/<年份>/<月份>/xxx.xmind -f <version>/docs/tmp/xxx.json`。下文中的 `python scripts/...` 均指 skill 目录下的脚本。
2. **交付物与中间产物分路径**：XMind 交付物（含可选五表 md）写入项目根 `test-docs/<年份>/<两位数月份>/`（按生成日期，如 `test-docs/2026/12/`，目录不存在则自动创建）；`requirements/`、`docs/tmp/`、`.upload_cache.json` 仍在 `<version>/` 下，绝不写入 skill 目录。
3. **记忆按项目隔离**：`memory_manager.py --project .` 在项目根目录创建/读写 `.memory/`，不同项目的术语、偏好、歧义决策互不干扰。
4. **上传缓存按版本隔离**：`ms_auto_upload.py` 以 `<version>/docs/tmp/` 与 `<version>/.upload_cache.json` 定位。
5. **`.env` 例外**：Mega 连接配置（AK/SK/地址）放在项目根目录全局共用。
6. **历史数据兼容**：本仓库已整合 generate-test-cases 的历史资产，项目根目录下的扁平 `requirements/`（历史需求存档）、`tmp/cases_*.json`（历史用例源 JSON，含「追溯依据」「需求ID」「设计方法」等 XMind 不渲染字段，供增量补用例/精简合并/追溯查证）与 `.memory/` 直接沿用；`test-docs/` 为交付物归档目录，历史交付物已按 `test-docs/<年份>/<两位数月份>/` 归档（月份文件夹内可含需求子目录），新交付物同样写入该结构；历史扁平文件与旧 `<version>/test-docs/` 只读参考、不追改。**generate-test-cases(1) 已彻底废弃**，后续所有用例生成、维护、校验一律以本仓库为唯一工作目录。

## 核心能力

- **基线增量**：先拉取项目全量用例做基线，对比需求点只生成“新增/修改”，沉淀项目经验供后续参考；需求删功能时反向识别废弃用例，整条废弃走删除（用户确认后）、部分步骤废弃走修改
- **深度解析**：4 种测试设计方法（EP/BVA/ST/EG）系统性覆盖需求
- **质量内建**：覆盖率验证 + 优先级分布检查 + 自检门禁，生成前拦截缺陷
- **需求追溯**：自动建立需求↔用例双向追溯矩阵，量化覆盖率
- **自主学习**：持久化记忆 + 历史趋势分析 + 歧义决策复用，越用越准
- **知识沉淀**：需求点 + 全量用例蒸馏为模块知识卡片（.memory/knowledge/），用户确认后供生成复用
- **检查点引擎**：事实与猜测分离（需求依据/经验假设/待确认）、按用户目标链路排风险并拆 A冒烟/B重点/C扩展 批次、C01-C14 覆盖方向查漏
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
| **无冗余重复** | 不同设计方法产生的用例无语义重复；已覆盖的验证目标不得以不同数据状态为由重复生成 | 去重扫描 |

### 用例结构化四大原则

> 这四条原则是用户反复强调的核心质量标准，必须在每次生成时严格执行。

| 原则 | 标准 | 示例 |
|------|------|------|
| **层级严格映射** | 用例的 `模块` 字段必须 1:1 映射需求文档的模块与子模块标题，禁止使用通用分类（如"列表"、"新增"、"详情"）替代真实业务模块名 | ✅ `"客户运距设置", "筛选条件"` ❌ `"客户运距设置", "列表"` |
| **相似用例整合** | 语义相似的操作（同一功能的多种输入、同一字段的多值验证、同一验证目标的不同数据状态）必须合并为单条用例，在步骤中逐一覆盖 | 4个筛选输入框各自独立 ❌ → 合并为1条"输入筛选条件搜索" ✅ |
| **连贯步骤合并** | 具有明确依赖或执行顺序的操作链（如取值优先级：A→B→C、配置→添加→填写→保存）必须置于同一条用例中 | 原纸价格取值分3条(市场价/库存价/0) ❌ → 合并为1条完整取值链路 ✅ |
| **标签1:1绑定** | 每条用例严格对应唯一标签，禁止一条用例绑定多个标签；若用例逻辑匹配多个平台标签，必须拆分为多条独立用例，每条绑定一个标签 | `"标签": "PC, APP"` ❌ → 拆为标签PC的1条 + 标签APP的1条 ✅ |

### 业务数据值泛化（用例可执行性）

> 完整规则、四类数据处理与改写对照见 [DATA-GENERALIZATION.md](references/DATA-GENERALIZATION.md)

用例描述**行为验证逻辑**，不绑定某一条特定数据记录；抓包或历史记录里的具体值不得写死进用例，否则测试环境无此数据时无法复现。

| 数据类型 | 处理方式 |
|------|------|
| 业务实体标识（客户/产品/材料/供应商名称） | 泛化为「某注册客户」「某已入库材料」；依赖数据属性时写条件式（「选择满足【已关联竞对】条件的任意客户」），禁止只写“选择一条数据”而不给条件 |
| 数据值（手机号/身份证号/金额/数量/日期） | 泛化为「任意合法值」「某笔金额」；需校验边界、格式、精度或单位换算时保留示例值并附注「（示例值，实际以测试环境构造数据为准）」 |
| 预期中的页面文本 | 系统固定文案（按钮名、提示信息、列标题、状态标签）保留原文；业务数据展示值泛化（如“金额字段正确展示该订单的实际金额”） |
| 前置条件的数据准备 | 写“测试环境中已存在至少 1 条满足【条件描述】的客户记录”，无特殊条件写“存在可用的客户/订单/材料数据”，不写死实体名 |

约束：改写只动数据值，不改变验证目标、步骤逻辑顺序、预期判定标准，也不动优先级、设计方法、模块路径、追溯依据；若验证目标本身依赖某数据属性（如“已关联竞对的客户不应出现在搜索结果中”），必须用条件式描述写清属性。

## 测试点结构化分析（检查点引擎）

> 完整规则见 [CHECKPOINT-ENGINE.md](references/CHECKPOINT-ENGINE.md)

| 原则 | 要求 |
|------|------|
| **事实与猜测分离** | 每条测试点必须标注证据来源：需求依据 / 经验假设 / 待确认 |
| **按用户目标链路排序** | 先按用户完成目标的业务链路排风险再拆批次，不按接口/字段等技术维度拆表 |
| **标准覆盖方向查漏** | C01-C14 覆盖方向矩阵逐项查漏，覆盖地图暴露盲区 |
| **不自行拍板** | 材料没写的规则不得自行决定，一律单独列入待确认表 |

- **测试点五字段**：触发情况、样本数据、核对结果、失败影响、证据依据
- **批次划分**：A 冒烟（主链路阻断点）/ B 重点（核心规则与计算口径）/ C 扩展（边界、异常、UI、性能等），映射 tc-P1/P2/P3 优先级
- **交付口径**：默认直出 XMind 用例文件，不生成中间五要素表格或"测试设计.md"；证据依据一律存入用例 JSON 独立的「追溯依据」字段，不渲染进 XMind 任何节点（含 rc:）；五表仅用户显式要求评审材料时输出至 `test-docs/<年份>/<月份>/<交付物命名>.md`（后缀"测试设计"）

## 交互模式

详见 [INTERACTION-PATTERNS.md](references/INTERACTION-PATTERNS.md)

采用**快速模式**：回车继续，仅在发现问题或异常时询问用户。

### 交互检查点

| 检查点 | 阶段 | 行为 |
|--------|------|------|
| **基线拉取确认** | **Phase 1.5** | **确定项目，确认拉取该项目全量用例做基线** |
| 解析确认 | Phase 2.5 | 摘要 + 有问题时询问 |
| 歧义处理 | Phase 2.6 | 仅关键歧义 |
| 生成预览 | Phase 2.8 | 新增/修改/复用统计 |
| **用例审查** | **Phase 3.5** | **交付 XMind，用户在 XMind 中手动调整后确认；上传以调整后的 XMind 为准** |
| 上传确认 | Phase 5.2 | 展示目标项目，询问是否上传 |
| 需求关联确认 | Phase 5.7 | 询问是否创建版本同名需求并关联本次增量用例 |
| **废弃用例删除确认** | **Phase 5.8** | **逐条展示删除候选（标题+caseId+需求依据），用户确认后才执行删除** |
| 知识审查 | K3 | 知识卡片摘要展示，用户审查确认后才标记生效 |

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
├── ambiguity-decisions.json  # 歧义决策记录（避免重复询问）
├── case-baseline.json        # 项目全量用例基线（增量对比参照，跨版本共享）
└── knowledge/                # 项目知识库（模块卡片+索引，蒸馏自需求点+全量用例）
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
├── docs/             ← 文档输出
│   └── tmp/          ← 中间文件 + 格式转换临时文件
```

> XMind 交付物不写入版本目录，生成时输出到项目根 `test-docs/<年份>/<两位数月份>/`（按生成日期，目录不存在则自动创建）。

3. **提示用户放入需求**：若 `<version>/requirements/` 为空，提醒用户：

```markdown
已创建版本目录 `<version>/`

请将需求文档和图片放入 `<version>/requirements/` 目录，然后继续。
```

### Phase 1: 读取需求
1. **XMind 预处理**：扫描 `<version>/requirements/` 目录下所有 `.xmind` 文件，调用 `python scripts/xmind_to_md.py <xmind路径>` 转换为同名的 `.md` 文件（已存在同名 `.md` 且比 `.xmind` 新则跳过）
2. 直接读取 `<version>/requirements/` 目录下所有 `.md` 文件，按文件名排序，文件间以 `---` 分隔，拼接为完整需求文本
3. 读取 `<version>/requirements/` 目录下所有图片文件（`.png`、`.jpg`、`.jpeg`、`.gif`、`.webp`、`.bmp`、`.svg`），与需求文本一起作为多模态输入
4. 以上述内容进入 Phase 1.5 基线拉取

### Phase 1.5: 【检查点0】确认并拉取项目全量用例基线

> 生成前必须先建立基线：拉取目标项目的全量用例，作为对比生成“新增/修改”的参照，并沉淀为项目经验。

#### 1.5.1 校验 API 配置

同 Phase 5.0 检查 `.env`（MEGA_BASE_URL / MEGA_ACCESS_KEY / MEGA_SECRET_KEY）。
- 未配置：提示用户先填写；或询问是否**降级**（跳过基线，本次全部按“新增”生成、不产出“修改”）。用户同意降级则跳到 Phase 2。

#### 1.5.2 确定目标项目

```bash
python scripts/ms.py project list
```
- 优先使用 `MEGA_PROJECT_ID`；未设置则查询项目列表让用户选择（仅一个项目时直接采用）。
- **项目选择在此完成**，Phase 5.1 复用同一项目，不再重复选择。

#### 1.5.3 确认拉取全量基线（AskUserQuestion）

向用户展示并确认：

```markdown
将拉取项目「<项目名称>」(ID: <projectId>) 的**全量功能用例**作为基线，
用于对比当前需求点，增量生成“新增/修改”用例。

是否拉取？
1. 是，拉取全量用例做基线
2. 仅拉取相关模块（指定模块名，加快速度）
3. 跳过基线（全部按新增生成，不产出修改）
```

#### 1.5.4 执行拉取并沉淀

用户确认后执行：

```bash
python scripts/ms_case_pull.py <projectId> --version <version>
# 仅相关模块： python scripts/ms_case_pull.py <projectId> --version <version> --module <模块名>
```

产物：
- `<version>/docs/tmp/baseline_<时间戳>.json`（全量基线）
- `<version>/docs/tmp/baseline_index_<时间戳>.json`（紧凑索引：模块路径→用例摘要）
- `.memory/case-baseline.json`（按 projectId 刷新，跨版本共享的项目经验）

展示基线规模：`基线用例 X 条 | 模块 Y 个`。随后进入 Phase 2，解析时参考基线与历史用例。

### Phase 2: 解析需求
1. **加载记忆并应用**：
   - 读取 `case-baseline.json`（或本次 `baseline_<时间戳>.json`）→ 按当前需求相关模块 narrowing 基线，作为对比参照
   - 读取 `knowledge/knowledge-index.json` → 加载相关模块 `distilled` 知识卡片（功能清单/业务规则/坑点/追溯）辅助解析与匹配；`stale` 卡片参考时提示更新（详见 [KNOWLEDGE-BASE.md](references/KNOWLEDGE-BASE.md)）
   - 读取 `terminology.json` → 解析时统一术语
   - 读取 `ambiguity-decisions.json` → 相似歧义自动复用历史决策
   - 读取 `generation-history.json` → 提取历史优先级分布作为基线，识别历史常见遗漏场景类型并主动补充
   - 读取 `user-preferences.json` → 应用用户步骤粒度、标题风格等偏好
2. **提取需求ID**：识别或生成需求唯一标识
3. **结构识别**：功能模块、验收条件、业务规则
4. **系统性测试设计**（按 EP→BVA→ST→EG 顺序叠加）
5. **去重扫描**：不同方法产生的用例可能语义重复（如 EP 无效类与 EG 错误推测场景重叠），合并等价用例，保留更具体的那条
   - **状态变体去重**：若某条规则已被一个清晰的用例验证，不要再以"不同数据状态"为由生成同等验证目标的变体用例
     - ✅ 已有「系统报表展示【系统】标签」+「自定义报表不展示【系统】标签」→ **不需要再生成**「仅存在自定义报表时不显示标签」「新增系统报表后自动显示标签」等变体，验证目标完全相同，只是前置数据状态不同
     - 判断标准：**新用例的验证目标（"验什么"）是否已被现有用例覆盖**，若是则丢弃；只有"验什么"不同才保留
   - **场景修饰词变体去重**：不要在已有用例的基础上，通过添加"混合时""同时存在时""共存时"等场景修饰词生成新用例，若验证目标实质相同则合并
     - ✅ 已有「系统汇总表排在上方自定义汇总表排在下方」→ **不需要再生成**「存在系统表和自定义表混合时排序规则正确」，"混合场景"本就是前者的前置条件
     - 判断标准：去掉修饰词后，两条用例核心断言是否一致，一致则合并，保留表述更明确的那条
6. **基线对比与变更分类**（详见 [PARSING-RULES.md](references/PARSING-RULES.md)「基线对比与变更分类」）：先把与基线语义等价的候选用例去重（不重复新增），再按“模块路径 + 标题语义 + 步骤/预期重叠”匹配 narrowing 后的基线：
   - 命中且内容仍满足新需求 → **复用**（不变，不输出、不上传，仅计入覆盖率）
   - 命中但需按新需求调整内容 → **修改**（携带基线 `caseId`，输出新内容；**仅部分步骤/预期被需求删除时也走修改**：删去相关步骤并重新编号）
   - 未命中 → **新增**
   - **反向对比识别废弃用例**：仅当需求**明确声明移除**某功能（删除/下线/不再支持等）时，检查被删功能所属模块的基线用例：整条验证目标失效 → **删除候选**，写入 `<version>/docs/tmp/deprecated_cases_<时间戳>.json`（含 caseId/标题/需求依据，不进生成管线）；无法确定的列为待确认。“需求没提到”不等于“功能被删除”，禁止据此推断废弃
7. **歧义检测**：识别不明确的需求描述；与 `ambiguity-decisions.json` 比对
8. **覆盖率预计算**：统计需求→用例映射（复用/修改/新增均计入覆盖），标记未覆盖需求
9. 参考 [PARSING-RULES.md](references/PARSING-RULES.md)
10. **证据标注**：每条测试点标注证据来源（需求依据注明章节出处 / 经验假设注明经验来源 / 待确认移入待确认表），见 [CHECKPOINT-ENGINE.md](references/CHECKPOINT-ENGINE.md)；证据仅存入用例 JSON「追溯依据」字段，不渲染进 XMind
11. **链路排序与批次划分**：按用户目标链路排序测试点，拆 A 冒烟 / B 重点 / C 扩展 三批次（映射 P1/P2/P3）
12. **覆盖方向查漏**：C01-C14 覆盖方向逐项查漏生成覆盖地图，空白方向补测试点或注明可接受风险

### Phase 2.5: 【检查点1】解析确认
使用 **AskUserQuestion** 确认解析结果：

```markdown
已识别 X 个模块，Y 条需求，Z 条规则

ℹ️ 标签：使用上次选择「{default_tag}」（或首次询问）

仅在发现警告或无 default_tag 时询问用户
无警告且有 default_tag 则自动继续
```

当无 `default_tag` 或发现警告时，在此阶段询问标签（适用端）。**询问前先检查需求文档是否有显式平台声明**：

- 若需求中存在类似 `tag只适用于PC端`、`仅适用于APP`、`适用端：小程序` 等**直接声明语句**，直接读取并应用，**不得询问用户**，并在摘要中提示 `ℹ️ 标签：从需求文档读取「{tag}」`
- 若需求中**没有显式声明**，**禁止隐式推断**（不得根据"用户在PC端操作"等功能描述自动推断），展示选项询问：PC / APP / C端 / 小程序 / 其他
- 将用户输入（含编号对应文字）**原样**写入每条用例的 `标签` 字段，严禁翻译、展开或同义替换；所有用例共用同一答案，除非某条用例有用户明确指定的例外

> **重要**：标签问题在此阶段完成后，**后续所有阶段不得再次询问适用端**，即使将其视为歧义也不例外。

### Phase 2.6: 歧义处理
对检测到的歧义需求逐一询问：
- 仅询问影响 P1/P2 的关键歧义，其他歧义自动采用 AI 理解并标注

### Phase 2.8: 【检查点2】质量预审 & 生成预览

**质量自检（不通过则修正后再展示）**：
```
□ 覆盖率 ≥ 95%（未覆盖需求列表高亮，复用/修改/新增均计入）
□ P1 占比 10-15%
□ P2 占比 30-40%
□ 每条需求至少关联 1 种设计方法
□ 无需求外编造的场景
□ 无语义重复用例（含与基线重复）
□ 修改用例均携带平台 caseId
□ 删除候选均有需求原文依据且 caseId 来自基线；与修改增量无同一 caseId 冲突
□ 字段值为纯文本（`用例标题`/`前置条件`/`备注`/`标签` 不以 tc:/pc:/rc:/tag:/id: 开头）
□ 前置条件/步骤/预期无写死的业务数据值：实体标识已泛化或改条件式描述，具体数值已泛化或注明示例值（见 references/DATA-GENERALIZATION.md）
```

```markdown
将生成 X 条用例（新增 A + 修改 B）| 复用 C 条不变 | 覆盖率 ZZ% | P1:X P2:X P3:X P4:X
废弃用例候选 D 条（需求删除功能所致，上传后在 Phase 5.8 逐条确认后才删除）

仅在质量自检不通过时询问
通过则回车继续
```

> 有待确认的废弃用例（无法判定整条废弃还是部分修改）时，在此单独列出询问用户；无删除候选时不展示废弃行。

### Phase 3: 生成文档
1. **分配优先级**：根据用例类型自动判断 P1-P4
2. **关联需求ID 与变更标记**：每个用例记录来源需求；并按 Phase 2 分类写入 `变更类型`（新增/修改）与 `平台用例ID`（修改必填，取自基线 `caseId`；新增留空）。**删除候选不进本阶段 JSON/XMind**，仅保留在 `deprecated_cases_<时间戳>.json` 删除清单中，Phase 5.8 确认后单独处理
3. **用例写作规范**：
   - 标题：简洁直白的场景陈述（`动作 + 对象 + 条件/场景`），一眼看出测什么，不带"功能测试：验证"等前缀；禁用模糊词（"正常""正确"）
   - 语言风格：书面与口语的平衡态，不用公文词也不用口头禅；面向执行者的文本（标题/前置/步骤/预期）一律用用户可感知的界面语言或业务语言，禁止暴露错误码符号名、接口参数/响应字段名、内部机制/架构术语；需求原文用户可见处明确使用的业务术语保留原词
   - 步骤粒度：每步只做一件事，以动词开头的祈使句、指令清晰，**不加数字编号**；步骤只写操作，禁止使用"验证""检查""确认"等验证类动词
   - 预期结果：描述界面可直接观察到的具体表现，保留精确数值与文案引用，禁用"系统正常处理"等模糊描述，**不加编号**；单预期用字符串，多个并列校验点用字符串数组（脚本渲染为同一操作节点下并列的多个预期子节点），禁止把多条预期合并写进同一节点文本
   - 前置条件：必填，用自然短句列必要前提，保留 `1、2、3、` 编号便于逐项核对，不写"已处于XX状态""数据前提："等套话
   - 业务数据值泛化：实体名称（客户/产品/材料/供应商）泛化为描述性或条件式表述，手机号/金额/数量/日期等改为任意合法值或注明示例值，系统固定文案保留原文；只改数据值，不改验证目标与预期判定（详见 references/DATA-GENERALIZATION.md）
   - **字段值一律填纯文本**：`tc:`/`pc:`/`rc:`/`tag:`/`id:` 是 XMind 渲染前缀，由脚本统一添加，禁止写进 JSON 字段值（如 `"前置条件": "pc: 已登录"` 会被脚本剥离并告警）；`平台用例ID` 填纯 ID，脚本渲染为 `id:` 子节点
   - **追溯依据**：需求§/api§/SC-xxx/[待确认]/经验假设等技术追溯内容仅存 JSON 独立「追溯依据」字段，不渲染进 XMind 任何节点；「备注」字段不放追溯内容（交付 XMind 默认不产生 rc: 节点）
   - 业务规则扩充（BUSINESS-RULES.md）属于合理推断范围，不受"无编造"约束
   - 应用 `user-preferences.json` 中存储的步骤粒度、标题风格偏好
4. 将用例组织为 JSON 数组，写入 `<version>/docs/tmp/cases_<时间戳>.json`（14位 `YYYYmmddHHMMSS`）
5. 调用 `python scripts/generate_xmind.py --title "<交付物命名>" -o test-docs/<年份>/<两位数月份>/<交付物命名>.xmind -f <version>/docs/tmp/cases_<时间戳>.json` 生成 XMind 用例文档——**交付给用户手动调整的可编辑产物**，上传以它为准。年份/月份取生成日期（如 `test-docs/2026/12/`），目录不存在则先创建。交付物命名遵循「交付物命名规范」（基础名+测试用例，根节点名=文件名）；纯交付（不上传平台）时加 `--no-tags` 不渲染 tag 节点

### Phase 3.5: 【检查点3】用户在 XMind 中审查并手动调整

> 生成后先把 XMind 用例文档交付给用户。用户可直接在 XMind 里手动增删改用例，**上传以用户调整后的 XMind 为准**（Phase 5.4 解析当前 XMind，而非旧 JSON）。

#### 3.5.1 交付 XMind 并展示摘要

生成完成后，把 XMind 交付给用户并展示摘要：

```markdown
已生成 X 条用例，请在 XMind 中打开并按需手动调整：
  - XMind 用例文档（可编辑）：test-docs/<年份>/<月份>/<交付物命名>.xmind

用例摘要：
  - 模块数：X | 用例总数：X
  - 优先级分布：P1:X  P2:X  P3:X  P4:X
  - 覆盖率：XX%（未覆盖需求：N 条）

两种调整方式任选：
  1.【推荐】直接在 XMind 中增删改节点，保存后回复“调整完成”/“确认”
    请保留前缀约定：tc:/tc-P1: 用例标题、pc: 前置条件、rc: 备注、tag: 标签、id: 平台用例ID（修改用例标记，删除该节点即变为新增），步骤节点下挂预期结果
  2. 或把要改的点告诉我，我来改并重新生成 XMind

确认无误后回复“确认”/“上传”，我会解析你最终的 XMind 上传到平台。
```

#### 3.5.2 处理用户调整

| 用户动作 | 处理方式 |
|---|---|
| 回复“调整完成/确认/上传” | 视为已在 XMind 中手动改好 → 进入 Phase 4；上传时 Phase 5.4 解析**当前 XMind** |
| 口述修改点（尚未手动编辑 XMind） | 严格按描述改 JSON → 重新生成 XMind → 回到 3.5.1，循环直到确认 |
| 已手动编辑 XMind 后又口述修改 | ⚠️ **禁止用旧 JSON 重新生成**（会覆盖手动修改）；引导用户继续在 XMind 中调整，或以当前 XMind 内容为准再改 |

**权威源规则**：一旦用户手动编辑过 XMind，XMind 即唯一权威源，Phase 3 的 JSON 仅作初始草稿，不得再覆盖生成 XMind。

**循环直到用户确认**：用户回复“确认”“没问题”“上传”等肯定语后才进入 Phase 4。

### Phase 4: 更新记忆（自学习闭环）

> 完整学习规则见 [LEARNING-RULES.md](references/LEARNING-RULES.md)

1. **生成历史**：写入 `generation-history.json`（含新增/修改/复用/删除计数与覆盖率）
2. **歧义决策**：将 Phase 2.6 中用户的歧义处理决策写入 `ambiguity-decisions.json`
3. **新术语**：如解析中发现新术语，更新 `terminology.json`
4. **用户偏好**：保存默认标签等到 `user-preferences.json`
5. **质量趋势**：与历史记录对比，生成趋势摘要
6. **沉淀业务规则**：若本次需求涉及新功能类型，追加到 [BUSINESS-RULES.md](references/BUSINESS-RULES.md)
7. **基线沉淀**：项目全量用例基线已在 Phase 1.5 写入 `.memory/case-baseline.json`；本次新增/修改回写平台后，下次拉取会刷新基线；Phase 5.8 删除成功后 `ms_case_delete.py` 会即时从基线中移除已删用例
8. **知识库刷新提示**：上传完成后询问是否更新项目知识库；同意则重跑 `knowledge_build.py` 聚合（旧卡片标 stale）→ 仅蒸馏 stale 模块 → 知识审查确认后标记（见 KNOWLEDGE-BASE.md）

### Phase 5: 上传到 Mega

用户审查确认后，执行以下子流程（目标项目已在 Phase 1.5 确定，询问上传时明确提醒上传去向）：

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

校验通过后才继续执行 5.1。

#### 5.1 确定目标项目（复用 Phase 1.5）

复用 Phase 1.5 已选定的项目（拉基线与上传必须是同一项目）。仅当 Phase 1.5 降级跳过基线、尚未选项目时，才在此查询选择：
```bash
python scripts/ms.py project list
```
- 优先使用 `MEGA_PROJECT_ID` 环境变量
- 未设置则查询项目列表让用户选择（仅一个项目时直接采用）

#### 5.2 上传确认（提醒目标项目）

上传前**必须**向用户展示用例数量和目标项目，确认后再上传。**数量以当前 XMind 为准**（可先执行 5.4 解析取用例数），不要用旧 JSON 的数量：

```markdown
用例已通过审查，共 X 条（新增 A + 修改 B，以最终 XMind 为准）

⚠️ 当前用例将上传到项目「<项目名称>」(ID: <projectId>)，请确认目标项目无误
   新增走 add；修改走 update，回写该项目已有用例（caseId 来自本项目基线）

是否上传？
1. 是，上传到上述项目
2. 否，更换项目（⚠️ 修改用例的 caseId 属于当前基线项目，更换项目须回到 Phase 1.5 重新拉基线）
3. 跳过上传
```

用户确认上传后，继续执行 5.3-5.7。

#### 5.3 查询模板 ID
```bash
python scripts/ms.py functional-template list <projectId>
```

#### 5.4 格式转换（XMind → MS 导入格式）

**编写完用例后，以 XMind 用例文档为准解析为 Mega 导入格式**：即使用户直接在 XMind 中修改用例，上传内容也以 XMind 为最终版本。

```bash
python scripts/xmind_to_ms.py test-docs/<年份>/<月份>/<交付物命名>.xmind <version>/docs/tmp/tmp_import.json
```

解析规则（XMind 节点 → MS 字段）：

| XMind 节点 | 目标字段 | 规则 |
|---|---|---|
| 用例节点之上的模块层级 | `module` | **一个节点 = 一层模块**：节点内全部文字原样作为该层模块名，含 `/` 等任意字符也不拆分、不解读、不合并；层级仅由 XMind 父子关系决定，`module` 输出为逐层数组。根节点为版本/需求名占位标签，不计入 |
| `tc-P1: 用例标题` | `title` | 幂等剥离 `tc:`/`tc-P1:` 前缀，**不含编号前缀** |
| `tc-P1:` 中的优先级 | `level` | P1→P0, P2→P1, P3→P2, P4→P3；无后缀（`tc:`）按 P2 处理 |
| 用例在文档中的顺序 | `id` | 按顺序生成 TC001 并累加（仅用于 remark 前缀，非平台ID） |
| `id:平台用例ID` 子节点 | `caseId` / `changeType` | 幂等剥离 `id:` 前缀；非空→`changeType=修改`（上传走 update），缺失→`caseId=""`、`changeType=新增`（走 add） |
| `pc: 前置条件` 子节点 | `precondition` | 幂等剥离 `pc:` 前缀（兼容大小写与全角冒号），无则为 `""` |
| 步骤子节点 | `steps` | 去掉序号，按顺序提取为数组 |
| 步骤下的预期子节点 | `expected` | 去掉序号，与步骤对齐提取为数组；同一操作下并列多个预期子节点时，按顺序用换行合并为该步的一条预期文本，不丢失校验点 |
| `rc: 备注` 子节点 | `remark` | 幂等剥离 `rc:` 前缀，无则为 `""` |
| `tag:标签` 子节点 | `tags` | 剥离 `tag:` 前缀后按 `,` `，` `、` `;` 切分并去重为数组，随用例上传 |

> 备选：若需直接从 JSON 转换（不经 XMind），可用 `python scripts/convert_format.py <version>/docs/tmp/cases_<时间戳>.json <version>/docs/tmp/tmp_import.json`，两者输出格式一致。

> ⚠️ **模块名严格以 XMind 为准（硬性约束）**：解析/上传时，模块名称必须逐字照搬 XMind 中对应节点的名称——**不得额外理解语义、不得重新起名、不得合并或拆分模块、不得纠正错别字或统一措辞**。即使发现名称冗余、重复或不规范，也原样保留，一切以用户在 XMind 里的最终命名为准。此约束仅通过 `xmind_to_ms.py` 自动解析落地，禁止手工改写中间 JSON（`tmp_import.json`）里的 `module` 字段。

#### 5.5 上传（新增 add / 修改 update）
```bash
python scripts/ms_case_import.py <projectId> <templateId> <version>/docs/tmp/tmp_import.json
```

脚本按 `caseId` 自动路由：`caseId` 为空→新增（`/functional/case/add`）；非空→修改（先 `GET /functional/case/detail/{id}` 合并保留平台其它字段，再 `/functional/case/update`）。

**修改回写前置验证**：批量修改前脚本自动用第一条修改用例探测更新接口；探测失败则停止修改回写、把剩余修改用例输出到 `<version>/docs/tmp/tmp_import_pending_updates.json`（修改清单，供手动处理），新增不受影响。可先单独验证接口：
```bash
python scripts/ms_case_import.py <projectId> --probe-update <caseId>
```
若更新接口路径不同，设置 `MEGA_FUNCTIONAL_CASE_UPDATE_PATH` 后重试。

上传成功后，脚本把新建与修改的用例ID写入 `<version>/docs/tmp/tmp_import_case_ids.json`（含 `projectId / caseIds / created / updated / total`），供 5.7 关联需求使用。若输出中出现"未从响应中解析到用例ID"警告，则跳过 5.7 的自动关联，改用 `functional-case list` 手动获取。

**用例等级（P0-P3）落库**：等级通过 `customFields` 上传，字段 ID 由脚本从项目模板字段接口（`/functional/case/default/template/field/{projectId}`）动态解析，**不再硬编码**（不同项目模板字段 ID 不同，硬编码会导致等级被平台丢弃、列表不显示）。上传日志会先打印：

```
用例等级字段: fieldId=<模板字段ID> 名称=用例等级 选项=['P0', 'P1', 'P2', 'P3']
```

导入结束后脚本抽样回读用例详情并打印 `等级校验: 用例 <id> functionalPriority=<值> 期望=<值>`。出现以下情况时，先执行诊断命令核对模板字段：

```bash
python scripts/ms_case_import.py <projectId> --dump-fields
```

| 现象 | 含义与处理 |
|---|---|
| `未从项目模板字段中定位到"用例等级"字段` | 项目模板中没有名称含「等级 / 优先级 / priority / level」的字段 → 在平台模板补该字段，或用 `MEGA_FUNCTIONAL_TEMPLATE_FIELD_PATH` 指向正确接口 |
| `functionalPriority=（空）` | 字段存在但取值与选项不一致 → 按 `--dump-fields` 输出的选项标签调整（脚本已支持 `P0` / `P0-核心` / `0` 形式，选项带 `value` 时自动取其 value） |

#### 5.6 记录缓存
```bash
python scripts/ms_auto_upload.py --mark-uploaded <version>/docs/tmp/cases_<时间戳>.json
```

#### 5.7 创建需求并关联用例（上传后检查点）

上传完成后，向用户展示用例ID记录情况并询问是否创建需求：

```markdown
已上传 X 条用例（新增 A + 修改 B），用例ID已记录到 <version>/docs/tmp/tmp_import_case_ids.json

是否创建版本同名需求「<version>」并关联这些用例？
1. 是，创建需求并关联用例
2. 否，跳过
```

用户确认后，**直接执行需求创建**（不做名称查重）：
```bash
python scripts/ms_demand_create.py <projectId> <version> --case-ids-file <version>/docs/tmp/tmp_import_case_ids.json
```

处理规则：

| 脚本结果 | 动作 |
|---|---|
| 创建成功 | 展示需求ID与关联用例数 |
| 失败 | 展示错误信息，询问用户处理方式 |

> 需求只关联本次上传的增量用例（新增+修改）；最新全量用例在平台用例列表查看，不重复进需求。

#### 5.8 废弃用例删除（识别 → 用户确认 → 执行）

> 仅当 Phase 2 产出了删除清单 `deprecated_cases_<时间戳>.json` 时执行；无删除候选则跳过。删除与新增/修改上传相互独立，5.2-5.7 跳过不影响本步。

**第一步：dry-run 核对**（不发起任何删除）：
```bash
python scripts/ms_case_delete.py <projectId> <version>/docs/tmp/deprecated_cases_<时间戳>.json
```
脚本逐条回读平台详情核对用例存在性，输出待删清单（以平台当前标题为准）。

**第二步：【检查点】用户逐条确认（AskUserQuestion，硬性门禁）**：

```markdown
需求声明移除了「<被删功能>」，识别到 D 条废弃用例（整条验证目标已失效）：

| # | 用例标题 | caseId | 模块 | 需求依据 |
|---|---------|--------|------|---------|
| 1 | <平台当前标题> | <caseId> | <模块路径> | <需求原文摘录> |

另有 M 条用例仅部分步骤涉及被删功能，已按“修改”处理（随本次增量回写，不删除）。

⚠️ 删除不可恢复，目标项目「<项目名称>」(ID: <projectId>)。是否删除？
1. 是，删除全部 D 条
2. 部分删除（告知保留哪几条，其余删除）
3. 否，全部保留（仅记录清单，不删）
```

处理规则：
| 用户选择 | 动作 |
|---|---|
| 全部删除 | 执行第三步 |
| 部分删除 | 从清单中剔除用户保留的条目（另存新清单文件）后执行第三步；保留条目不得残留到下次删除 |
| 全部保留 | 跳过删除，告知清单文件位置供后续手动处理 |
| 对某条废弃判定有异议 | 回到 Phase 2 重新判定（整条废弃→删除 / 部分步骤→修改），更新清单后再确认 |

**第三步：执行删除**（仅在用户确认后）：
```bash
python scripts/ms_case_delete.py <projectId> <version>/docs/tmp/deprecated_cases_<时间戳>.json --yes
```

脚本行为：逐条调 `/functional/case/delete/{id}`；遇失败即熔断（删除不可恢复），剩余转入 `*_pending_deletes.json` 供手动处理；结果写入 `*_delete_report.json`；成功后自动从 `.memory/case-baseline.json` 移除已删用例。删除接口路径/方法可用 `MEGA_FUNCTIONAL_CASE_DELETE_PATH` / `MEGA_FUNCTIONAL_CASE_DELETE_METHOD` 覆盖（默认 `GET /functional/case/delete/{id}`，需运行时验证）。

完成后展示删除结果（成功/失败/跳过条数）；有失败时展示错误并询问处理方式。单条手动删除可用：
```bash
python scripts/ms.py functional-case delete <caseId>
```

### Phase 6: 用户反馈学习（上传后可选）

上传后用户仍可提出修改，触发修改 + 重新上传流程：

| 反馈类型 | 示例 | 动作 |
|----------|------|------|
| 纠正错误 | “这条用例逻辑不对” | 严格修改用例 + 更新文件 + 记录歧义模式 |
| 删减用例 | “P3 太多了” | 删除指定用例 + 更新文件 + 询问是否调整默认分布 |
| 功能废弃 | “这个功能下线了，对应用例删掉” | 按 PARSING-RULES 识别废弃用例（整条废弃→删除清单，部分步骤→修改），走 Phase 5.8 确认后删除 |
| 补充场景 | “还缺并发场景” | 增补用例 + 更新文件 + 记录常见遗漏 |
| 修改术语 | “这里应该叫 XXX” | 修改用例 + 询问是否写入术语表 |
| 调整步骤 | “步骤太细了” | 修改用例 + 询问是否记住粒度偏好 |

上传后调整同样以 XMind 为准：用户可直接在 XMind 中手动修改并保存，或口述由我修改；随后重新执行 Phase 5.4（解析当前 XMind → MS）+ 上传，确保 Mega 与最终 XMind 一致。⚠️ 若用户已手动编辑过 XMind，不要用旧 JSON 覆盖生成。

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
python scripts/ms.py demand list '<JSON或关键词>'
python scripts/ms.py demand get <demandId>
python scripts/ms.py demand create '<JSON>'        # 创建需求并关联用例，传参参见 ms-api.md 第9节
python scripts/ms.py demand-detail list <demandId>  # 查需求关联的用例列表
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
python scripts/ms_auto_upload.py                     # 跨所有版本，最新的未上传文件
python scripts/ms_auto_upload.py --version <version>  # 只在指定版本内定位
python scripts/ms_auto_upload.py --file <name>        # 指定文件（纯名跨版本查找）
```

2. **格式转换 + 上传 + 记录缓存**（同 Phase 5.3-5.6）：由定位到的 `cases_<时间戳>.json` 查找对应交付 XMind（新交付物在项目根 `test-docs/<年份>/<月份>/`，历史交付物可能在旧 `<version>/test-docs/`）；优先用 `xmind_to_ms.py` 显式指定用户调整后的交付 XMind 路径，仅在确无 XMind 时回退用 `convert_format.py` 直接转换该 JSON。

### Swagger / OpenAPI → 接口定义 + 接口用例

```bash
python scripts/ms.py api import-generate <projectId> <moduleId> <openapi-file-or-url>
python scripts/ms.py api batch-create <json-file>
```

---

## Workflow: 构建项目知识库（独立流程）

> 触发：用户说"构建项目知识库"、"提炼知识库"、"更新知识库"。纯本地操作，不访问平台 API。
> 完整规范（卡片模板/蒸馏规则/索引 Schema）见 [KNOWLEDGE-BASE.md](references/KNOWLEDGE-BASE.md)。

把需求点（各版本 requirements）+ 全量用例（case-baseline）蒸馏为模块知识卡片，沉淀到 `.memory/knowledge/`：

1. **K1 聚合**：`python scripts/knowledge_build.py [--project-id <id>]` → 产出 `aggregate.json`（模块分组/用例统计/需求来源清单）+ `knowledge-index.json` 骨架；前置需已有基线（没有先走 Phase 1.5）。展示规模与待蒸馏/过期卡片数
2. **K2 逐模块蒸馏**：读聚合中间件 + 需求来源**原文**，按卡片模板写 `.memory/knowledge/<cardFile>`（功能清单/需求点/业务规则/需求↔caseId 追溯/覆盖缺口/术语坑点/更新记录）；每批 ≤ 5 个模块；更新场景仅蒸馏 stale 模块
3. **K3 【检查点】知识审查**：展示卡片摘要（模块|功能数|需求点数|缺口数），用户审查确认；用户直接编辑卡片后以其版本为准
4. **K4 标记生效**：`python scripts/knowledge_build.py --mark-distilled "<模块key>"`；仅 `distilled` 卡片会被 Phase 2 加载参考

蒸馏硬性约束：只从原料提炼不编造；需求点必引版本/文件、追溯必引基线 caseId；废弃功能留痕；确认前不生效。

---

## 输出格式

### 交付物命名规范

最终交付物名 = 基础名 + 后缀，全程不加空格、不加括号：

**基础名** = 项目简称 + 版本号（VX.X.X）+ 优化主题（从需求标题/主题总结，如"数智拿单优化版本"、"核价智能体"）

| 交付物 | 命名 | 示例 |
|--------|------|------|
| XMind 用例 | 基础名 + 测试用例 | `易单来V2.3.12数智拿单优化版本测试用例.xmind` |
| 检查点五表（仅用户显式要求时） | 基础名 + 测试设计 | `易单来V2.3.12数智拿单优化版本测试设计.md` |

- **XMind 根节点名 = 交付物文件名**（不含扩展名）
- 优化主题取版本核心优化点；无法从需求总结时退回需求文件名（去扩展名）作基础名，或在 Phase 2.5 询问用户一次
- 中间产物 `cases_<时间戳>.json` 仍用 14 位时间戳命名，不适用本规范
- 同需求重新生成时覆盖同名文件

### 测试用例 JSON

| 字段 | 必填 | 说明 |
|------|------|------|
| `模块` | ✅ | 数组，**1:1 映射需求文档模块/子模块标题**（惯例最多4层：端 > 模块 > 页面 > 功能点，脚本支持至8层），见下方「模块层级规则」 |
| `用例标题` | ✅ | 简洁直白的场景陈述：`动作 + 对象 + 条件/场景`，不带"功能测试：验证"前缀 |
| `优先级` | ✅ | P1/P2/P3/P4 |
| `需求ID` | ✅ | 关联的需求标识（仅留存 JSON 供追溯，不渲染到 XMind） |
| `设计方法` | ✅ | `EP`/`BVA`/`ST`/`EG` 之一或多个（仅留存 JSON，不渲染到 XMind） |
| `前置条件` | ✅ | 纯文本，自然短句保留 `1、2、3、` 编号，脚本渲染为 `pc:` 子节点 |
| `步骤` | ✅ | `[{"操作": "...", "预期": "..."}]`，操作与预期均不带数字编号；单预期用字符串，多预期用字符串数组（渲染为并列预期子节点） |
| `备注` | ❌ | 纯文本，脚本渲染为 `rc:` 子节点；**不放技术追溯内容**，交付 XMind 默认不产生 rc: 节点 |
| `追溯依据` | ❌ | 证据专用字段（需求§/api§/SC-xxx/[待确认]/经验假设），**仅留存 JSON，不渲染任何 XMind 节点** |
| `标签` | 上传必填 | 测试端标识，如 `PC`、`APP`；纯文本或数组，脚本渲染为 `tag:` 子节点；纯 XMind 交付默认不输出（`--no-tags` 或留空），仅用户明确要求时才渲染 |
| `变更类型` | ✅ | `新增`/`修改`（基线对比结果；复用用例不输出） |
| `平台用例ID` | 修改必填 | 基线 `caseId`，脚本渲染为 `id:` 子节点；新增留空 |

**模块层级规则**（遵循「用例结构化四大原则」中的层级严格映射原则）：

模块路径必须**严格映射需求文档的章节标题层级**，每个层级对应需求文档中的实际模块名/子模块名，**不得使用通用分类（列表、新增、编辑、详情、删除、导出、导入、权限等）替代真实业务模块名**。

✅ **正确示例**（模块路径与需求文档标题一一对应）：
```json
{"模块": ["客户运距设置", "筛选条件"], "用例标题": "输入筛选条件搜索并重置客户列表"}
{"模块": ["产品量价利", "产品成本配置"], "用例标题": "按运距配置运费成本完整流程"}
```

❌ **错误示例**（使用通用分类替代真实模块名）：
```json
{"模块": ["客户运距设置", "列表"], "用例标题": "输入筛选条件搜索并重置客户列表"}
{"模块": ["产品量价利", "新增"], "用例标题": "按运距配置运费成本完整流程"}
```

> 易单来项目补充：需求文档模块划分不够细或有歧义时，以【易单来项目】任务信息表 CSV 的「缺陷分类」列作参考基准与校验来源（「模块」列实测全空勿用）；同一功能区域写法不一致时取创建/更新时间最新的记录。需求文档优先、缺陷分类兜底。

**前缀约定**：`tc:`/`pc:`/`rc:`/`tag:`/`id:` 是 XMind 渲染前缀，由 `generate_xmind.py` 统一添加，**JSON 字段值一律填纯文本**。若误带前缀，`generate_xmind.py`、`convert_format.py` 与 `xmind_to_ms.py` 会幂等剥离（兼容大小写与全角冒号）并在 stderr 告警，不会渲染出 `pc: pc: xxx`。

### 测试用例 XMind

下图为**脚本渲染结果**，`tc:`/`pc:`/`rc:`/`tag:` 前缀均由脚本添加，不属于 JSON 字段值：

```
根节点（= 交付物文件名，如"易单来V2.3.12数智拿单优化版本测试用例"）
  └── 模块（1:1 映射需求标题，惯例最多4层：端 > 模块 > 页面 > 功能点）
        └── tc-P1: 用例标题
              ├── id: 平台用例ID（仅修改用例）
              ├── pc: 1、登录端 2、进入页面 3、必要数据前提
              ├── 步骤1（祈使句操作，不带编号）
              │     ├── 预期结果1（单预期时单节点）
              │     └── 预期结果2（多预期时并列子节点，各承载一条独立预期）
              ├── rc: 备注（非必填，交付默认不产生）
              └── tag:标签（上传需要时才渲染，纯交付默认不输出）
```

**交付约定**：XMind 树中不输出需求ID/设计方法/追溯依据节点；纯交付（不上传平台）时 rc/tag 节点均不产生（`--no-tags` + 备注留空），技术追溯内容全部留在 JSON「追溯依据」字段。

---

## 脚本调用

### XMind 需求转 Markdown
```bash
python scripts/xmind_to_md.py <version>/requirements/需求功能点.xmind
```

### 拉取项目全量用例基线
```bash
python scripts/ms_case_pull.py <projectId> --version <version>
python scripts/ms_case_pull.py <projectId> --version <version> --module <模块名>   # 仅相关模块
python scripts/memory_manager.py --action read-baseline --project . --project-id <projectId>
```

### 生成 XMind
```bash
python scripts/generate_xmind.py \
  --title "<交付物命名>" \
  --output "test-docs/<年份>/<两位数月份>/<交付物命名>.xmind" \
  -f "<version>/docs/tmp/cases_<时间戳>.json"
# 纯交付（不上传平台）时加 --no-tags：不渲染 tag 节点；--title 即根节点名，须等于交付物文件名
```

### 格式转换 + 上传 + 关联需求
```bash
python scripts/xmind_to_ms.py test-docs/<年份>/<月份>/<交付物命名>.xmind <version>/docs/tmp/tmp_import.json
python scripts/ms_case_import.py <projectId> --probe-update <caseId>   # 修改回写前验证更新接口（可选）
python scripts/ms_case_import.py <projectId> <templateId> <version>/docs/tmp/tmp_import.json
python scripts/ms_auto_upload.py --mark-uploaded <version>/docs/tmp/cases_<时间戳>.json
python scripts/ms_demand_create.py <projectId> <版本号> --case-ids-file <version>/docs/tmp/tmp_import_case_ids.json
```

### 废弃用例删除（先 dry-run 核对，用户确认后才 --yes）
```bash
python scripts/ms_case_delete.py <projectId> <version>/docs/tmp/deprecated_cases_<时间戳>.json          # dry-run 预览
python scripts/ms_case_delete.py <projectId> <version>/docs/tmp/deprecated_cases_<时间戳>.json --yes    # 确认后执行
python scripts/ms.py functional-case delete <caseId>                                                    # 单条手动删除
```

### 管理记忆
```bash
python scripts/memory_manager.py --action init --project .
python scripts/memory_manager.py --action add-record --project . --data '{...}'
```

### 项目知识库（聚合 → 蒸馏 → 确认标记）
```bash
python scripts/knowledge_build.py [--project-id <id>] [--versions <v1,v2>]   # K1 聚合
python scripts/knowledge_build.py --show                                    # 索引概要
python scripts/knowledge_build.py --mark-distilled "<模块路径key>"           # K4 用户确认后标记
```

### 字段前缀规范化（共享模块）

`scripts/case_fields.py` 提供 `tc:`/`pc:`/`rc:`/`tag:` 前缀的幂等剥离、重复折叠、标签切分、用例节点识别（`is_case_title`/`extract_priority`）与格式转换助手（`convert_priority`/`strip_num`），被 `generate_xmind.py`、`convert_format.py`、`xmind_to_ms.py`、`ms_case_import.py`、`xmind_to_md.py` 共同引用。调整前缀或转换规则只需改这一处，避免多处实现漂移。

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
- JSON 字段值不得自带 `tc:`/`pc:`/`rc:`/`tag:`/`id:` 语义前缀（脚本会剥离并告警）
- P1: 10-15%, P2: 30-40%，P3 补足剩余，P4 ≤ 20%
- 覆盖率 ≥ 95%
- 不凭空编造需求中不存在的场景
- **事实与猜测分离**：每条测试点必须标注证据来源；材料没写的规则不得自行拍板，一律列入待确认表；证据仅存 JSON「追溯依据」字段，不进 XMind
- 不同设计方法产生的语义重复用例必须合并；已覆盖的验证目标不得以不同数据状态为由重复生成

### 基线与增量
- 生成前必须执行 Phase 1.5 拉取项目全量基线（除非用户同意降级为全部新增）
- 只输出并回写“新增+修改”增量；复用/不变用例不重复上传
- 修改用例必须携带平台 `caseId`；update 前先读详情合并保留其它字段，避免整条覆盖丢字段
- 更新接口不可用时回退“修改清单”（`*_pending_updates.json`）供手动处理，新增不受影响
- 拉基线与上传必须是同一项目；更换项目须重新拉基线
- 版本需求只关联本次上传的增量用例（新增+修改）；最新全量用例在平台用例列表查看，不重复进需求

### 废弃用例删除
- 仅当需求**明确声明移除**功能时才识别废弃；“需求没提到”不得推断为删除
- 整条验证目标失效 → 删除候选；仅部分步骤/预期失效 → 走修改（删步骤重编号，携 caseId 回写）；无法判定 → 询问用户
- 删除候选必须携基线真实 `caseId` + 需求原文依据，写入独立删除清单，不进 JSON/XMind 生成管线
- **先识别、用户确认后再删除**：Phase 5.8 逐条展示并经 AskUserQuestion 确认；`ms_case_delete.py` 默认 dry-run，仅确认后传 `--yes`
- 删除遇失败即熔断，剩余转 `*_pending_deletes.json`；删除成功后同步 `.memory/case-baseline.json`

### 项目知识库
- 脚本只做结构聚合，语义蒸馏由 AI 按 KNOWLEDGE-BASE.md 完成；卡片经用户审查确认（K3）后才标记生效
- 卡片内容只从需求原文与基线提炼，不编造；需求点必引版本/文件，追溯必引基线真实 caseId
- Phase 2 仅加载 `distilled` 卡片；`stale` 卡片参考时提示更新；用户手动编辑的卡片不得覆盖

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
- 每次生成均从 Phase 1 重新开始（含 Phase 1.5 拉基线），不得读取 `<version>/docs/tmp/` 中已有的 JSON 文件跳过生成步骤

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
- [KNOWLEDGE-BASE.md](references/KNOWLEDGE-BASE.md) - 项目知识库规范（卡片模板/蒸馏规则/索引）
- [BUSINESS-RULES.md](references/BUSINESS-RULES.md) - 业务测试规则
- [CHECKPOINT-ENGINE.md](references/CHECKPOINT-ENGINE.md) - 测试点结构化分析引擎（事实与猜测分离、链路排序、C01-C14 覆盖查漏）
