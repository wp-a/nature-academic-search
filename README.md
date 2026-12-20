# Academic Paper Search

[![CI](https://github.com/wp-a/nature-academic-search/actions/workflows/ci.yml/badge.svg)](https://github.com/wp-a/nature-academic-search/actions/workflows/ci.yml) [![PyPI](https://img.shields.io/pypi/v/nature-academic-search.svg)](https://pypi.org/project/nature-academic-search/) [![Python](https://img.shields.io/pypi/pyversions/nature-academic-search.svg)](https://pypi.org/project/nature-academic-search/) [![MIT](https://img.shields.io/badge/license-MIT-19765f)](LICENSE)

**简体中文** · [English](README.en.md) · [快速开始](#快速开始) · [安装](#安装) · [检索与导出](#检索与导出) · [核验结果](#核验结果)

**查到论文，还要确认你引用的就是这一篇。** 用自然语言或命令行检索多个学术库，逐项核对参考文献，追踪上下游引文，再导出到 Zotero、EndNote 或 Overleaf。

> [!TIP]
> **🚀 [WPIRONMAN AI 中转站 · 获取 API Key](https://api.wpironman.top)　｜　[WPIRONMAN Chat · 打开在线工作台](https://chat.wpironman.top)**
>
> 用中文描述课题，让模型改写英文检索式、批量初筛摘要，或打开工作台直接读 PDF。中转是可选的模型服务，不是论文来源。[配置与实战教程 →](#wpironman-科研工作台)

<picture>
  <source media="(min-width: 1px)" srcset="docs/assets/hero-audit-showcase.svg">
  <img width="100%" src="https://raw.githubusercontent.com/wp-a/nature-academic-search/main/docs/assets/hero-audit-showcase.svg" alt="引用核验示例：给 DOI 10.1038/nature14539 故意配错题名和年份。期刊 Nature 一致，Crossref 返回的却是 2015 年的 Deep learning。">
</picture>

**两篇论文都是真的，拼在一起却成了错引。** 下面故意把 *Attention Is All You Need* 的题名和年份配给 [*Deep learning* 的 DOI](https://doi.org/10.1038/nature14539)。只检查链接能否打开，会漏掉这个错误。

## 快速开始

准备好 Python 3.10+ 和 [uv](https://docs.astral.sh/uv/getting-started/installation/)，就可以直接复现。基础检索、题录核验和导出无需模型密钥。

```bash
uvx nature-academic-search verify 10.1038/nature14539 \
  --expected-title "Attention Is All You Need" \
  --expected-year 2017 --expected-journal Nature
```

| 字段 | 输入的引用 | Crossref 返回 | 判定 |
| --- | --- | --- | --- |
| 题名 | Attention Is All You Need | **Deep learning** | `mismatch` |
| 年份 | 2017 | **2015** | `mismatch` |
| 期刊 | Nature | Nature | `match` |

**看 JSON 里的 `verification.status`。** 这次返回 `mismatch`。把题名和年份改成 `Deep learning`、`2015` 再跑，同一个 DOI 就会返回 `verified`。修订参考文献前，先确认正文究竟想引用哪篇。

<details>
<summary>看实际返回的 verification 对象</summary>

```json
{
  "status": "mismatch",
  "fields": {
    "title": {
      "status": "mismatch",
      "expected": "Attention Is All You Need",
      "actual": "Deep learning"
    },
    "year": {
      "status": "mismatch",
      "expected": 2017,
      "actual": 2015
    },
    "journal": {
      "status": "match"
    }
  },
  "method": "identifier_lookup"
}
```

只传 ID 是查记录。加入 `--expected-*` 才会把查到的结果与手稿中的信息对照。命令退出码为 0 也可能有字段冲突。

</details>

## 安装

同一套检索工具有三个入口，选一个即可。使用 PubMed 或 MeSH 前，在客户端环境里把 `PUBMED_EMAIL` 设为真实联系邮箱。

<details>
<summary><strong>Codex / Claude Code</strong> · 安装 Agent Skill 和 MCP 服务</summary>

**Codex**

```bash
codex plugin marketplace add wp-a/nature-academic-search
codex plugin add nature-academic-search@wp-a-academic-tools
```

**Claude Code**

```bash
claude plugin marketplace add wp-a/nature-academic-search
claude plugin install nature-academic-search@wp-a-academic-tools
```

客户端需要能找到 `uvx`。如果插件固定的运行时版本暂不可用，可按[源码安装说明](docs/installation.md)运行仓库版本。

</details>

<details>
<summary><strong>Cursor / Claude Desktop 等</strong> · 配置 stdio MCP</summary>

把下方服务合并到客户端的 `mcpServers`，替换示例邮箱。版本号与本仓库的插件配置一致。

```json
{
  "mcpServers": {
    "nature-academic-search": {
      "command": "uvx",
      "args": ["--from", "nature-academic-search==0.3.5", "nature-academic-search-mcp"],
      "env": { "PUBMED_EMAIL": "researcher@example.com" }
    }
  }
}
```

四个工具：`search_papers` 检索候选，`get_paper_by_id` 回查记录与引文图谱，`lookup_mesh` 核对主题词，`get_citation` 生成引用格式。[参数说明](docs/usage.md)

</details>

<details>
<summary><strong>终端 / Python 项目</strong> · 独立 CLI</summary>

```bash
uv tool install nature-academic-search
nature-academic-search --version
nature-academic-search preflight
```

只想临时运行时，像上面的例子一样用 `uvx` 即可。[更多安装选项与排查](docs/installation.md) · [DeepSeek Harness](https://github.com/wp-a/dsh-academic-paper-search)

</details>

**在 Agent 里直接试：**

```text
使用 $nature-academic-search，逐条核对我给的参考文献。
列出题名、作者、年份、期刊和标识符不一致的地方，标注撤稿信号及来源。
没有 DOI 的先找候选，再按标识符回查。无法唯一确认的单独列出。
最后只把核验通过的论文导出为 BibTeX。
```

## 检索与导出

**做综述时，先看哪些库真的返回了数据。** 下面只查两个来源，每个来源取前三条：

```bash
uvx nature-academic-search search "retrieval augmented generation" \
  --sources crossref,openalex --rows 3
```

先看 `sources_succeeded`、`sources_skipped` 和 `errors`，再读候选列表。把 `search_run` 和结果一起保存，下次就能核对查询条件、去重前后数量和结果指纹。

| 你想做什么 | 从哪里开始 | 重点看什么 |
| --- | --- | --- |
| 开题，找最近的工作 | [多源检索示例](docs/examples/topic-scoping.md) | 每条记录的来源、重复项和冲突字段 |
| 从一篇种子论文扩展阅读 | [引文图谱](docs/usage.md) | 谁引用了谁、哪家库提供这条边、图谱是否截断 |
| 给综述设计 PubMed 检索式 | [MeSH 示例](docs/examples/pubmed-mesh.md) | 规范主题词、对应 ID 和补充自由词 |
| 区分在研试验和已发表论文 | [来源说明](references/source-tiers.md) | 用 `--entity-type trial` 查注册记录，保留 NCT ID |
| 送入 Zotero、EndNote 或 Overleaf | [引用格式](references/citation-files.md) | 工作流导出 RIS / BibTeX；格式转换另支持 NBIB / ENW |

<details>
<summary><strong>复制 YAML：从检索到核验，再导出 RIS 和 BibTeX</strong></summary>

把下面的内容保存为 `review.yml`。这条流程不需要大模型。

```yaml
workflow: literature-review
question: "retrieval augmented generation"
steps: [plan, search, verify, export]
search:
  entity_type: publication
  sources: [crossref, openalex]
  rows: 3
outputs: [run.json, results.json, verification.json, references.ris, references.bib]
```

```bash
uvx nature-academic-search workflow run --file review.yml --output review-01
```

第一次只生成 `plan.json`。确认来源、问题和条数后，在同一条命令末尾加 `--approve` 执行。默认只导出 `verified` 论文；如启用摘要筛选 `screen`，还要有明确的 `include` 决定。未导出的记录可在 `results.json`、`verification.json` 中复查。

已有标识符，只需下载或转换格式时用 `citation`。它不比对原始题录。详见[批量工作流](references/search-workflows.md)。

</details>

<details>
<summary><strong>哪些数据库可用？</strong></summary>

默认论文检索使用 Crossref、PubMed、arXiv、OpenAlex 和 Europe PMC。Semantic Scholar 可按需指定。ClinicalTrials.gov 单独检索试验注册。预印本和试验注册都需要与正式发表版本区分。

未连接 Google Scholar、Web of Science、Scopus、Embase、CNKI、万方。来源报错或被限流时，不能据此断定没有相关论文。

</details>

### 从一篇论文扩展到一组研究

先用 DOI 找种子论文，再查它引用了谁、后来谁引用了它。下面请求两个方向、各来源每个方向最多 5 条，默认一跳：

```bash
uvx nature-academic-search verify 10.1038/nature14539 \
  --include-relations --relation both --rows 5
```

在 `citation_graph.edges` 看引用方向和 `observed_by`，再看 `truncated` 和 `errors`。某个来源不提供被引数据，不能推断这篇论文没有被引用。

### 三个真实案例

| [开题检索](docs/examples/topic-scoping.md) | [引用核验](docs/examples/citation-verification.md) | [MeSH 主题词](docs/examples/pubmed-mesh.md) |
| --- | --- | --- |
| [![检索结果和来源状态](docs/assets/academic-search-topic-scoping.png)](docs/examples/topic-scoping.md) | [![DOI 和题名冲突记录](docs/assets/academic-search-citation-verification.png)](docs/examples/citation-verification.md) | [![MeSH 规范词与起始检索式](docs/assets/academic-search-pubmed-mesh.png)](docs/examples/pubmed-mesh.md) |

## 核验结果

| `verification.status` | 含义 | 处理建议 |
| --- | --- | --- |
| `verified` | 本次比对的字段相符 | 回到原文，确认它支持你引用的论点 |
| `mismatch` | 至少一个字段冲突 | 对照 `expected` 与 `actual`，查清哪条信息填错 |
| `manual_needed` | 字段缺失或无法自动核对 | 查正式版本、出版社记录或补齐标识符 |
| `not_found` | 此次按标识符未找到记录 | 检查录入、版本与来源，暂缓引用 |
| `retracted` | 检测到撤稿、撤回或相关通知信号 | 暂停引用，查看通知指向的具体论文 |

**字段冲突和撤稿信号可能同时出现。** 0.3.5 中，顶层状态优先显示 `mismatch`，还要看 `verification.retracted` 和可用的 `retraction_details`。未检出信号不代表所有来源都确认未撤稿。[查看逐条核验案例](docs/examples/citation-verification.md)

## WPIRONMAN 科研工作台

**手里只有一个中文课题，怎么把它变成一份可复查的文献清单？** 用 [WPIRONMAN AI 中转站](https://api.wpironman.top) 让模型改写查询、分批读摘要，再由学术数据库核对题录。拿到候选论文后，可以在 [WPIRONMAN Chat](https://chat.wpironman.top) 继续比较研究方法、审阅 PDF、整理综述提纲。

### 接入中转站

1. 打开 **[WPIRONMAN AI 控制台 →](https://api.wpironman.top)**，创建 API Key，选一个当前可用的模型，记下模型 ID。
2. 在本地终端设置下面四项。若你还在编辑器里写论文，可在支持自定义 OpenAI 兼容端点的客户端里使用同一 Base URL，按模型选择相应协议。
3. 运行示例，检查返回的 `query_translation.english_query` 和 `keywords`。如果返回了 `mesh_terms`，它们只是候选词，正式使用前还要用 `lookup_mesh` 核对。

```bash
export ACADEMIC_SEARCH_LLM_BASE_URL=https://api.wpironman.top/v1
export ACADEMIC_SEARCH_LLM_API_KEY="替换为你的密钥"
export ACADEMIC_SEARCH_LLM_MODEL="替换为模型ID"
export ACADEMIC_SEARCH_LLM_PROTOCOL=responses_http

uvx nature-academic-search search "证据在长文本中的位置如何影响问答准确率" \
  --translate --sources crossref,openalex --rows 5
```

### 批量初筛摘要

在上面的 `review.yml` 中替换 `question` 和 `steps`，新增 `screening`，保留原有的来源和导出设置：

```yaml
question: "证据在长文本中的位置如何影响问答准确率"
steps: [plan, translate, search, verify, screen, export]
screening:
  batch_size: 15
  include: "比较证据位置并报告问答指标的研究"
  exclude: "只报告最大输入长度、没有位置对照的研究"
```

用新输出目录运行。打开 `screening.csv` 复核纳入、排除和待定记录，再对照 `verification.json` 查看字段冲突。启用初筛时，默认同时满足 `verified` 和 `include` 的论文才会导出。中转服务不可用时，待定记录不会被当作已通过。

### 直接在浏览器里读论文

**[打开 WPIRONMAN Chat →](https://chat.wpironman.top)**，选择支持文件的模型，上传允许分享的 PDF 或粘贴摘要。把下面这段话连同材料一起发过去：

```text
把这些研究整理成一张表：任务、模型、上下文长度、证据位置、
控制变量、指标、限制。每项标出依据来自哪篇论文、哪一页或哪一句。
没有报告的写“未报告”，不要从摘要猜测实验细节。
最后指出，哪些研究能区分输入长度的影响和证据位置的影响？
```

[工作台使用指南](https://www.wpironman.top/2026/07/wpironman-chat-launch-guide/) · [中转配置与协议](docs/usage.md) · [用 AI Paper Writing 写相关工作](https://github.com/wp-a/ai-paper-writing)

## 实战教程

| 从哪里开始 | 能学到什么 |
| --- | --- |
| [开题检索](https://www.wpironman.top/2026/07/academic-search-topic-scoping-workflow/) | 从研究问题拆出关键词，保留每个来源的搜索记录 |
| [识别 AI 错引](https://www.wpironman.top/2026/07/academic-search-hallucinated-citation-check/) | 用 DOI、PMID 回查题名、作者和出版年份 |
| [PubMed 与 MeSH](https://www.wpironman.top/2026/07/pubmed-mesh-search-workflow/) | 把规范主题词和自由词组合成可复用的检索式 |
| [可复现的综述工作流](https://www.wpironman.top/2026/07/academic-paper-search-reproducible-literature-search/) | 从初筛到题录导出，留存可供合作者复查的记录 |

**继续使用 WPIRONMAN**　[获取 API Key](https://api.wpironman.top) · [打开在线工作台](https://chat.wpironman.top) · [更多科研 Skills](https://www.wpironman.top/skills/)

---

[安装与排查](docs/installation.md) · [CLI 与 MCP 指南](docs/usage.md) · [Skill](SKILL.md) · [维护手册](docs/maintenance.md) · [博客教程](https://www.wpironman.top/2026/07/academic-paper-search-reproducible-literature-search/) · [反馈问题](https://github.com/wp-a/nature-academic-search/issues)

Academic Paper Search 的包名为 `nature-academic-search`。项目覆盖多个学科，与 Nature Portfolio 无官方关联。

[MIT License](LICENSE) · [引用本项目](CITATION.cff) · [TensorBlock MCP Server Directory](https://tensorblock.co/mcp/servers/github-wp-a-nature-academic-search-24b4493d)
