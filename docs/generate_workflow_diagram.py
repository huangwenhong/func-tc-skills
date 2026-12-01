# -*- coding: utf-8 -*-
"""重绘 test-case Skill 工作流程图（竖版 · 基线优先 + 增量回写 + 废弃清理）。

仅文档产物生成器，非 skill 运行逻辑。运行：python docs/generate_workflow_diagram.py
输出：docs/test-case-workflow.png（相对脚本自身目录，与 cwd 无关）。
布局：左侧主流程纵向（上→下）+ 右侧参考子流程面板。
依赖：Pillow + 系统中文字体（msyh）。
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

FONT = 'C:/Windows/Fonts/msyh.ttc'
FONTB = 'C:/Windows/Fonts/msyhbd.ttc'
OUT = Path(__file__).resolve().parent / 'test-case-workflow.png'
def f(size, bold=False):
    return ImageFont.truetype(FONTB if bold else FONT, size)

W = 1610
MX, MW = 70, 900          # main column
SX, SW = 1010, 560        # side column
PAD = 18
TITLE_LH, BODY_LH = 36, 28
SIDE_TITLE_LH, SIDE_BODY_LH = 32, 25
GAP = 46

SCHEMES = {
    'gray':  ('#5b7a9d', '#eef2f7', '#33475b'),
    'blue':  ('#2f6fd0', '#eaf1fb', '#1f5fbf'),
    'red':   ('#d0342c', '#fdecea', '#c0271f'),
    'green': ('#2e9e44', '#eaf6ec', '#1f7a33'),
    'purple':('#8a4fd0', '#f3edfb', '#6f35b5'),
    'orange':('#e09112', '#fdf6e3', '#b57708'),
    'teal':  ('#0f8b8d', '#e6f6f6', '#0f7f81'),
    'amber': ('#d9a013', '#fdf8e7', '#a97a0a'),
}

img = Image.new('RGB', (W, 3400), '#f7f8fa')
d = ImageDraw.Draw(img)

def wrap(text, font, maxw):
    lines, cur = [], ''
    for ch in text:
        if font.getlength(cur + ch) <= maxw:
            cur += ch
        else:
            lines.append(cur); cur = ch
    if cur:
        lines.append(cur)
    return lines or ['']

def box(x, y, w, title, lines, scheme, tsize=25, bsize=19, tlh=TITLE_LH, blh=BODY_LH, badge=None):
    border, fill, tcol = SCHEMES[scheme]
    bf, tf = f(bsize), f(tsize, True)
    wl = []
    for ln in lines:
        wl += wrap(ln, bf, w - 2 * PAD)
    h = PAD * 2 + tlh + 6 + blh * len(wl)
    d.rounded_rectangle([x, y, x + w, y + h], radius=10, outline=border, fill=fill, width=2)
    d.text((x + PAD, y + PAD - 4), title, font=tf, fill=tcol)
    if badge:
        bw = f(15, True).getlength(badge) + 16
        d.rounded_rectangle([x + w - bw - 12, y + PAD - 2, x + w - 12, y + PAD + 22], radius=6, fill=border)
        d.text((x + w - bw - 4, y + PAD), badge, font=f(15, True), fill='#ffffff')
    ty = y + PAD + tlh + 6
    for ln in wl:
        d.text((x + PAD, ty), ln, font=bf, fill='#3c4653')
        ty += blh
    return y + h

def arrow(x, y1, y2):
    d.line([x, y1, x, y2 - 8], fill='#9aa7b5', width=3)
    d.polygon([(x - 7, y2 - 10), (x + 7, y2 - 10), (x, y2)], fill='#9aa7b5')

# header
d.text((60, 36), 'test-case Skill 工作流程图', font=f(40, True), fill='#1c2733')
d.text((60, 96), '需求 → 拉基线 → 对比分类（含废弃识别）→ 生成增量 → 人工审查 → 记忆沉淀 → add/update 回写 → 需求关联（增量）→ 确认后删除废弃 → 反馈闭环', font=f(20), fill='#5a6673')
d.text((1010, 44), 'Skill 覆盖：基线 · 生成 · 上传 · 删除 · 知识库 · 查询 · 评审 · 缺陷', font=f(17), fill='#8a94a0')
d.line([60, 140, W - 40, 140], fill='#d7dce2', width=2)

MAIN = [
    ('gray', '用户触发', ['生成测试用例 / 上传用例 / 初始化 / 查询评审'], None),
    ('gray', 'Phase 0 · 初始化（首次运行，可选）', ['· 生成 .env（已存在则跳过）、.memory/ 项目经验库'], None),
    ('gray', 'Phase 0.5 · 创建版本目录', ['· 询问版本号（如 v2.3.6）', '· 建 <version>/requirements · test-docs · docs/tmp'], None),
    ('blue', 'Phase 1 · 读取需求', ['· requirements/*.xmind → xmind_to_md.py → .md', '· 读全部 .md + 图片（多模态输入）'], None),
    ('teal', '【检查点0】Phase 1.5 · 确认并拉取全量基线', [
        '· 校验 .env → 确定项目（5.1 复用）→ AskUser 确认拉取',
        '· ms_case_pull.py 分页拉全量 + 逐条详情 → 归一化基线',
        '· 沉淀 .memory/case-baseline.json + baseline_*.json/索引',
        '· 降级（跳过基线）= 全部按新增生成、不产出修改'], '新增'),
    ('blue', 'Phase 2 · 解析需求 + 基线对比', [
        '· 加载记忆 + 基线按相关模块 narrowing；提取需求ID/结构',
        '· 测试设计叠加 EP→BVA→ST→EG；去重（含与基线重复）',
        '· 正向分类：复用(不输出) / 修改(带caseId) / 新增',
        '· 反向识别废弃：需求明确删功能时，整条失效→删除清单',
        '  deprecated_cases_*.json；仅部分步骤失效→走修改',
        '· 歧义检测 · 覆盖率预计算（复用/修改/新增均计入）'], None),
    ('red', '检查点① · 解析确认（2.5 / 2.6）', ['· 只在发现异常时询问；标签（PC/APP）全程仅此问一次', '· 关键歧义决策 → ambiguity-decisions.json'], None),
    ('red', '检查点② · 质量门禁（2.8）', ['· 覆盖率≥95% · P1 10-15% · P2 30-40% · 无编造/无重复', '· 新增/修改/复用统计 + 废弃候选数 · 修改均携带平台 caseId'], None),
    ('green', 'Phase 3 · 生成增量用例', ['· 写 变更类型(新增/修改) + 平台用例ID(修改必填)', '· cases_<时间戳>.json → generate_xmind.py', '· 修改用例渲染 id:<平台ID> 子节点 → testcases_*.xmind', '· 删除候选不进 JSON/XMind，仅留在删除清单待 5.8 确认'], None),
    ('green', '检查点③ · XMind 人工审查（3.5）', ['· 用户直接在 XMind 增删改（tc/pc/rc/tag/id 约定）', '· 确认后 XMind 成为唯一权威源；删 id 节点即修改变新增'], None),
    ('purple', 'Phase 4 · 更新记忆（自学习闭环）', ['· generation-history · ambiguity-decisions · terminology', '· user-preferences · BUSINESS-RULES；基线已在 1.5 沉淀'], None),
    ('orange', 'Phase 5 · 上传 Mega（新增 add / 修改 update）', [
        '· 5.0 校验 .env · 5.1 复用 1.5 项目 · 5.2 确认上传去向',
        '· 5.3 查模板 · 5.4 xmind_to_ms.py（输出 caseId/changeType）',
        '· 5.5 按 caseId 路由 add/update；先 probe 验证 update 接口',
        '· 新建/修改用例ID写入 tmp_import_case_ids.json',
        '· 5.6 记录缓存 · 5.7 建版本同名需求并关联本次增量用例'], None),
    ('red', '【检查点】Phase 5.8 · 废弃用例删除（有删除清单时）', [
        '· 先 dry-run：ms_case_delete.py 逐条回读 detail 核对，不删',
        '· AskUser 逐条确认（标题+caseId+需求依据）：全删/部分删/保留',
        '· 确认后 --yes 执行 GET /functional/case/delete/{id}',
        '· 遇失败即熔断 → *_pending_deletes.json；成功后同步基线'], '新增'),
    ('teal', 'Phase 6 · 用户反馈学习（可选）', ['· 纠正 / 删减 / 补充 / 术语 / 步骤粒度 / 功能废弃', '· 改 XMind → 重跑 5.4 + 5.5 保持平台与 XMind 一致'], None),
    ('gray', '产出', ['平台用例（新增+修改，含等级）+ 需求关联 + 废弃清理 + 记忆/基线沉淀'], None),
]

y = 170
pos = {}
cx = MX + MW // 2
for i, (scheme, title, lines, badge) in enumerate(MAIN):
    if i:
        arrow(cx, y, y + GAP)
        y += GAP
    bottom = box(MX, y, MW, title, lines, scheme, badge=badge)
    pos[title] = (y, bottom)
    y = bottom

# feedback loop: Phase6 -> 检查点③
p6 = pos['Phase 6 · 用户反馈学习（可选）']
cp3 = pos['检查点③ · XMind 人工审查（3.5）']
lx = 30
y6 = (p6[0] + p6[1]) // 2
y3 = (cp3[0] + cp3[1]) // 2
d.line([MX, y6, lx, y6], fill='#159a9c', width=3)
d.line([lx, y6, lx, y3], fill='#159a9c', width=3)
d.line([lx, y3, MX - 8, y3], fill='#159a9c', width=3)
d.polygon([(MX - 10, y3 - 7), (MX - 10, y3 + 7), (MX, y3)], fill='#159a9c')
lab = Image.new('RGBA', (200, 30), (0, 0, 0, 0))
ld = ImageDraw.Draw(lab)
ld.text((0, 0), '修改后重传', font=f(16, True), fill='#0f7f81')
lab = lab.rotate(90, expand=True)
img.paste(lab, (6, (y6 + y3) // 2 - 100), lab)

# side panels
SIDE = [
    ('teal', '基线拉取与沉淀（Phase 1.5）', [
        'ms_case_pull.py <projectId> --version <v>',
        '① POST /functional/case/page 分页拉全量',
        '② GET /functional/case/detail/{id} 取步骤/前置/标签',
        '③ module tree 还原逐层模块名',
        '④ 写 baseline_*.json + baseline_index_*.json',
        '⑤ 刷新 .memory/case-baseline.json（按 projectId）',
        '--module 仅相关模块 · --no-detail 快速模式'], '新增'),
    ('orange', '增量回写 add / update（Phase 5.5）', [
        'caseId 空 → POST /functional/case/add（新增）',
        'caseId 非空 → 先 GET detail 合并保留其它字段',
        '  再 POST /functional/case/update（修改）',
        '--probe-update <caseId> 原内容回写验证接口',
        'MEGA_FUNCTIONAL_CASE_UPDATE_PATH 可覆盖路径',
        '接口不可用 → 停止修改回写，输出 *_pending_updates.json',
        '  （修改清单供手动处理），新增不受影响'], '新增'),
    ('orange', '需求关联（Phase 5.7）', [
        'ms_demand_create.py <projectId> <version> --case-ids-file …',
        'selectIds = 本次新增+修改用例ID（*_case_ids.json）',
        'totalCount = 用例列表查询总数（非 selectIds 条数）',
        '不做名称查重；最新全量用例在用例列表查看',
        'ID解析警告 → 跳过自动关联，functional-case list 手动获取'], None),
    ('red', '废弃用例删除（Phase 5.8）', [
        '识别：需求明确声明移除才启动；“没提到”≠删除',
        '整条验证目标失效 → 删除清单（caseId+需求依据）',
        '仅部分步骤失效 → 走修改（删步骤重编号回写）',
        'ms_case_delete.py <projectId> <清单> 默认 dry-run',
        '用户确认后 --yes → GET /functional/case/delete/{id}',
        'DELETE_PATH / DELETE_METHOD 环境变量可覆盖',
        '遇失败即熔断 → *_pending_deletes.json 供手动处理',
        '结果 *_delete_report.json · 成功后同步基线',
        '单条：ms.py functional-case delete <caseId>'], '新增'),
    ('amber', '子流程 · 用例等级（P0-P3）落库', [
        '① GET /functional/case/default/template/field/{projectId}',
        '② 关键字匹配：用例等级 / 优先级 / level',
        '③ 排除字段分组与选项对象，优先取带选项的叶子字段',
        '④ P0-P3 映射为模板选项 value（无 value 则沿用文本）',
        '⑤ customFields:[{fieldId,value}] 随用例上传',
        '⑥ 回读 detail.functionalPriority 校验是否落库',
        '× 定位失败 → 兜底 fieldId + warning + --dump-fields 排查'], None),
    ('blue', '独立流程 · 查询与评审', [
        'ms.py project list / functional-module list',
        'ms.py functional-case list "<关键词>"',
        'ms.py reviewed-summary <projectId> → 已评审/未评审/缺陷数',
        'ms.py case-report · case-report-md <projectId> <caseId>',
        'ms.py demand list · demand-detail list <demandId>'], None),
    ('purple', '独立流程 · 项目知识库（K1-K4）', [
        '触发：构建/更新项目知识库（纯本地，不访问平台）',
        'K1 knowledge_build.py 聚合基线+各版本 requirements',
        '  → aggregate.json + knowledge-index.json 骨架',
        'K2 AI 逐模块蒸馏卡片（必读需求原文，不编造）',
        '  功能/需求点/规则/追溯/缺口/坑点 → .memory/knowledge/',
        'K3 用户审查确认 → K4 --mark-distilled 标记生效',
        'Phase 2 仅加载 distilled 卡片；stale 提示更新',
        '版本上传后增量刷新过期卡片'], '新增'),
    ('gray', '产物与目录约定', [
        '.env · .memory/            项目根，跨版本共享',
        '.memory/case-baseline.json  项目全量用例基线',
        '<version>/requirements/     需求文档 + 图片',
        '<version>/test-docs/        XMind 用例（可编辑）',
        '<version>/docs/tmp/         中间 JSON + 基线 + 导入/删除清单',
        '<version>/.upload_cache.json 已上传记录'], None),
]
sy = 170
for scheme, title, lines, badge in SIDE:
    sy = box(SX, sy, SW, title, lines, scheme, tsize=22, bsize=17,
             tlh=SIDE_TITLE_LH, blh=SIDE_BODY_LH, badge=badge) + 30

H = max(y, sy) + 60
img = img.crop((0, 0, W, H))
img.save(OUT)
print('saved', OUT, img.size)