# Academic Paper Search

**面向科研写作与文献综述的 AI 多源文献检索、防幻觉引用核验与引文导出工具（MCP Server + Agent Skill + CLI）**

用中文描述课题，跨 **CrossRef、PubMed、arXiv、OpenAlex、Europe PMC、Semantic Scholar、ClinicalTrials.gov** 七大权威数据源找论文、核对 MeSH 主题词、拦截 AI 编造的虚假/张冠李戴参考文献，一键导出 **Zotero / EndNote / Overleaf (RIS, BibTeX, NBIB, ENW)** 可复查文件。

[![CI](https://github.com/wp-a/nature-academic-search/actions/workflows/ci.yml/badge.svg)](https://github.com/wp-a/nature-academic-search/actions/workflows/ci.yml) [![PyPI](https://img.shields.io/pypi/v/nature-academic-search.svg)](https://pypi.org/project/nature-academic-search/) [![Downloads](https://img.shields.io/pypi/dm/nature-academic-search.svg)](https://pypi.org/project/nature-academic-search/) [![Python](https://img.shields.io/pypi/pyversions/nature-academic-search.svg)](https://pypi.org/project/nature-academic-search/) [![License](https://img.shields.io/github/license/wp-a/nature-academic-search.svg)](LICENSE) [![GitHub stars](https://img.shields.io/github/stars/wp-a/nature-academic-search?style=social)](https://github.com/wp-a/nature-academic-search/stargazers)

**简体中文** · [English](README.en.md) · [快速开始](#30-秒快速开始) · [为什么需要它](#为什么不用普通-ai-直接找文献) · [实测案例](#实测案例与六个高频场景) · [终端与批量工作流](#终端与批量工作流) · [配套模型中转](#配套科研模型服务可选wpironman-ai-中转) · [文档与教程](#文档与实战教程)

> 🚀 **配套科研模型服务（可选）：[WPIRONMAN AI 中转](https://api.wpironman.top)** · **[WPIRONMAN Chat 在线工作台](https://chat.wpironman.top)**
> 本地使用 Codex / Claude Code / Cursor 缺稳定 API Key，或想让 CLI 直接把中文课题改写为英文检索式、自动分批初筛摘要？可接入统一的 OpenAI-compatible 模型网关（纯可选模型层，不是论文来源，基础学术检索与引用核验无需配置）。

---

## 为什么不用普通 AI 直接找文献？

直接让通用大模型“推荐几篇某领域的参考文献”是学术写作最常见的翻车源头：题名像真的、作者像真的，甚至连 DOI 都能打开，但打开后却是完全不相干的另一篇论文。

| 科研痛点 | 直接问普通大模型 | 使用 Academic Paper Search |
|---|---|---|
| **参考文献真伪** | 容易凭记忆拼凑“真 DOI + 假标题/假年份”的幻觉引用 | 按 DOI / PMID 实时回查数据库，逐字段输出 `verified` / `mismatch` / `not_found` |
| **检索覆盖面** | 依赖训练语料或单一网页搜索，遗漏新近发表与注册试验 | 默认并行检索 5 大论文库，按需富化 Semantic Scholar，独立检索 ClinicalTrials.gov |
| **生物医学检索式** | 自由词随意拼接，漏检规范医学主题词 | 调用 NCBI `lookup_mesh` 核验官方 MeSH 词表与唯一 ID，构建可复现检索式 |
| **引文追踪与导出** | 手工复制粘贴，难以导入文献管理软件或复核检索范围 | 一跳/二跳 `citing → cited` 引文图谱 + 仅导出核验通过记录为 **RIS / BibTeX / NBIB / ENW** |

```mermaid
flowchart LR
    Q["中文研究问题 / 待核对参考文献"] --> M["英文检索式构建 & MeSH 主题词核验"]
    M --> S["7 大权威学术源并行检索 & 强标识符去重"]
    S --> V["DOI / PMID 逐字段防幻觉核验"]
    S --> G["可选：一跳 / 二跳上下游引文图谱"]
    V --> E["导出 Zotero / EndNote / Overleaf (RIS · BibTeX)"]
```

兼容客户端：**Codex CLI / Desktop**、**Claude Code**、**DeepSeek Harness**，以及 **Cursor、Windsurf、Claude Desktop、Cline、Cherry Studio、LibreChat** 等所有支持标准 MCP (`stdio`) 的 AI 客户端。

---

## 30 秒快速开始

准备 Python 3.10+ 和 [uv](https://docs.astral.sh/uv/getting-started/installation/)。用到 PubMed 时，在启动客户端的环境中设置联系邮箱 `export PUBMED_EMAIL=researcher@example.com`。详见[环境配置与安装排查](docs/installation.md)。

### 方式一：Codex / Claude Code 插件一键安装（推荐）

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

<details>
<summary><strong>方式二：接入 Cursor / Claude Desktop / Cherry Studio / Windsurf 等任意 MCP 客户端</strong></summary>

在任意 MCP 客户端的配置文件（如 `.cursor/mcp.json`、`claude_desktop_config.json`）中添加以下 `stdio` 服务即可免安装即开即用：

```json
{
  "mcpServers": {
    "nature-academic-search": {
      "command": "uvx",
      "args": ["--from", "nature-academic-search==0.3.3", "nature-academic-search-mcp"],
      "env": {
        "PUBMED_EMAIL": "researcher@example.com"
      }
    }
  }
}
```

如果同时使用命令行或希望把受管 Skill 安装到本地客户端，也可通过 `uv tool` 安装：

```bash
uv tool install nature-academic-search
nature-academic-search install --client both --email researcher@example.com
```

DeepSeek Harness 用户可使用配套 [`dsh-academic-paper-search` Bundle](https://github.com/wp-a/dsh-academic-paper-search)。

</details>

### 10 秒验证是否跑通：抓出一条“真 DOI、假标题”的幻觉引用

开启新会话，复制下面这段提示词（故意把深度学习经典论文的 DOI 配上编造的 2024 临床诊断标题）。Codex 也支持用 `$nature-academic-search` 显式调用 Skill：

```text
使用 nature-academic-search 核验这条引用。按 DOI 查找元数据，逐项比较题名、
首位作者、年份和期刊，返回核验状态和来源。
Smith et al. (2024). Large language models for clinical diagnosis. Nature.
DOI: 10.1038/nature14539
```

**预期结果为 `mismatch`。** 该 DOI 真实存在，但实际对应 Yann LeCun、Yoshua Bengio 和 Geoffrey Hinton 的 *Deep learning*（2015）：题名、作者和年份全部不符，仅期刊 `Nature` 一致。

```json
{
  "title": "Deep learning",
  "source": "crossref",
  "verification": { "status": "mismatch" }
}
```

看到客户端实际调用 MCP 工具并返回字段级比对状态，即代表安装成功。核验比较的是书目元数据，正式引用科学结论前仍需阅读原文。 [查看完整核验案例与历史截图](docs/examples/citation-verification.md)

> [!TIP]
> **💡 科研模型接入指南（按需选配 · 提升文献检索与精读体验）**
>
> - **缺稳定的 Codex / Claude Code / Cursor 模型密钥？** 👉 **[进入 WPIRONMAN AI 中转控制台](https://api.wpironman.top)**：一个 API Key 统一接入主流推理与代码大模型，支持 OpenAI `responses` 与 `chat/completions` 双协议，额度与调用明细清晰可控。
> - **不想折腾本地命令行环境？** 👉 **[打开 WPIRONMAN Chat 在线工作台](https://chat.wpironman.top)**：浏览器即开即用多模型连续对话、长篇 PDF 论文拆解、开题构思与中英文润色。
> - *注：本项目所有学术源检索、标识符核验与引用下载均直连官方公开 API，不依赖中转即可独立运行。*

---

## 实测案例与六个高频场景

以下截图来自 **2026 年 7 月 31 日**的真实检索记录，点击可查看完整输入、版本与来源状态：

<table>
  <tr>
    <td align="center" width="33%">
      <a href="docs/examples/topic-scoping.md"><img src="https://raw.githubusercontent.com/wp-a/nature-academic-search/main/docs/assets/academic-search-topic-scoping.png" width="300" alt="开题检索结果，含去重后的候选论文和来源状态"></a><br>
      <strong>开题文献摸底</strong><br>
      跨库去重候选论文、强标识符与各源成功/限流状态。
    </td>
    <td align="center" width="33%">
      <a href="docs/examples/citation-verification.md"><img src="https://raw.githubusercontent.com/wp-a/nature-academic-search/main/docs/assets/academic-search-citation-verification.png" width="300" alt="引用核验结果，有效 DOI 对应不同的题名、作者和年份"></a><br>
      <strong>AI 幻觉引用核验</strong><br>
      拦截“DOI 能打开，但题名、作者、年份张冠李戴”的错引。
    </td>
    <td align="center" width="33%">
      <a href="docs/examples/pubmed-mesh.md"><img src="https://raw.githubusercontent.com/wp-a/nature-academic-search/main/docs/assets/academic-search-pubmed-mesh.png" width="300" alt="PubMed MeSH 实测，含规范主题词、MeSH ID 和起始检索式"></a><br>
      <strong>PubMed / MeSH 检索式</strong><br>
      先核验官方主题词与 MeSH ID，再组合自由词检索式。
    </td>
  </tr>
</table>

[开题检索记录](docs/examples/topic-scoping.md) · [引用核验记录](docs/examples/citation-verification.md) · [PubMed / MeSH 记录](docs/examples/pubmed-mesh.md)

### 六个直接复制即用的中文科研提示词

参考文献核验见上方[快速开始](#30-秒快速开始)，展开下方任意场景即可复制到客户端使用：

<details>
<summary><strong>1. 开题检索与前沿摸底（多源去重 + 区分预印本与正式发表）</strong></summary>

```text
使用 nature-academic-search 检索“生成式 AI 在医学教育中的应用与风险”。
先写出英文检索式，再用默认论文源搜索，按 DOI、PMID 等标识符去重。
列出最多 10 条候选，区分正式论文与预印本，附 DOI 或 PMID，
并报告本次检索日期和各来源的成功、失败或限流状态。
```

</details>

<details>
<summary><strong>2. PubMed / MeSH 规范检索式设计（生物医学综述必备）</strong></summary>

```text
使用 nature-academic-search 为“生成式 AI 与医学教育”设计 PubMed 起始检索式。
先核对 Artificial Intelligence、Generative Artificial Intelligence 和
Education, Medical 的规范主题词及 MeSH ID，再与题名和摘要中的自由词组合。
给出核词结果、完整检索式和仍需补充的同义词。
```

</details>

<details>
<summary><strong>3. 经典论文上下游引文图谱追踪（滚雪球找文献）</strong></summary>

```text
使用 nature-academic-search 解析 DOI 10.1038/nature14539，追踪一跳上下游引文。
分别列出它引用了哪些论文、哪些论文引用了它。保留每条关系的来源，
并报告查询失败或截断情况。将 citation_graph 保存为 graph.json。
```

</details>

<details>
<summary><strong>4. 综述初筛与 Zotero / LaTeX 引用文件导出（RIS / BibTeX）</strong></summary>

```text
使用 nature-academic-search 为“生成式 AI 在医学教育中的应用”拟定综述检索计划。
先列出数据库、检索式和纳入排除标准，等我确认后再检索。
按 DOI 或 PMID 核验候选，只将符合筛选条件且核验通过的记录导出为 RIS。
另列冲突和待人工复查的条目。
```

</details>

<details>
<summary><strong>5. ClinicalTrials.gov 临床试验注册与关联论文核查</strong></summary>

```text
使用 nature-academic-search 检索 ClinicalTrials.gov 上与肺癌新辅助免疫治疗相关的注册。
按 NCT ID 列出试验状态、干预和申办方，并标出正在招募的记录。
若注册记录提供关联论文，单独核验论文的 PMID 或 DOI。
```

</details>

### 七大权威学术数据源分工与边界

默认论文源包括 **CrossRef、PubMed、arXiv、OpenAlex 和 Europe PMC**；**Semantic Scholar** 支持显式搜索、元数据富化与双向引文关系；**ClinicalTrials.gov** 独立用于 `entity_type="trial"` 试验注册查询。

> **诚实边界说明**：本项目未连接 Google Scholar、Web of Science、Scopus、Embase、CNKI、万方。撰写正式系统综述（Systematic Review / PRISMA）界定数据库范围时，请按研究方案补充机构订阅库。详见[各来源的覆盖与边界](references/source-tiers.md)与[完整工具参数指南](docs/usage.md)。

---

## 终端与批量工作流

PyPI `0.3.3` 提供完整 CLI：支持多源检索过滤（`--date-from`、`--author`、`--language`）、中文课题改写（`--translate`）、引用核验与引文图谱（`verify --include-relations`）、批量格式转换（`citation`）及可审计 YAML 工作流（导出 `references.ris` 与 `references.bib`）。

```bash
uv tool install nature-academic-search

# 1. 终端复现幻觉引用核验
nature-academic-search verify 10.1038/nature14539 \
  --expected-title "Large language models for clinical diagnosis" \
  --expected-authors "Smith" --expected-year 2024 --expected-journal "Nature"

# 2. 按日期和作者过滤检索，或直接拉取一跳引文图谱
nature-academic-search search "deep learning" --date-from 2023-01-01 --author "LeCun" --rows 5
nature-academic-search verify 10.1038/nature14539 --include-relations --relation both --rows 10

# 3. 批量下载并转换 DOI / PMID / arXiv 引用为 BibTeX 或 RIS
nature-academic-search citation --doi 10.1038/nature14539 --format bib --output citations/
```

声明式 YAML 工作流可先生成检索计划 `plan.json`，确认审批后再执行跨源检索、强标识符逐条回查核验，并将核验通过的论文导出为 `references.ris` / `references.bib`（同时保留 `verification.json` 与 `run.json` 审计记录）。详见 [CLI 与 MCP 用法](docs/usage.md) · [YAML 工作流与筛选](references/search-workflows.md#23-声明式科研工作流)。

---

## 配套科研模型服务（可选）：WPIRONMAN AI 中转

在终端或自动化流水线中，若希望**直接输入中文研究问题自动改写英文检索式**（`search --translate` / workflow 自动改写），或对几十篇候选文献执行**摘要级自动分批初筛**（workflow `screen`），可配置 OpenAI-compatible 接口 **[WPIRONMAN AI 中转](https://api.wpironman.top)**：

```bash
export ACADEMIC_SEARCH_LLM_BASE_URL=https://api.wpironman.top/v1
export ACADEMIC_SEARCH_LLM_API_KEY=your-relay-key
export ACADEMIC_SEARCH_LLM_MODEL=your-model
export ACADEMIC_SEARCH_LLM_PROTOCOL=responses_http

# 直接用中文描述研究问题，自动改写为英文学术检索式并跨库搜索
nature-academic-search search "生成式 AI 在医学教育中的应用与风险" --translate --rows 5
```

- **双协议无缝兼容**：同时支持 `responses_http`（普通 HTTP，无需 WebSocket）与 `chat_completions`；同一套 API Key 也可直接用于你的 **Codex、Claude Code、Cursor、Cherry Studio** 等日常开发与科研客户端。
- **隐私与证据边界**：默认仅发送标题、摘要与标识符（仅当显式设置 `privacy.allow_full_text: true` 时才允许传全文链接）；未配置或网关跳过时绝不阻断学术数据库检索与核验。中转仅提供可选模型推理，不是论文来源，也不替代 CrossRef、PubMed、OpenAlex 等数据库做引用真伪判定。
- **即开即用入口**：[进入 WPIRONMAN AI 中转控制台 →](https://api.wpironman.top) · [打开 WPIRONMAN Chat 在线工作台 →](https://chat.wpironman.top)

---

## 文档与实战教程

| 核心文档 | 说明 | 深度实战文章（博客教程） |
|---|---|---|
| [安装与配置](docs/installation.md) | PyPI、源码、双端插件、DeepSeek Harness 与环境排查 | [可复现的多源文献检索工作流设计](https://www.wpironman.top/2026/07/academic-paper-search-reproducible-literature-search/) |
| [CLI 与 MCP 指南](docs/usage.md) | 4 个 MCP 工具参数、CLI 命令与返回字段解读 | [AI 给的论文引用是真的吗？四状态防幻觉核验实战](https://www.wpironman.top/2026/07/academic-search-hallucinated-citation-check/) |
| [Skill 指令规范](SKILL.md) | Agent 任务路由、最小成功路径与证据规则 | [开题检索怎么做：留下一份可复查的文献初筛](https://www.wpironman.top/2026/07/academic-search-topic-scoping-workflow/) |
| [检索工作流](references/search-workflows.md) | 查询拆解、过滤、引文图谱与 YAML 自动化工作流 | [PubMed 检索别只堆关键词：从 MeSH 核对到检索式](https://www.wpironman.top/2026/07/pubmed-mesh-search-workflow/) |
| [引用格式](references/citation-files.md) / [维护手册](docs/maintenance.md) | RIS、BibTeX、NBIB、ENW 规范与测试发版门禁 | [WPIRONMAN Chat 在线 AI 工作台使用指南](https://www.wpironman.top/2026/07/wpironman-chat-launch-guide/) |

---

## 支持与引用

- 如果这个工具帮你省下了核对参考文献、折腾检索式和整理 Zotero 题录的时间，欢迎点右上角 **⭐ [Star 本仓库](https://github.com/wp-a/nature-academic-search)** 支持后续维护，或分享给课题组同学！
- 在论文、技术报告或开源项目中提及本工具时，可直接点击 GitHub 右侧栏 **"Cite this repository"** 获取 BibTeX / APA 引用（详见 [`CITATION.cff`](CITATION.cff)）。
- 反馈问题请附版本号、最小复现查询与脱敏错误信息：[提交 Issue](https://github.com/wp-a/nature-academic-search/issues)。
- 品牌说明：包安装标识为 `nature-academic-search`，展示名称为 **Academic Paper Search**；检索范围覆盖跨学科七大公开数据源，不限于 Nature 期刊，项目与 Nature Portfolio 无官方关联。

[MIT License](LICENSE) · [English README](README.en.md) · [TensorBlock MCP Server Directory](https://tensorblock.co/mcp/servers/github-wp-a-nature-academic-search-24b4493d)
