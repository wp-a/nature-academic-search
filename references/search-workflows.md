# 检索工作流

## 1. 先定义实体与范围

先确认研究概念、日期范围、文献类型、结果数量、语言和是否接受预印本。再确认目标实体：

- 论文与预印本：`entity_type="publication"`（默认）。
- ClinicalTrials.gov 试验注册：`entity_type="trial"`。

两种实体分开检索、分开报告，禁止只凭相同题名合并。

## 2. 构造查询

1. 把问题拆成人群/系统、干预或暴露、比较、结局、方法和排除项。
2. 为每个概念建立同义词组。
3. 生物医学主题先用 `lookup_mesh` 核验 MeSH，再组合题名/摘要自由词。
4. 含汉字的问题不要整句丢给英文元数据源。先抽出拉丁词（如 AI），用 `lookup_mesh` 或英文同义词构成检索式；`search_run.query_analysis.mesh_required` 为 true 时必须披露这一步。本地 `ranking` 会对中文双字和英文词分别打分，但不能把中文查询翻译成 MeSH。
5. 保存人类可读的原查询。PubMed 字段语法不能原样复制给其他来源。
6. 只在用户要求或范围需要时添加日期、类型和语言过滤。

### 2.1 统一过滤与排序

`search_papers` 接受统一的 `filters` 对象：

```json
{
  "date_from": "2022-01-01",
  "date_to": "2024-12-31",
  "language": "en",
  "author": "Jane Doe",
  "document_type": ["journal-article"],
  "identifiers": ["10.1000/example"]
}
```

系统会把日期、作者、语言和文献类型翻译到各源的原生表达：CrossRef 使用 publication
date、author 和 type；PubMed 使用 Date/Author/Language/Publication Type 字段；OpenAlex
使用 publication date、language、author.search 和 type；Europe PMC 使用 FIRST_PDATE、
LANGUAGE、AUTHOR、PUB_TYPE；arXiv 使用已有的 submittedDate 范围。源不支持或返回字段不足时，
本地过滤仍会严格执行；缺失必要字段的记录不会假装命中。`identifiers` 始终在合并后按强标识符
过滤。

传入 `ranking="relevance"` 会使用固定 `score_version` 的本地算法：题名、摘要、主题词的
权重固定，精确标识符命中优先，最后按 `record_id` 稳定打破平分。传入 filters 而省略 ranking
默认启用该排序；`ranking="none"` 保留过滤后的来源顺序。`ranking_score` 仅代表检索相关性，
不得当作证据质量或引用真实性。`search_run.filters`、`search_run.ranking` 和
`search_run.source_translation` 应与 `run.json` 一起保存。

## 2.2 引文图谱扩展

对一篇已解析的 publication 使用 `get_paper_by_id` 时，可通过
`include_relations=true` 获取上下游 citation graph：

```json
{
  "id": "10.1000/example",
  "include_relations": true,
  "relation": "both",
  "depth": 1,
  "rows": 20,
  "relation_sources": ["openalex", "crossref", "pubmed", "europe_pmc", "semantic_scholar"]
}
```

`references` 表示种子指向其参考文献，`cited_by` 表示引用者指向种子；图中边统一采用
`citing → cited`。默认一跳，二跳必须显式设置 `depth=2`，并受节点/边预算约束。输出中的
`observed_by` 用于合并不同源看到的同一条边，`sources_skipped` 与 `errors` 必须原样保留。
Crossref/Europe PMC 只提供 references 的源不能被解释为“没有 incoming 引用”；arXiv 目前
只用于节点与标识符。图谱描述关系结构，不是证据质量或因果性判断。

## 2.3 声明式科研工作流

需要重复执行计划、检索、核验、筛选和导出时，使用本地 YAML runner：

```yaml
workflow: literature-review
question: "generative AI medical education"
steps: [plan, search, verify, export]
search:
  entity_type: publication
  sources: [crossref, pubmed, arxiv, openalex, europe_pmc]
  rows: 20
outputs: [run.json, results.json, verification.json, screening.csv, references.ris, report.md]
```

`nature-academic-search workflow run --file review.yml --output artifacts` 只生成 `plan.json`；
加 `--approve` 才会访问学术源。`question` 直接作为搜索查询，先将中文主题拆成英文关键词；
没有独立的 `search.query` 字段。`0.3.1` 起，`verify` 默认按候选强标识符回查，比较已有字段，
区分 `verified`、`mismatch`、`not_found` 与 `manual_needed`；来源失败不会当成论文不存在。
`fields` 列出实际比较的字段，`lookup_id` / `lookup_id_type` 记录回查入口。合并记录中某些
附加 ID 无法由该来源提供时，列入 `unchecked_identifiers`，不影响已经匹配的书目字段；
但未匹配的 DOI / PMID 不写入 RIS。缺失主要回查标识符仍需人工处理。搜索作者列表末尾
的 `et al.` 是截断提示，不作为作者核验或导出。

以上流程不需要模型，默认导出仅纳入 `verified` 论文。需要摘要级筛选时使用
`steps: [plan, search, verify, screen, export]`，并配置模型入口。有 `screen` 时还要求明确的
`include`；`exclude`、`pending_manual`、缺失或无效决定均不导出。模型不可用时保留待人工
处理项，不会绕过筛选。省略 `verify` 不会自动核验，省略 `screen` 才是仅按核验导出的路径。
`screening.csv` 为输出记录，重跑不会导入手工修改。trial 保留在 JSON，不作为论文 RIS 导出。

完整运行保存 workflow run ID、审批边界、source status、模型步骤状态、错误和
`exported_count`。每次独立检索使用新输出目录，保留原始候选和未导出原因。

