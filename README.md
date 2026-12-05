# Academic Paper Search

**面向科研写作与文献综述的 AI 多源文献检索、防幻觉引用核验与引文导出工具（MCP Server + Agent Skill + CLI）**

用中文描述课题，跨 **CrossRef、PubMed、arXiv、OpenAlex、Europe PMC、Semantic Scholar、ClinicalTrials.gov** 七大权威数据源找论文、核对 MeSH 主题词、拦截 AI 编造的虚假/张冠李戴参考文献，一键导出 **Zotero / EndNote / Overleaf (RIS, BibTeX, NBIB, ENW)** 可复查文件。

[![CI](https://github.com/wp-a/nature-academic-search/actions/workflows/ci.yml/badge.svg)](https://github.com/wp-a/nature-academic-search/actions/workflows/ci.yml) [![PyPI](https://img.shields.io/pypi/v/nature-academic-search.svg)](https://pypi.org/project/nature-academic-search/) [![Downloads](https://img.shields.io/pypi/dm/nature-academic-search.svg)](https://pypi.org/project/nature-academic-search/) [![Python](https://img.shields.io/pypi/pyversions/nature-academic-search.svg)](https://pypi.org/project/nature-academic-search/) [![License](https://img.shields.io/github/license/wp-a/nature-academic-search.svg)](LICENSE) [![GitHub stars](https://img.shields.io/github/stars/wp-a/nature-academic-search?style=social)](https://github.com/wp-a/nature-academic-search/stargazers)

**简体中文** · [English](README.en.md) · [三大惊艳实测现场](#三大科研真实救命现场实测输出) · [30 秒安装](#30-秒快速安装) · [终端与批量工作流](#终端与批量工作流) · [配套模型中转](#配套科研模型服务可选wpironman-ai-中转) · [文档与教程](#文档与实战教程)

> 🚀 **配套科研模型服务（可选）：[WPIRONMAN AI 中转](https://api.wpironman.top)** · **[WPIRONMAN Chat 在线工作台](https://chat.wpironman.top)**
> 本地使用 Codex / Claude Code / Cursor 缺稳定 API Key，或想让 CLI 直接把中文课题改写为英文检索式、自动分批初筛摘要？可接入统一的 OpenAI-compatible 模型网关（纯可选模型层，不是论文来源，基础学术检索与引用核验无需配置）。

<p align="center">
  <img src="https://raw.githubusercontent.com/wp-a/nature-academic-search/main/docs/assets/hero-audit-showcase.svg" width="100%" alt="Academic Paper Search 投稿前参考文献防幻觉审计实测看板：同时揪出张冠李戴DOI、捏造死链DOI与预印本伪装正刊">
</p>

---

## 为什么科研党离不开它？

直接让通用大模型“给开题报告配 10 条近三年顶刊参考文献”，往往是学术事故的开始：**最可怕的不是打不开的假链接，而是 DOI 真能打开（HTTP 200），点进去却是另一篇毫不相干的旧论文。**

| 真实科研痛点 | 直接问普通大模型 | 使用 Academic Paper Search |
|---|---|---|
| **隐蔽幻觉引用** | 常拼凑“真 DOI + 编造的新标题/新作者”，只测链接死活根本查不出 | 直连官方注册库回查，逐字段比对题名/作者/年份/期刊，精准揪出 `mismatch` 与 `not_found` |
| **预印本洗白成顶刊** | 把未经同行评审的 `arXiv` / `bioRxiv` 稿件直接写成 *Nature* 正刊 | 严格区分 `preprint` 与 `journal-article`，缺失期刊出版元数据时强制标为 `manual_needed` |
| **医学词漏检 & 单库局限** | 自由词瞎猜漏掉核心文献；把临床试验注册号当疗效论文混引 | NCBI `lookup_mesh` 核验官方主题词 ID + 5 大论文库并发去重 + `ClinicalTrials.gov` 独立分流 |
| **综述整理耗时费力** | 手工逐条核对、复制粘贴，偶发限流就丢结果 | 自动保留来源审计指纹 `search_run`，仅将 `verified` 真文献导出为 **Overleaf `.bib` / Zotero `.ris`** |

兼容客户端：**Codex CLI / Desktop**、**Claude Code**、**DeepSeek Harness**，以及 **Cursor、Windsurf、Claude Desktop、Cline、Cherry Studio、LibreChat** 等所有支持标准 MCP (`stdio`) 的 AI 客户端。

---

## 三大科研真实救命现场（实测输出）

以下全部来自 `nature-academic-search` 直连公开权威 API 的**真实运行产物**，复制提示词即可在你的客户端百分百复现。

### 🔥 现场一：投稿前 5 秒排雷 —— 一段看似完美的参考文献，当场揪出 3 种典型 AI 造假

把一段 AI 润色后的参考文献直接丢给安装了本工具的客户端：

```text
使用 nature-academic-search 逐条核验下面 4 条参考文献。按 DOI 或 arXiv ID 回查权威元数据，
逐项核对题名、首位作者、年份和期刊，按 verified / mismatch / not_found / manual_needed 分组报告：

[1] Smith et al. (2024). Large language models for clinical diagnosis. Nature. DOI: 10.1038/nature14539
[2] Chen et al. (2024). Synthetic clinical foundation models for triage. Nature Medicine. DOI: 10.1038/s41591-024-99999-z
[3] Vaswani et al. (2017). Attention Is All You Need. Nature. arXiv:1706.03762
[4] Kung et al. (2023). Performance of ChatGPT on USMLE: Potential for AI-assisted medical education using large language models. PLOS Digital Health. DOI: 10.1371/journal.pdig.0000198
```

**工具 5 秒返回的逐字段真实审计结论：**

| 序号 | 造假套路 | 核验状态 | 权威库回查真相与拦截依据 | 导出策略 |
|---|---|---|---|---|
| `[1]` | **移花接木（最隐蔽）** | 🔴 `mismatch` | DOI 能正常打开！但 CrossRef 实测真身为 **Yann LeCun 等 (2015) *Deep learning***（题名 ✗ · 作者 `Smith≠LeCun` ✗ · 年份 `2024≠2015` ✗） | 🚫 **拦截** |
| `[2]` | **高仿编码幽灵死链** | ⛔ `not_found` | 编码格式完全符合 *Nature Medicine* 规范，但 CrossRef 官方库返回 `HTTP 404`（从未注册） | 🚫 **拦截** |
| `[3]` | **预印本伪装顶刊正刊** | 🟡 `manual_needed` | arXiv 确认题名 / `Vaswani` / `2017` 匹配，但 `journal: missing`，无 *Nature* 发表记录 | ⚠️ **转人工复核** |
| `[4]` | **真实合规文献** | 🟢 `verified` | CrossRef 核验题名、`Tiffany H. Kung`、`2023`、`PLOS Digital Health` 四项全绿吻合 | ✅ **自动放行导出** |

<details>
<summary><strong>点击查看工具返回的原始字段级证据 JSON（以 [1] 张冠李戴拦截为例）</strong></summary>

```json
{
  "title": "Deep learning",
  "authors": ["Yann LeCun", "Yoshua Bengio", "Geoffrey Hinton"],
  "year": 2015,
  "doi": "10.1038/nature14539",
  "journal": "Nature",
  "source": "crossref",
  "citation_count": 80190,
  "verification": {
    "status": "mismatch",
    "fields": {
      "title": {
        "status": "mismatch",
        "expected": "Large language models for clinical diagnosis",
        "actual": "Deep learning"
      },
      "authors": {
        "status": "mismatch",
        "expected": ["Smith"],
        "actual": ["Yann LeCun", "Yoshua Bengio", "Geoffrey Hinton"]
      },
      "year": { "status": "mismatch", "expected": 2024, "actual": 2015 },
      "journal": { "status": "match" }
    },
    "method": "identifier_lookup"
  }
}
```

</details>

---

### 🧬 现场二：从一句中文课题，到 Overleaf `.bib` / Zotero `.ris` 综述证据包

当你只给出一句中文研究方向时，Agent 会沿着 **MeSH 官方核词 → 五库并发去重 → 异常源不丢数据容灾 → 仅导出已核验题录** 自动走完闭环：

```text
使用 nature-academic-search 为“生成式 AI 在医学教育中的应用与风险”做开题检索并导出可引用题录：
1. 先用 lookup_mesh 核对 Artificial Intelligence、Generative Artificial Intelligence、Education, Medical 的官方 MeSH ID；
2. 用默认五源检索，按 DOI / PMID 去重，诚实报告成功与限流来源；
3. 对拟纳入的核心论文执行 expected 回查核验，将 verified 记录生成 BibTeX 与 RIS。
```

**一步到位的三层交付物：**

1. **官方词表核验（拒绝瞎猜英文词）**：NCBI 返回精确主题词 `Artificial Intelligence [D001185]`、`Generative Artificial Intelligence [D000098842]`、`Education, Medical [D004501]`，自动构造规范 PubMed 检索式：
   ```text
   ("Artificial Intelligence"[MeSH Terms] OR "Generative Artificial Intelligence"[MeSH Terms])
   AND "Education, Medical"[MeSH Terms]
   ```
2. **多源强 ID 自动合并与透明审计**：自动将 CrossRef、OpenAlex、Europe PMC 等返回的重复条目按强标识符聚合成唯一记录（同时挂上 `DOI: 10.1371/journal.pdig.0000198`、`PMID: 36812645`、`OpenAlex: W4319662928` 及已清洗 JATS 标签的纯文本摘要）；即使某单一源偶发 `HTTP 429` 限流，其余四源结果完整保留并在 `errors` 中透明披露。
3. **即插即用的 Overleaf `references.bib` / Zotero `references.ris`（自动转义 LaTeX 特殊字符）**：
   ```bibtex
   @article{kung2023performance,
     title = {Performance of ChatGPT on USMLE: Potential for AI-assisted medical education using large language models},
     author = {Tiffany H. Kung and Morgan Cheatham and Arielle Medenilla and Victor Tseng},
     journal = {PLOS Digital Health},
     year = {2023},
     doi = {10.1371/journal.pdig.0000198},
     url = {https://doi.org/10.1371/journal.pdig.0000198},
     pmid = {36812645}
   }
   ```

---

### 🕸️ 现场三：一篇种子论文双向“滚雪球” + 穿透 ClinicalTrials.gov 在研临床试验

写综述怕漏掉奠基工作和最新跟进？写医学转化研究怕把“正在招募的试验”当成“已证实疗效”？两个命令直接穿透：

```text
1. 解析 DOI 10.1371/journal.pdig.0000198，开启 include_relations=true 追踪一跳 references 与 cited_by 引文图谱；
2. 单独以 entity_type="trial" 检索 "CRISPR sickle cell disease" 的 ClinicalTrials.gov 临床试验注册，与论文分开报告。
```

**真实结构化穿透结果：**

- **上下游引文图谱（`citing → cited` 统一有向边 + 多源交叉观测 `observed_by`）**：
  - ⬅️ **它引用了谁 (`references`)**：自动定位方法学与临床基线文献（如 `10.1016/j.mayocp.2013.05.012`、`PMID: 21686208` 附免费 PMC 全文链接 `pmc.ncbi.nlm.nih.gov/articles/PMC3116346/`）。
  - ➡️ **最新谁引用了它 (`cited_by`)**：实时捕获后续跟进研究（如 `10.1145/3641289`、`10.1016/j.ijinfomgt.2023.102642`，`observed_by: ["openalex"]`）。
- **在研临床试验独立台账（绝不与已发表论文混为一谈）**：
  | NCT 注册号 | 试验简称 / 干预方案 | 状态 | 申办方 / 临床中心 | 实体边界保护 |
  |---|---|---|---|---|
  | `NCT06300723` | `BRL-101` 自体 CD34+ 造血干细胞 CRISPR 基因编辑治疗重型镰状细胞病 | 登记跟进 | 邦耀生物 / 广西医科大学第一附属医院 | 独立 `entity_type="trial"`，不伪造期刊引用 |
  | `NCT06363760` | `EDIT-301` 基因编辑治疗镰状细胞病 / β-地中海贫血长期随访研究（拟入组 54 人） | `ENROLLING_BY_INVITATION` | Editas Medicine / UCSF、Johns Hopkins 等 | 若含 `linked_publications`，单独回查 PMID |

### 历史实测图档（点击查看完整案例档案）

<table>
  <tr>
    <td align="center" width="33%">
      <a href="docs/examples/topic-scoping.md"><img src="https://raw.githubusercontent.com/wp-a/nature-academic-search/main/docs/assets/academic-search-topic-scoping.png" width="300" alt="开题检索结果，含去重后的候选论文和来源状态"></a><br>
      <a href="docs/examples/topic-scoping.md"><strong>开题文献摸底档案</strong></a>
    </td>
    <td align="center" width="33%">
      <a href="docs/examples/citation-verification.md"><img src="https://raw.githubusercontent.com/wp-a/nature-academic-search/main/docs/assets/academic-search-citation-verification.png" width="300" alt="引用核验结果，有效 DOI 对应不同的题名、作者和年份"></a><br>
      <a href="docs/examples/citation-verification.md"><strong>幻觉引用拦截档案</strong></a>
    </td>
    <td align="center" width="33%">
      <a href="docs/examples/pubmed-mesh.md"><img src="https://raw.githubusercontent.com/wp-a/nature-academic-search/main/docs/assets/academic-search-pubmed-mesh.png" width="300" alt="PubMed MeSH 实测，含规范主题词、MeSH ID 和起始检索式"></a><br>
      <a href="docs/examples/pubmed-mesh.md"><strong>PubMed / MeSH 核词档案</strong></a>
    </td>
  </tr>
</table>

[查看开题检索完整档案](docs/examples/topic-scoping.md) · [查看幻觉引用四状态核验档案](docs/examples/citation-verification.md) · [查看 PubMed / MeSH 核词档案](docs/examples/pubmed-mesh.md)

> **诚实边界说明**：默认论文源为 **CrossRef、PubMed、arXiv、OpenAlex、Europe PMC**，补充源为 **Semantic Scholar** 与 **ClinicalTrials.gov**。本项目未连接 Google Scholar、Web of Science、Scopus、Embase、CNKI、万方；撰写正式系统综述（PRISMA）界定检索范围时，请按方案补充机构订阅库。详见[来源分层说明](references/source-tiers.md)。

---

## 30 秒快速安装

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

### 方式二：接入 Cursor / Claude Desktop / Cherry Studio / Windsurf 等任意 MCP 客户端

在任意 MCP 客户端配置文件（如 `.cursor/mcp.json`、`claude_desktop_config.json`）中添加以下 `stdio` 服务即可免安装即开即用：

```json
{
  "mcpServers": {
    "nature-academic-search": {
      "command": "uvx",
      "args": ["--from", "nature-academic-search==0.3.4", "nature-academic-search-mcp"],
      "env": {
        "PUBMED_EMAIL": "researcher@example.com"
      }
    }
  }
}
```

> [!TIP]
> **💡 科研模型接入指南（按需选配 · 让 Agent 检索与长文精读更顺手）**
>
> - **缺稳定的 Codex / Claude Code / Cursor 模型密钥？** 👉 **[进入 WPIRONMAN AI 中转控制台](https://api.wpironman.top)**：一个 API Key 统一接入主流前沿推理与编程大模型，原生支持 OpenAI `responses` 与 `chat/completions` 双协议，额度与调用明细清晰可控。
> - **不想折腾本地命令行环境？** 👉 **[打开 WPIRONMAN Chat 在线工作台](https://chat.wpironman.top)**：浏览器即开即用多模型连续对话、长篇 PDF 论文拆解、开题构思与中英文学术润色。
> - *注：本项目所有学术源检索、标识符核验与引用下载均直连官方公开 API，不配置中转也可 100% 独立运行。*

---

## 终端与批量工作流

无需打开 AI 客户端，也可以直接在终端或科研脚本中使用完整的 `nature-academic-search` CLI（`0.3.4`）：

```bash
uv tool install nature-academic-search

# 1. 一键诊断 7 大学术数据源连通性（顺带检查可选模型网关状态）
nature-academic-search preflight

# 2. 终端复现“真 DOI 配假标题”幻觉拦截，或检测伪造死链 DOI（返回 not_found）
nature-academic-search verify 10.1038/nature14539 \
  --expected-title "Large language models for clinical diagnosis" \
  --expected-authors "Smith" --expected-year 2024 --expected-journal "Nature"

# 3. 多源过滤检索 + 拉取一跳上下游引文图谱 + 批量转换 BibTeX / RIS
nature-academic-search search "deep learning" --date-from 2023-01-01 --author "LeCun" --rows 5
nature-academic-search verify 10.1371/journal.pdig.0000198 --include-relations --relation both --rows 10
nature-academic-search citation --doi 10.1371/journal.pdig.0000198 --format bib --output citations/
```

声明式 YAML 工作流支持 `plan → translate → search → verify → screen → export` 全链路自动化，仅将核验通过的记录写入 `references.ris` / `references.bib`，并完整留存 `run.json` 与 `verification.json` 供导师或审稿人复查。详见 [CLI 与 MCP 用法](docs/usage.md) · [YAML 工作流指南](references/search-workflows.md#23-声明式科研工作流)。

---

## 配套科研模型服务（可选）：WPIRONMAN AI 中转

在终端或 YAML 批量综述流水线中，配置 **[WPIRONMAN AI 中转](https://api.wpironman.top)** 后可直接解锁两大自动化提效能力——**① 中文课题一键改写规范英文检索式（`--translate`）** 与 **② 数十篇候选摘要自动分批初筛（`screen`）**：

```bash
export ACADEMIC_SEARCH_LLM_BASE_URL=https://api.wpironman.top/v1
export ACADEMIC_SEARCH_LLM_API_KEY=your-relay-key
export ACADEMIC_SEARCH_LLM_MODEL=your-model
export ACADEMIC_SEARCH_LLM_PROTOCOL=responses_http

# 直接用中文描述课题，自动改写为英文检索式（附候选 MeSH 词）并跨五库搜索
nature-academic-search search "生成式 AI 在医学教育中的应用与风险" --translate --rows 5
```

- **一钥多用**：同一套 `https://api.wpironman.top/v1` 接口与密钥可同时用于你的 **Codex、Claude Code、Cursor、Cherry Studio** 等客户端；`responses_http` 走普通 HTTP，不强制要求 WebSocket。
- **隐私与证据红线**：默认仅发送标题、摘要与标识符（仅当显式开启 `privacy.allow_full_text: true` 时才传全文链接）；中转仅提供可选模型推理，不是论文来源，也不替代 CrossRef、PubMed、OpenAlex 等权威库做引用真伪判定。
- **快速入口**：[进入 WPIRONMAN AI 中转控制台 →](https://api.wpironman.top) · [打开 WPIRONMAN Chat 在线工作台 →](https://chat.wpironman.top)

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

- 如果这个项目帮你拦下过一条错误的 AI 引用、或省下了整理 Zotero / BibTeX 参考文献的时间，欢迎点右上角 **⭐ [Star 本仓库](https://github.com/wp-a/nature-academic-search)** 支持后续维护，也欢迎转发给课题组与实验室同学！
- 论文或项目引用请点击 GitHub 右侧栏 **"Cite this repository"** 获取 BibTeX / APA 格式（详见 [`CITATION.cff`](CITATION.cff)）。
- 提交反馈请附版本号、最小复现查询与脱敏错误信息：[提交 Issue](https://github.com/wp-a/nature-academic-search/issues)。
- 品牌说明：包安装标识为 `nature-academic-search`，展示名称为 **Academic Paper Search**；检索范围覆盖跨学科七大公开数据源，不限于 Nature 期刊，项目与 Nature Portfolio 无官方关联。

[MIT License](LICENSE) · [English README](README.en.md) · [TensorBlock MCP Server Directory](https://tensorblock.co/mcp/servers/github-wp-a-nature-academic-search-24b4493d)
