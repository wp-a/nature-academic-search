---
name: nature-academic-search
description: >-
  Use when users ask to 找文献、做文献检索、查论文、查临床试验、核验引用、排查撤稿论文、去重文献、设计
  PubMed/MeSH 检索式、追踪上下游引文、解析 DOI/PMID/PMCID/arXiv/OpenAlex/Semantic Scholar/NCT ID，
  或导出 RIS、BibTeX、NBIB、ENW；also use for multi-source academic literature search,
  anti-hallucination & retraction citation verification, citation graphs, trial registration search,
  auditable research workflows, or official wp-a/nature-academic-search & DeepSeek Harness MCP setup.
---

# Academic Paper Search

官方运行时：`nature-academic-search`（PyPI / FastMCP 四工具 + CLI，仓库 `wp-a/nature-academic-search`）。遇到连接异常或客户端旧版命令差异时，先运行 `nature-academic-search preflight` 或 `--help` 自检。

## 什么时候触发

用户提到找文献、文献检索、引用核验、撤稿排查、引文图谱、MeSH、PubMed、预印本、临床试验、RIS/BibTeX
或 DOI/PMID/PMCID/arXiv/OpenAlex/Semantic Scholar/NCT 时触发本 skill。目标是论文时使用
`entity_type="publication"`；目标是注册试验时使用 `entity_type="trial"`，两者不能按题名合并。

## 任务路由

以下工具路由以实际工具输出为准；适配器存在不代表本次已经查询。

| 用户目标 | 入口 | 执行要求 |
|---|---|---|
| 找文献、综述前期检索 | `search_papers` | 按源检索、去重，报告 `sources_queried` / `sources_succeeded` / `sources_skipped` / `errors` |
| 核验有 ID 引用 | `get_paper_by_id` + `expected` | 输出字段级 `verified`、`retracted`、`mismatch`、`not_found` 或 `manual_needed` |
| 核验无 DOI/无 ID 引用 | `search_papers` → `get_paper_by_id(expected=...)` | 先带 `author`/`date_from` 定位候选强 ID，再强制回查 `expected`；无唯一匹配标 `manual_needed` |
| 追踪上下游引文 | `get_paper_by_id(include_relations=true)` | 多源并发拉取；默认 `depth=1`，二跳显式 `depth=2`，保留图谱边和来源缺口 |
| 构建 PubMed 检索式 | `lookup_mesh` | 先核对 MeSH 词和 ID，再组合自由词；不要凭空猜主题词 |
| 生成单条引用 | `get_citation` | 只格式化已解析且非撤稿论文；NCT 注册不生成论文引用 |
| 批量导出或自动化 | CLI `citation` / `workflow` | 保留 `run.json`、核验状态和人工待处理清单 |

客户端可能给工具名添加 MCP 前缀（如 DeepSeek Harness 的 `dsh-academic-paper-search` 映射为 `mcp__academic_search__*`）；核心工具固定为四个，不要假设额外的论文工具。

## 最小成功路径

1. 中文问题先 `lookup_mesh` 或写出英文检索式；`search_run.query_analysis.mesh_required`
   为 true 时不得跳过。不要把中文整句直接当已核验检索。
2. `search_papers`（建议 `ranking="relevance"`）；必须报告
   `sources_queried` / `sources_succeeded` / `sources_skipped` / `errors`。
3. 对拟引用记录（通常先 3 条）调用 `get_paper_by_id` + `expected`（无 ID 引用必须先检索拿到候选强 ID 再回查，绝不能只看搜索题名相似就当作已核验）。
4. 按 `verified` / `retracted` / `mismatch` / `not_found` / `manual_needed` 分组交付；`retracted`（已撤稿论文）必须亮红牌警示并披露 `retraction_details`，严禁静默推荐或导出。

正确：`lookup_mesh("medical education")` →
`search_papers("generative AI medical education", ranking="relevance")` →
对 DOI 做 `expected` 核验并拦截 `mismatch` / `retracted`。
错误：只调用 `search_papers("生成式AI医学教育")`，并把返回题名当作已核验参考文献。

## 来源与边界