WPIRONMAN 通过 OpenAI-compatible 普通 HTTP 作为可选模型层：设置
`ACADEMIC_SEARCH_LLM_BASE_URL`、`ACADEMIC_SEARCH_LLM_API_KEY`、`ACADEMIC_SEARCH_LLM_MODEL`、
`ACADEMIC_SEARCH_LLM_PROTOCOL=responses_http`。配置后 runner 支持将中文 `question`
自动改写为英文检索式（或 CLI `search --translate`）以及分批执行 `screen` 初筛；`plan.json`
根据 YAML 本地生成，模型不替代学术源。在 `outputs` 中加入 `references.bib` 可同步导出 BibTeX。
默认仅传标题、摘要、标识符和用户批准的元数据。模型步骤失败标记为 `skipped`，检索和核验继续，
待人工筛选项不导出。全文只有在 `privacy.allow_full_text: true` 时允许上传。

模型入口：[WPIRONMAN AI 中转控制台](https://api.wpironman.top) · [WPIRONMAN Chat 工作台](https://chat.wpironman.top)。

## 3. 选择来源

论文检索省略 `sources` 时默认查询 `crossref`、`pubmed`、`arxiv`、`openalex`、
`europe_pmc`。范围明确时可显式传入子集；显式三源调用保持三源，不会静默扩展。

`semantic_scholar` 有两种使用方式：

- 显式搜索：`sources=["semantic_scholar"]`；
- 去重后富化：`enrich=["semantic_scholar"]`。

富化只使用 DOI、PMID、arXiv 等强标识符。没有强 ID 的记录进入 `sources_skipped`，不做题名推测。

试验注册使用 `search_papers(..., entity_type="trial")`，默认只查询 `clinicaltrials_gov`。
publication 与 trial 源混用会被拒绝。

## 4. 检查部分成功

每次调用都检查：

- `sources_queried`：实际尝试的来源；
- `sources_succeeded`：有效响应，包括零结果；
- `sources_skipped`：未执行的富化及原因；
- `errors`：请求失败来源；
- `raw_result_count` / `result_count`：去重前后数量；
- `source_meta`：来源级速率、成本或版本元数据。

保留成功记录，只重试失败来源。不要因为代码中存在适配器，就声称该来源在本次被查询。

每次成功运行还会返回 `search_run`。保存完整 JSON 响应作为 `run.json`，至少保留
`run_id`、UTC 时间、请求来源、去重前后数量和 `result_fingerprint`。每条最终记录的
`record_id` 用于跨次运行比较，不替代 DOI、PMID 或来源 URL。

## 5. 去重与冲突

先按同一 `entity_type` 内的 DOI、PMID、PMCID、arXiv、OpenAlex、Semantic Scholar 或 NCT ID
合并，再使用标准化题名与年份作为弱回退。保留 `sources`、`source_records` 和 `conflicts`；
不得用一个来源的冲突值静默覆盖另一个来源。

引用次数保留 `citation_counts` 和 `citation_count_source`。不同来源计数不相加；排序时必须注明采用的来源。

## 6. 核验与引用

对进入论文、建议或导出的记录：

1. **有强标识符时**：直接用 `get_paper_by_id` 解析 DOI、PMID、PMCID、arXiv、OpenAlex 或 Semantic Scholar ID，并传入 `expected`。
2. **缺少 DOI / 强标识符时（初稿纯文本参考文献）**：严禁把搜索结果列表里的相似标题直接当成“已核验”。必须先用 `search_papers`（结合题名核心词 + `filters={"author": ..., "date_from": ...}` + `ranking="relevance"`）定位候选记录的强标识符，再对该强标识符调用 `get_paper_by_id(expected={...})` 执行二次字段级回查；若无唯一高置信候选则归入 `manual_needed`。
3. 比较题名（自动兼容连字符/复合词如 `AI-assisted` ↔ `AI assisted`、`fine-tuning` ↔ `finetuning`）、首位作者、期刊（兼容 NLM / ISO-4 标准缩写如 `Nat. Med.` ↔ `Nature Medicine`，但拒绝把子刊冒充主刊）、年份和标识符。
4. 标记五种状态：`verified`、`retracted`、`mismatch`、`not_found` 或 `manual_needed`：
   - 若 CrossRef（Retraction Watch `updated-by` / `is-retracted-by`）、PubMed（`Retracted Publication` / `RetractionIn`）或 OpenAlex（`is_retracted`）显示论文已撤稿，且书目字段吻合，状态标为 `retracted`（并附带 `retraction: true` 与 `retraction_details`）；若借用撤稿 DOI 伪造了其他题名/作者，则标为 `mismatch` 且保留 `retracted: true`。
5. 有 DOI 且状态为 `verified` 时，`get_citation` 优先使用 CrossRef 格式化；无 DOI 时返回基础引用并标明 `metadata_source`；`retracted` 撤稿论文不得生成推荐引用。
6. NCT 是试验注册，不生成论文引用；其关联 PMID 需作为论文另行解析。

`get_paper_by_id` 可以接收 `expected` 元数据并返回字段级状态。只有 `verified` 记录才能
默认进入已核验引用集合；`retracted`、`mismatch`、`not_found` 和 `manual_needed` 必须保留在单独的
告警或待处理清单中。

## 7. 结果报告

报告原始及修订查询、检索日期和截止日期、纳入/排除规则、来源状态、唯一结果、标识符、
来源追踪、指标来源与核验状态。分开列出正式论文、预印本、trial 和未解决记录。

本项目未连接 Google Scholar、Web of Science、Scopus、Embase、CNKI、万方；需要这些数据库时明确提示人工或机构检索。
