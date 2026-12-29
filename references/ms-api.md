# Mega API 参考（混合模式版）

## 1. 推荐策略

推荐采用三段式：

1. **本地生成 JSON 草稿**
2. **AI 模型增强草稿**
3. **批量写入 Mega**

## 2. 真实鉴权

请求头：

```http
accessKey: <AK>
signature: <动态签名>
```

## 3. 功能用例混合流程

### 生成草稿

```bash
./scripts/ms.sh functional-case generate <projectId> <moduleId> <templateId> <requirement-file>
```

### AI 增强模板

```text
references/ai-functional-case-prompt.md
```

### 批量写入

```bash
./scripts/ms.sh functional-case batch-create <json-file>
```

## 4. 接口定义 / 接口用例混合流程

### 生成草稿 bundle

```bash
./scripts/ms.sh api import-generate <projectId> <moduleId> <openapi-file-or-url>
```

### AI 增强模板

```text
references/ai-api-bundle-prompt.md
```

### 批量写入

```bash
./scripts/ms.sh api batch-create <json-file>
```

## 5. 当前本地生成能力

### 功能用例
- 主流程
- 异常场景
- 边界场景
- 基础优先级 / 标签

### 接口用例
- 成功场景（200）
- 必填缺失（400）
- 边界场景（200）
- example/schema 自动带值
- 基础状态码断言自动挂载

## 6. 查询辅助接口

- `POST /system/organization/list`
- `GET /project/list/options/{organizationId}`
- `GET /functional/case/module/tree/{projectId}`
- `GET /functional/case/default/template/field/{projectId}`
- `POST /api/definition/module/tree`

## 7. 功能用例评审相关接口

已确认可用的 case-management 评审相关接口包括：

- `POST /functional/case/review/page`
  - 从**功能用例视角**查询它参与过哪些评审
  - 适合回答：某条用例有没有被评审过
- `POST /case/review/page`
  - 查询项目下评审单列表
  - 返回 `reviewedCount / unReviewCount / underReviewedCount / passCount / unPassCount`
- `GET /case/review/detail/{id}`
  - 查询单个评审单详情
- `POST /case/review/detail/page`
  - 查询某评审单下已关联的功能用例列表
  - 每条记录包含 `status / myStatus / reviewers / reviewNames`
- `GET /case/review/module/tree/{projectId}`
  - 查询评审模块树
- `GET /case/review/user-option/{projectId}`
  - 查询具备评审权限的用户列表
- `GET /case/review/detail/reviewer/status/{reviewId}/{caseId}`
- `GET /case/review/detail/reviewer/status/total/{reviewId}/{caseId}`
  - 查询单条用例在评审中的人和状态汇总
- `GET /review/functional/case/get/list/{reviewId}/{caseId}`
  - 查询单条用例在某次评审中的评审历史

## 8. 如何判断“哪些用例被评审过”

推荐两种口径：

### 口径 A：功能用例维度（最适合用户问答）

对项目下每条功能用例调用：

- `POST /functional/case/review/page`
- `GET /functional/case/detail/{id}`

其中：

- `functional/case/review/page` 用于判断该用例是否参与过评审
- `functional/case/detail/{id}` 返回详情字段，可直接读取：
  - `bugCount`：该用例关联的缺陷数量
  - `caseReviewCount`：该用例关联的评审数量
  - `testPlanCount`：该用例关联的测试计划数量

若 `functional/case/review/page` 返回列表非空，则该用例**被评审过**；否则可视为**未被评审过**。

### 口径 B：评审单维度

先查：

- `POST /case/review/page`

再对每个评审单查：

- `POST /case/review/detail/page`

可以得到“某个评审单里有哪些用例、每条用例当前评审状态”。

## 9. 需求管理接口（demand）

- `POST /case/demand/page` — 需求分页列表（支持 `keyword / projectId / organizationId`）
- `GET /case/demand/detail/{id}` — 需求详情
- `POST /case/demand/detail/page` — 需求关联的用例分页列表（必传 `demandId`）
- `POST /case/demand/associate` — 给已存在需求追加/更新关联用例（2026-12-29 实测可用）：传 `demandId`、`projectId` 以及与 add 同构的 `demandAssociateCaseRequest`；`selectIds` 传**关联后的完整用例ID列表**（实测覆盖语义：68 旧 + 2 新 = 70 条，返回 `code=100200`，回读需求 `caseCount=70`）
- `POST /case/demand/add` — 创建需求并关联用例，传参结构：

```json
{
    "projectId": "<项目ID>",
    "name": "<版本号，如 v2.4.0>",
    "moduleId": "root",
    "description": "",
    "demandAssociateCaseRequest": {
        "excludeIds": [],
        "selectIds": ["<用例ID>", "<用例ID>"],
        "selectAll": false,
        "moduleIds": [],
        "refId": "",
        "sourceType": "FUNCTIONAL",
        "projectId": "<项目ID>",
        "totalCount": "<用例列表查询总数>",
        "condition": {
            "keyword": "",
            "filter": {},
            "viewId": "",
            "combineSearch": {
                "searchMode": "AND",
                "conditions": []
            }
        }
    }
}
```

关键字段说明：

