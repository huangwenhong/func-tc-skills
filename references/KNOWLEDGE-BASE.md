# 项目知识库规范

把**需求点（各版本 requirements）+ 全量用例（case-baseline）**蒸馏为可复用的项目知识，
沉淀在项目根 `.memory/knowledge/`（跨版本共享），供后续生成直接参考。

> 分工：`knowledge_build.py` 只做**结构聚合**（分组/统计/来源清单）；**语义提炼**（功能归纳、
> 需求点摘要、业务规则、覆盖缺口）由 AI 按本规范完成；卡片经**用户审查确认**后才进入生成参考。

## 目录结构

```
.memory/knowledge/
├── aggregate.json         # 聚合中间件（脚本重建，AI 蒸馏输入，非权威）
├── knowledge-index.json   # 模块索引：模块 → 卡片文件/状态/stale（脚本维护）
├── 订单_导出.md           # 模块知识卡片（AI 蒸馏 + 用户确认，权威源）
├── 登录.md
└── ...
```

- 卡片文件名由索引 `modules.<key>.cardFile` 给出（模块路径 key 非法字符转 `_`），**不得自行改名**
- 模块路径 key = 基线 `module` 数组以 `/` 连接；根模块为 `(根)`
- `aggregate.json` 可随时重建；卡片与索引状态不被聚合覆盖（已确认卡片保留，基线更新后标 `stale`）

## 索引 Schema（knowledge-index.json）

```json
{
  "updatedAt": "ISO datetime",
  "baselinePulledAt": "ISO datetime",
  "requirementSourceCount": 6,
  "versions": ["v2.3.6", "v2.4.0"],
  "modules": {
    "订单/导出": {
      "cardFile": "订单_导出.md",
      "caseCount": 12,
      "levels": {"P1": 3, "P2": 6, "P3": 3},
      "status": "pending | distilled",
      "distilledAt": "ISO datetime | null",
      "stale": false
    }
  }
}
```

| 字段 | 说明 |
|------|------|
| `status` | `pending` 待蒸馏/待确认；`distilled` 用户已确认，生成可参考 |
| `stale` | 基线拉取时间晚于 `distilledAt` → 卡片可能过期，参考时提示更新 |
| `caseCount`/`levels` | 该模块基线用例规模与等级分布（聚合统计） |

## 模块知识卡片模板

```markdown
# <模块路径>

> 蒸馏于 <ISO datetime> | 基线 <baselinePulledAt> | 需求来源 <version/file 列表>

## 模块概述
<2-4 句：模块职责、边界、与其它模块的关系>

## 功能清单
| 功能 | 说明 | 需求来源 | 状态 |
|------|------|---------|------|
| 区间导出 | 按日期范围导出订单 | v2.3.6/requirement.md §3.2 | 已废弃（v2.4.0 移除） |

## 需求点
| 需求ID | 摘要 | 版本来源 | 原文摘录 |
|--------|------|---------|---------|
| REQ_012 | 导出上限 1 万行 | v2.3.6/requirement.md | "单次导出不超过10000行" |

## 业务规则
- <规则条目：约束/联动/默认值，注明来源（需求原文或 BUSINESS-RULES 沉淀）>

## 需求 ↔ 用例追溯
| 需求ID | 用例 caseId | 用例标题 | 等级 |
|--------|------------|---------|------|
| REQ_012 | 910052... | 导出超过1万行拦截 | P2 |

**覆盖缺口**：<有需求点但基线无用例的列表；无则写"无">

## 术语与坑点
- <术语：来自 terminology.json 与本模块需求原文>
- <坑点：来自 ambiguity-decisions.json 中本模块的历史歧义决策>

## 更新记录
- <ISO datetime> 初版蒸馏（来源版本：...）
- <ISO datetime> v2.4.0 增量：区间导出废弃，移除相关需求点与追溯
```

## 蒸馏规则（硬性）

1. **只从原料提炼，不编造**：功能/需求点/规则必须能对应到 `aggregate.json` 的需求来源原文或基线用例；推断性内容标注"推断"
2. **来源必引**：需求点带 `版本/文件`（必要时章节），追溯带基线真实 `caseId`；两者缺一不得写入卡片
3. **废弃留痕**：被后续版本移除的功能在功能清单标"已废弃（<版本> 移除）"，需求点与追溯同步移除，更新记录留痕——知识库保留演进历史，不是只存现状
4. **覆盖缺口显式化**：需求点无对应用例即列入缺口，供下次生成优先补齐
5. **坑点复用**：本模块历史歧义决策（ambiguity-decisions）蒸馏为坑点，避免重复踩坑/重复询问
6. **粒度**：一模块一卡片；模块用例 > 80 条或需求点 > 40 个时按子模块拆卡片（索引 key 用子模块路径）
7. **确认前不生效**：卡片写入后索引仍为 `pending`；用户审查确认后才 `--mark-distilled`，Phase 2 只加载 `distilled` 卡片

## Workflow: 构建/更新项目知识库（独立流程）

> 触发：用户说"构建项目知识库"、"提炼知识库"、"更新知识库"。纯本地操作，不访问平台 API。

### K1 聚合

```bash
python scripts/knowledge_build.py [--project-id <id>] [--versions <v1,v2>]
```

- 前置：项目根已有 `.memory/case-baseline.json`（没有则先走 Phase 1.5 拉基线）
- 展示聚合规模：模块 X | 用例 Y | 需求来源 Z 份 | 待蒸馏/过期卡片数
- 更新场景：仅 `stale` 模块需要重蒸馏，其余卡片不动

### K2 逐模块蒸馏

- 读 `aggregate.json` 对应模块 + 需求来源**原文**（headings/reqIds 只是定位线索，摘要必须读原文）
- 按卡片模板写入 `.memory/knowledge/<cardFile>`；更新场景保留旧卡片的更新记录并追加本次变更
- 模块多时按批次蒸馏（每批 ≤ 5 个模块），批间展示进度

### K3 【检查点】知识审查

展示卡片摘要（模块 | 功能数 | 需求点数 | 覆盖缺口数 | 坑点数），用户打开卡片审查：
- 确认 → K4 标记
- 口述修改 → 改卡片后回到 K3
- 用户直接编辑卡片文件 → 以用户版本为准，不得覆盖

### K4 标记生效

```bash
python scripts/knowledge_build.py --mark-distilled "<模块路径key>"   # 逐模块
python scripts/knowledge_build.py --show                            # 查看索引概要
```

## 与生成流程的衔接

- **Phase 2 加载**：读 `knowledge-index.json`，加载相关模块 `distilled` 卡片 → 功能清单/业务规则/坑点直接复用，追溯表辅助基线匹配；`stale` 卡片参考时提示"知识库可能过期，建议更新"
- **Phase 4 刷新提示**：版本上传完成后提示"是否更新项目知识库"；同意则重跑 K1（标 stale）→ 仅蒸馏 stale 模块 → K3/K4
- **覆盖率互证**：卡片覆盖缺口与 Phase 2.8 未覆盖需求互相校验，缺口优先生成