- 默认论文源：`crossref`、`pubmed`、`arxiv`、`openalex`、`europe_pmc`。
- `semantic_scholar` 用于显式搜索、`enrich` 或图谱；富化优先使用 DOI、PMID、arXiv 等强标识符。
- OpenAlex 提供跨学科 references / cited_by 与撤稿标记；PubMed 提供生物医学双向引文与 `Retracted Publication` 标记。
- Crossref 提供 references 与 Retraction Watch 撤稿更新；Europe PMC 提供 references；arXiv 只作为预印本节点与版本线索。
- `clinicaltrials_gov` 只服务 `entity_type="trial"`，不是论文数据库。
- 未连接 Google Scholar、Web of Science、Scopus、Embase、CNKI、万方，不得声称覆盖这些来源。

源失败、限流、缺少强标识符或不支持某方向时，保留成功结果并记录缺口；不能把未查询到解释成没有关系。

## 引文图谱契约

调用 `get_paper_by_id` 时可传 `include_relations=true`、`relation`（`references` / `cited_by` / `both`）、`depth`（1 或 2）、`rows`、`relation_sources`。输出 `citation_graph` 必须保留：
- `nodes`（合并后的 publication 节点与来源记录）与 `edges`（统一 `citing → cited`，含 `relation` 与 `observed_by`）；
- `sources_queried`、`sources_succeeded`、`sources_skipped`、`errors`、`truncated`、`truncation_reason`、`depth_completed`。
图谱仅用于关系导航和审计，不代表证据质量、因果关系或影响力评分。

## 标准执行顺序与批量工作流

1. 明确主题、人群/系统、干预、结局、日期、文献类型、预印本政策和实体类型；含中文问题先转 MeSH 或英文检索式。
2. 调用 `search_papers`，保存原查询、请求源和 `search_run`，按强标识符去重，弱题名匹配保留 `conflicts`。
3. 调用 `get_paper_by_id` + `expected` 逐项核对题名（兼容连字符/复合词）、作者、年份、期刊（兼容 NLM/ISO-4 标准缩写，但严禁把子刊缩成主刊）及撤稿状态。
4. 按 `verified`、`retracted`、`mismatch`、`not_found`、`manual_needed`、`preprint`、`trial` 分组交付；未核验或已撤稿记录严禁静默导出。
5. 批量任务使用 `workflow`：先生成 `plan.json`，获批后运行并留存 `run.json`、`results.json`、`verification.json`、`screening.csv`、`references.ris`（或 `.bib`）及可选 `graph.json`。导出默认仅放行 `verified`（含 `screen` 时还须 `include`）；来源无法佐证的附加 ID 列入 `unchecked_identifiers`，不写入 RIS。`citation` CLI 仅做格式下载转换，不替代 `expected` 核验。

## WPIRONMAN 中转

WPIRONMAN 是可选的 OpenAI-compatible 模型入口（[控制台](https://api.wpironman.top) ·
[在线工作台](https://chat.wpironman.top)），用于 CLI `--translate` / workflow `translate` 中文课题改写和 `screen` 摘要分批初筛；它不是论文来源或引用验证器。配置 `ACADEMIC_SEARCH_LLM_BASE_URL`、`ACADEMIC_SEARCH_LLM_API_KEY`、`ACADEMIC_SEARCH_LLM_MODEL`、`ACADEMIC_SEARCH_LLM_PROTOCOL=responses_http`。默认仅发送标题、摘要和获准元数据，全文须显式设置 `privacy.allow_full_text: true`；密钥严禁写入日志，中转异常时模型步骤标为 `skipped`，检索与核验继续。

## 结果契约

每次成功的 `search_papers` 返回 `search_run`（含 `run_id`、UTC 时间、请求参数、去重前后数量和 `result_fingerprint`）。每条记录保留稳定 `record_id`、`sources`、`source_records`、`conflicts`、`citation_counts` 和 `citation_count_source`，不得合成无来源的“总引用数”。
统一 `filters` 支持日期、语言、作者、文献类型和强标识符；`ranking`（`relevance` / `none`）按英文词边界与中文双字打分，写入 `ranking_score`、`ranking_reasons` 和 `score_version`；中文查询在 `query_analysis` 给出 `contains_cjk`、`latin_terms`、`cjk_terms` 和 `mesh_required`。

详见：[检索工作流](references/search-workflows.md) · [来源分层](references/source-tiers.md) · [引用文件](references/citation-files.md)

## 证据规则

- 不编造元数据、摘要、引用次数、标识符、开放获取状态、全文结论或试验结果。
- 不把预印本描述为同行评审论文，不把 trial 注册描述为已发表研究，不放行 `retracted` 撤稿论文。
- 不因为来源适配器存在就声称它本次已查询；以实际 `sources_queried` 为准。
