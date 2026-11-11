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
| **用例审查** | **Phase 3.5** | **交付 XMind，用户在 XMind 中手动调整后确认；上传以调整后的 XMind 为准** |
| 上传确认 | Phase 5.2 | 展示目标项目，询问是否上传 |
| 需求关联确认 | Phase 5.7 | 询问是否创建版本同名需求并关联用例 |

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
□ 字段值为纯文本（`用例标题`/`前置条件`/`备注`/`标签` 不以 tc:/pc:/rc:/tag: 开头）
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
   - **字段值一律填纯文本**：`tc:`/`pc:`/`rc:`/`tag:` 是 XMind 渲染前缀，由脚本统一添加，禁止写进 JSON 字段值（如 `"前置条件": "pc: 已登录"` 会被脚本剥离并告警）
   - 业务规则扩充（BUSINESS-RULES.md）属于合理推断范围，不受"无编造"约束
   - 应用 `user-preferences.json` 中存储的步骤粒度、标题风格偏好
4. 将用例组织为 JSON 数组，写入 `<version>/docs/tmp/cases_<时间戳>.json`（14位 `YYYYmmddHHMMSS`）
5. 调用 `python scripts/generate_xmind.py -o <version>/test-docs/testcases_<时间戳>.xmind -f <version>/docs/tmp/cases_<时间戳>.json` 生成 XMind 用例文档——**交付给用户手动调整的可编辑产物**，上传以它为准

### Phase 3.5: 【检查点3】用户在 XMind 中审查并手动调整

> 生成后先把 XMind 用例文档交付给用户。用户可直接在 XMind 里手动增删改用例，**上传以用户调整后的 XMind 为准**（Phase 5.4 解析当前 XMind，而非旧 JSON）。

#### 3.5.1 交付 XMind 并展示摘要

生成完成后，把 XMind 交付给用户并展示摘要：

```markdown
已生成 X 条用例，请在 XMind 中打开并按需手动调整：
  - XMind 用例文档（可编辑）：<version>/test-docs/testcases_<时间戳>.xmind

用例摘要：
  - 模块数：X | 用例总数：X
  - 优先级分布：P1:X  P2:X  P3:X  P4:X
  - 覆盖率：XX%（未覆盖需求：N 条）

两种调整方式任选：
  1.【推荐】直接在 XMind 中增删改节点，保存后回复“调整完成”/“确认”
    请保留前缀约定：tc:/tc-P1: 用例标题、pc: 前置条件、rc: 备注、tag: 标签，步骤节点下挂预期结果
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

1. **生成历史**：写入 `generation-history.json`
2. **歧义决策**：将 Phase 2.6 中用户的歧义处理决策写入 `ambiguity-decisions.json`
3. **新术语**：如解析中发现新术语，更新 `terminology.json`
4. **用户偏好**：保存默认标签等到 `user-preferences.json`
5. **质量趋势**：与历史记录对比，生成趋势摘要
6. **沉淀业务规则**：若本次需求涉及新功能类型，追加到 [BUSINESS-RULES.md](references/BUSINESS-RULES.md)

### Phase 5: 上传到 Mega

用户审查确认后，执行以下子流程（先确定目标项目，询问上传时明确提醒上传去向）：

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

#### 5.1 确定目标项目
```bash
python scripts/ms.py project list
```
- 优先使用 `MEGA_PROJECT_ID` 环境变量
- 未设置则查询项目列表让用户选择（仅一个项目时直接采用）

#### 5.2 上传确认（提醒目标项目）

上传前**必须**向用户展示用例数量和目标项目，确认后再上传。**数量以当前 XMind 为准**（可先执行 5.4 解析取用例数），不要用旧 JSON 的数量：

```markdown
用例已通过审查，共 X 条（以最终 XMind 为准）

⚠️ 当前用例将上传到项目「<项目名称>」(ID: <projectId>)，请确认目标项目无误