| 字段 | 说明 |
|---|---|
| `name` | 需求名称，**传版本号**（如 `v2.4.0`） |
| `moduleId` | 需求模块，顶层用 `root` |
| `demandAssociateCaseRequest.selectIds` | 要关联的**用例ID列表**（功能用例） |
| `demandAssociateCaseRequest.selectAll` | 是否全选（与 `condition` 筛选条件配合使用） |
| `demandAssociateCaseRequest.sourceType` | 用例来源，功能用例为 `FUNCTIONAL` |
| `demandAssociateCaseRequest.totalCount` | **用例列表查询总数**（`/functional/case/page` 的 `$.data.total`），不是 `selectIds` 条数 |
| `demandAssociateCaseRequest.projectId` | 与外层 `projectId` 相同，需重复传 |
| `demandAssociateCaseRequest.condition` | 全选模式下的筛选条件，按 `selectIds` 关联时可全部留空 |

CLI 用法：

```bash
./scripts/ms.sh demand create '<上述JSON>'
./scripts/ms.sh demand list
./scripts/ms.sh demand get <demand-id>
./scripts/ms.sh demand-detail list <demand-id>
```

> `name` 传版本号；`totalCount` 传用例列表查询总数（如 selectIds 10 条、列表总数 73 时传 73）。

> `ms.py demand create` 会自动注入 `projectId`/`organizationId`（未显式传时）。
> 用例ID获取方式：`/functional/case/add` 上传成功响应的 `$.data.id` 即用例ID（已确认，`ms_case_import.py` 上传后自动写入 `*_case_ids.json`）；也可用 `functional-case list` 查询。

推荐用封装脚本（直接创建，不做名称查重）：

```bash
# 用例ID来自 ms_case_import.py 上传后生成的 *_case_ids.json（本次上传的新增+修改增量）
python scripts/ms_demand_create.py <projectId> <版本号> --case-ids-file <version>/docs/tmp/tmp_import_case_ids.json
```

> 需求只关联本次上传的增量用例（新增+修改）；最新全量用例在平台用例列表查看，不重复进需求。

## 10. 功能用例基线拉取与增量回写

### 拉取全量基线（分页）
- `POST /functional/case/page` — 功能用例分页列表，body `{current, pageSize, projectId, organizationId}`，返回 `data.list` / `data.total`
- 逐页累加直到 `len(list) >= total`；`ms_case_pull.py` 已封装（pageSize=100）
- `GET /functional/case/detail/{id}` — 用例详情，关键字段：
  - `name`（标题）、`moduleId` / `moduleName`（模块）、`functionalPriority`（等级 P0-P3）
  - `prerequisite`（前置）、`steps`（JSON 字符串 `[{num,desc,result}]`）、`tags`（数组）
  - `remark` / `description`（备注）、`customFields`（自定义字段，含等级）
- `GET /functional/case/module/tree/{projectId}` — 模块树，用于把 `moduleId` 还原为逐层模块名

### 增量回写（新增 add / 修改 update / 废弃 delete）
- 新增：`POST /functional/case/add`（multipart，`request=@json`），响应 `$.data.id` 即新用例ID
- 修改：`POST /functional/case/update`（multipart，body 含平台 `id`）
  - ⚠️ **该接口需运行时验证**：不同 Mega 实例路径/报文可能不同，用 `MEGA_FUNCTIONAL_CASE_UPDATE_PATH` 覆盖
  - 验证：`python scripts/ms_case_import.py <projectId> --probe-update <caseId>`（原内容回写探测）
  - **合并保留**：update 前先 `GET detail`，保留平台其它 `customFields`/`description`/附件等，只覆盖 name/steps/prerequisite/remark/tags/moduleId/等级，避免整条覆盖丢字段
  - 兜底：更新接口不可用时，`ms_case_import.py` 停止修改回写并输出 `*_pending_updates.json`（修改清单），新增不受影响
- 删除：`GET /functional/case/delete/{id}`（默认路径/方法，需运行时验证）
  - 仅用于需求**明确声明移除**功能后的废弃用例清理；整条验证目标失效才删，仅部分步骤失效走 update
  - 路径/方法可用 `MEGA_FUNCTIONAL_CASE_DELETE_PATH` / `MEGA_FUNCTIONAL_CASE_DELETE_METHOD` 覆盖（路径不含 `{id}` 时以 JSON body 传 `id`/`projectId`）
  - 封装：`python scripts/ms_case_delete.py <projectId> <deprecated_cases.json>` 默认 dry-run（逐条回读 detail 核对，不删）；用户确认后加 `--yes` 执行；遇失败即熔断，剩余转 `*_pending_deletes.json`；结果写 `*_delete_report.json`；成功后同步 `.memory/case-baseline.json`
  - 单条：`python scripts/ms.py functional-case delete <caseId>`

### 变更类型贯穿管线
- 生成 JSON：`变更类型`(新增/修改) + `平台用例ID`(修改必填)
- XMind：修改用例带 `id:<平台用例ID>` 子节点
- `xmind_to_ms.py` / `convert_format.py` 输出 `caseId` + `changeType`；`ms_case_import.py` 按 `caseId` 路由 add/update
- 删除候选**不进** JSON/XMind 管线：单独输出 `deprecated_cases_<ts>.json`（caseId/module/title/level/reason，见 PARSING-RULES.md），经 SKILL.md Phase 5.8 用户确认后由 `ms_case_delete.py` 执行

## 11. 当前限制

- 更细粒度 JSONPath 断言仍建议由 AI 增强阶段补充
- 当前本地生成仍以稳定、可落库为优先