是否上传？
1. 是，上传到上述项目
2. 否，更换项目（回到 5.1 重新选择）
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
python scripts/xmind_to_ms.py <version>/test-docs/testcases_<时间戳>.xmind <version>/docs/tmp/tmp_import.json
```

解析规则（XMind 节点 → MS 字段）：

| XMind 节点 | 目标字段 | 规则 |
|---|---|---|
| 用例节点之上的模块层级 | `module` | **一个节点 = 一层模块**：节点内全部文字原样作为该层模块名，含 `/` 等任意字符也不拆分、不解读、不合并；层级仅由 XMind 父子关系决定，`module` 输出为逐层数组。根节点为版本/需求名占位标签，不计入 |
| `tc-P1: 用例标题` | `title` | 幂等剥离 `tc:`/`tc-P1:` 前缀，**不含编号前缀** |
| `tc-P1:` 中的优先级 | `level` | P1→P0, P2→P1, P3→P2, P4→P3；无后缀（`tc:`）按 P2 处理 |
| 用例在文档中的顺序 | `id` | 按顺序生成 TC001 并累加 |
| `pc: 前置条件` 子节点 | `precondition` | 幂等剥离 `pc:` 前缀（兼容大小写与全角冒号），无则为 `""` |
| 步骤子节点 | `steps` | 去掉序号，按顺序提取为数组 |
| 步骤下的预期子节点 | `expected` | 去掉序号，与步骤对齐提取为数组 |
| `rc: 备注` 子节点 | `remark` | 幂等剥离 `rc:` 前缀，无则为 `""` |
| `tag:标签` 子节点 | `tags` | 剥离 `tag:` 前缀后按 `,` `，` `、` `;` 切分并去重为数组，随用例上传 |

> 备选：若需直接从 JSON 转换（不经 XMind），可用 `python scripts/convert_format.py <version>/docs/tmp/cases_<时间戳>.json <version>/docs/tmp/tmp_import.json`，两者输出格式一致。

> ⚠️ **模块名严格以 XMind 为准（硬性约束）**：解析/上传时，模块名称必须逐字照搬 XMind 中对应节点的名称——**不得额外理解语义、不得重新起名、不得合并或拆分模块、不得纠正错别字或统一措辞**。即使发现名称冗余、重复或不规范，也原样保留，一切以用户在 XMind 里的最终命名为准。此约束仅通过 `xmind_to_ms.py` 自动解析落地，禁止手工改写中间 JSON（`tmp_import.json`）里的 `module` 字段。

#### 5.5 上传
```bash
python scripts/ms_case_import.py <projectId> <templateId> <version>/docs/tmp/tmp_import.json
```

上传成功后，脚本自动从响应的 `$.data.id` 提取用例ID（已确认），写入 `<version>/docs/tmp/tmp_import_case_ids.json`（含 `projectId / caseIds / total`），供 5.7 关联需求使用。若输出中出现"未从响应中解析到用例ID"警告，则跳过 5.7 的自动关联，改用 `functional-case list` 手动获取。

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
已上传 X 条用例，用例ID已记录到 <version>/docs/tmp/tmp_import_case_ids.json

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

### Phase 6: 用户反馈学习（上传后可选）

上传后用户仍可提出修改，触发修改 + 重新上传流程：

| 反馈类型 | 示例 | 动作 |
|----------|------|------|
| 纠正错误 | “这条用例逻辑不对” | 严格修改用例 + 更新文件 + 记录歧义模式 |
| 删减用例 | “P3 太多了” | 删除指定用例 + 更新文件 + 询问是否调整默认分布 |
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

2. **格式转换 + 上传 + 记录缓存**（同 Phase 5.3-5.6）：由定位到的 `cases_<时间戳>.json` 推导同名 XMind `<version>/test-docs/testcases_<时间戳>.xmind` 执行 XMind → MS 转换；若无对应 XMind，则回退用 `convert_format.py` 直接转换该 JSON。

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
| `前置条件` | ❌ | 纯文本，脚本渲染为 `pc:` 子节点 |
| `步骤` | ✅ | `[{"操作": "1. ...", "预期": "1. ..."}]` |
| `备注` | ❌ | 纯文本，脚本渲染为 `rc:` 子节点 |
| `标签` | ✅ | 测试端标识，如 `PC`、`APP`；纯文本（逗号分隔）或数组，脚本渲染为 `tag:` 子节点 |

**模块分组规则**：末级目录按**功能区域**归类（列表、新增、编辑、详情、删除、导出、导入、权限），不以单个功能点命名。

**前缀约定**：`tc:`/`pc:`/`rc:`/`tag:` 是 XMind 渲染前缀，由 `generate_xmind.py` 统一添加，**JSON 字段值一律填纯文本**。若误带前缀，`generate_xmind.py`、`convert_format.py` 与 `xmind_to_ms.py` 会幂等剥离（兼容大小写与全角冒号）并在 stderr 告警，不会渲染出 `pc: pc: xxx`。

### 测试用例 XMind

下图为**脚本渲染结果**，`tc:`/`pc:`/`rc:`/`tag:` 前缀均由脚本添加，不属于 JSON 字段值：

```
根节点（项目名称）
  └── 模块（最多8层）
        └── tc-P1: 用例标题
              ├── pc: 前置条件（非必填）
              ├── 步骤1
              │     └── 预期结果1
              ├── rc: 备注（非必填）
              └── tag:标签1,标签2（非必填）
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

### 格式转换 + 上传 + 关联需求
```bash
python scripts/xmind_to_ms.py <version>/test-docs/testcases_<时间戳>.xmind <version>/docs/tmp/tmp_import.json
python scripts/ms_case_import.py <projectId> <templateId> <version>/docs/tmp/tmp_import.json
python scripts/ms_auto_upload.py --mark-uploaded <version>/docs/tmp/cases_<时间戳>.json
python scripts/ms_demand_create.py <projectId> <版本号> --case-ids-file <version>/docs/tmp/tmp_import_case_ids.json
```

### 管理记忆
```bash
python scripts/memory_manager.py --action init --project .
python scripts/memory_manager.py --action add-record --project . --data '{...}'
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
- JSON 字段值不得自带 `tc:`/`pc:`/`rc:`/`tag:` 语义前缀（脚本会剥离并告警）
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
