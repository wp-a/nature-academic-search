# Academic Paper Search

**Evidence-Preserving Academic Literature Search, Hallucinated Citation Verification, and Citation Graph MCP Server + Agent Skill + CLI**

Search scholarly publications and clinical trials across **CrossRef, PubMed, arXiv, OpenAlex, Europe PMC, Semantic Scholar, and ClinicalTrials.gov**, validate official **NCBI MeSH** descriptors, catch hallucinated or hijacked AI citations field by field, and export verified records to **Zotero, EndNote, and Overleaf (RIS, BibTeX, NBIB, ENW)**.

[![CI](https://github.com/wp-a/nature-academic-search/actions/workflows/ci.yml/badge.svg)](https://github.com/wp-a/nature-academic-search/actions/workflows/ci.yml) [![PyPI](https://img.shields.io/pypi/v/nature-academic-search.svg)](https://pypi.org/project/nature-academic-search/) [![Downloads](https://img.shields.io/pypi/dm/nature-academic-search.svg)](https://pypi.org/project/nature-academic-search/) [![Python](https://img.shields.io/pypi/pyversions/nature-academic-search.svg)](https://pypi.org/project/nature-academic-search/) [![License](https://img.shields.io/github/license/wp-a/nature-academic-search.svg)](LICENSE) [![GitHub stars](https://img.shields.io/github/stars/wp-a/nature-academic-search?style=social)](https://github.com/wp-a/nature-academic-search/stargazers)

[简体中文](README.md) · **English** · [Live Showcases](#three-live-research-showcases) · [30-Second Install](#30-second-installation) · [CLI & Workflows](#standalone-cli--yaml-workflows) · [Optional AI Gateway](#optional-llm-gateway-wpironman-ai) · [Documentation](#documentation)

> 🚀 **Optional Companion Model Service: [WPIRONMAN AI Gateway](https://api.wpironman.top) · [WPIRONMAN Chat Workbench](https://chat.wpironman.top)**
> Need a unified OpenAI-compatible API endpoint (`responses` & `chat/completions`) for Codex, Claude Code, Cursor, or automated workflow screening and multilingual query translation? Manage keys and quotas in one console. *Strictly optional model layer — never treated as a scholarly source; all academic searches and verifications work standalone.*

<p align="center">
  <img src="https://raw.githubusercontent.com/wp-a/nature-academic-search/main/docs/assets/hero-audit-showcase-en.svg" width="100%" alt="Academic Paper Search Pre-Submission Bibliography Audit: Catching hijacked DOIs, phantom DOIs, and preprints disguised as peer-reviewed journal articles">
</p>

---

## Why Researchers Use Academic Paper Search

Asking a general-purpose LLM for "10 recent peer-reviewed citations" often creates subtle bibliography disasters — **worst of all, a real DOI that resolves `HTTP 200` but belongs to an entirely different paper.**

| Failure Mode | Generic LLM Prompting | Academic Paper Search |
|---|---|---|
| **Hijacked / Phantom DOIs** | Pairs a real DOI with a fabricated title/year, or invents realistic-looking dead DOIs | Queries authoritative registries and compares title, authors, year & journal (`verified`, `mismatch`, `not_found`) |
| **Preprint Laundering** | Cites unrefereed `arXiv` preprints as *Nature* or *NEJM* journal articles | Separates preprints from peer-reviewed articles; flags missing journal metadata as `manual_needed` |
| **Guessed MeSH & Trial Confusion** | Guesses PubMed keywords; mixes uncompleted trial registrations with published outcomes | Validates official **NCBI MeSH** UIs (`lookup_mesh`) and isolates `ClinicalTrials.gov` under `entity_type="trial"` |
| **Unreproducible Exports** | Manual copy-paste with silent omissions when an API rate-limits | Preserves `search_run` provenance & partial-failure diagnostics; exports **only verified** records to **`.bib` / `.ris`** |

Works with **Codex CLI / Desktop**, **Claude Code**, **DeepSeek Harness**, **Cursor**, **Windsurf**, **Claude Desktop**, **Cline**, **Cherry Studio**, and any standard MCP (`stdio`) client.

---

## Three Live Research Showcases

Every output below comes directly from live `nature-academic-search` queries against public scholarly registries.

### 🔥 Showcase 1: Pre-Submission Audit — Catching 3 Subtle AI Citation Tricks in 5 Seconds

Paste a draft bibliography straight into your MCP-enabled agent:

```text
Use nature-academic-search to audit these 4 references. Resolve each DOI or arXiv ID,
compare title, first author, year, and journal field by field, and group by verification status:

[1] Smith et al. (2024). Large language models for clinical diagnosis. Nature. DOI: 10.1038/nature14539
[2] Chen et al. (2024). Synthetic clinical foundation models for triage. Nature Medicine. DOI: 10.1038/s41591-024-99999-z
[3] Vaswani et al. (2017). Attention Is All You Need. Nature. arXiv:1706.03762
[4] Kung et al. (2023). Performance of ChatGPT on USMLE: Potential for AI-assisted medical education using large language models. PLOS Digital Health. DOI: 10.1371/journal.pdig.0000198
```

**Live Field-by-Field Audit Verdict:**

| Ref | Hallucination Pattern | Verdict | Registry Ground Truth | Export Action |
|---|---|---|---|---|
| `[1]` | **Hijacked Real DOI** | 🔴 `mismatch` | DOI resolves, but CrossRef shows **Yann LeCun et al. (2015) *Deep learning*** (`title` ✗ · `authors` ✗ · `year: 2024≠2015` ✗) | 🚫 **Blocked** |
| `[2]` | **Phantom Realistic DOI** | ⛔ `not_found` | Valid *Nature Medicine* prefix, but CrossRef returns `HTTP 404` (never registered) | 🚫 **Blocked** |
| `[3]` | **Preprint Cited as *Nature*** | 🟡 `manual_needed` | arXiv confirms title / `Vaswani` / `2017`, but `journal: missing` (not a *Nature* article) | ⚠️ **Held for review** |
| `[4]` | **Genuine Peer-Reviewed Study** | 🟢 `verified` | CrossRef corroborates title, `Tiffany H. Kung`, `2023`, and `PLOS Digital Health` | ✅ **Exported to `.bib` / `.ris`** |

---

### 🧬 Showcase 2: Topic Scoping → Official MeSH Validation → Ready-to-Cite Overleaf BibTeX

1. **Official NCBI MeSH Lookup (`lookup_mesh`)**: Instead of guessing PubMed tags, resolves `Artificial Intelligence [D001185]`, `Generative Artificial Intelligence [D000098842]`, and `Education, Medical [D004501]`:
   ```text
   ("Artificial Intelligence"[MeSH Terms] OR "Generative Artificial Intelligence"[MeSH Terms])
   AND "Education, Medical"[MeSH Terms]
   ```
2. **Multi-Source Deduplication & Fault Isolation**: Merges CrossRef, OpenAlex, and Europe PMC hits by strong identifiers (`DOI: 10.1371/journal.pdig.0000198` + `PMID: 36812645` + `OpenAlex: W4319662928` + JATS-cleaned abstract), while recording any rate-limited source in `errors` instead of failing silently.
3. **Drop-In Overleaf `references.bib` / Zotero `references.ris`** (LaTeX special characters automatically escaped):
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

### 🕸️ Showcase 3: 1-Hop Citation Graph Snowballing + ClinicalTrials.gov Separation

- **Bidirectional Citation Neighborhood (`include_relations=true`)**: Expands `10.1371/journal.pdig.0000198` into unified `citing → cited` edges — surfacing foundational `references` (e.g., `PMID: 21686208` with open-access PMC link `PMC3116346`) and downstream `cited_by` studies (`10.1145/3641289`, `observed_by: ["openalex"]`).
- **Strict Trial / Publication Separation (`entity_type="trial"`)**: Querying `"CRISPR sickle cell disease"` retrieves live `ClinicalTrials.gov` registrations such as **`NCT06300723`** (*BRL-101 CRISPR/Cas9-edited Autologous CD34+ HSPCs*) and **`NCT06363760`** (*Editas Medicine EDIT-301 Long-Term Follow-Up*, enrollment `54`, `ENROLLING_BY_INVITATION`) — keeping trial registry status strictly separate from peer-reviewed clinical outcomes.

<table>
  <tr>
    <td align="center" width="33%">
      <a href="docs/examples/topic-scoping.md"><img src="https://raw.githubusercontent.com/wp-a/nature-academic-search/main/docs/assets/academic-search-topic-scoping.png" width="300" alt="Multi-source topic scoping with per-source status"></a><br>
      <a href="docs/examples/topic-scoping.md"><strong>Topic Scoping Record</strong></a>
    </td>
    <td align="center" width="33%">
      <a href="docs/examples/citation-verification.md"><img src="https://raw.githubusercontent.com/wp-a/nature-academic-search/main/docs/assets/academic-search-citation-verification.png" width="300" alt="Field-level citation verification catching DOI mismatch"></a><br>
      <a href="docs/examples/citation-verification.md"><strong>Citation Audit Record</strong></a>
    </td>
    <td align="center" width="33%">
      <a href="docs/examples/pubmed-mesh.md"><img src="https://raw.githubusercontent.com/wp-a/nature-academic-search/main/docs/assets/academic-search-pubmed-mesh.png" width="300" alt="PubMed MeSH descriptor lookup and query construction"></a><br>
      <a href="docs/examples/pubmed-mesh.md"><strong>PubMed / MeSH Record</strong></a>
    </td>
  </tr>
</table>

---

## 30-Second Installation

Requires Python 3.10+ and [`uv`](https://docs.astral.sh/uv/getting-started/installation/). Set `export PUBMED_EMAIL=researcher@example.com` for NCBI PubMed / MeSH requests.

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

**Cursor / Claude Desktop / Windsurf / Cline / Cherry Studio (`mcpServers`)**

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

---

## Standalone CLI & YAML Workflows

```bash
uv tool install nature-academic-search

# Connectivity check across all 7 scholarly APIs + optional LLM relay
nature-academic-search preflight

# Field-level citation verification & 1-hop citation graph
nature-academic-search verify 10.1038/nature14539 \
  --expected-title "Large language models for clinical diagnosis" \
  --expected-authors "Smith" --expected-year 2024 --expected-journal "Nature"
nature-academic-search verify 10.1371/journal.pdig.0000198 --include-relations --relation both --rows 10

# Auditable literature review workflow (exports verified RIS & BibTeX)
nature-academic-search workflow run --file review.yml --output workflow-artifacts/run-01 --approve
```

**Scope Disclosure:** Does **not** connect to Google Scholar, Web of Science, Scopus, Embase, CNKI, or Wanfang. Supplement with institutional databases when conducting formal PRISMA systematic reviews.

---

## Optional LLM Gateway: WPIRONMAN AI

Configure **[WPIRONMAN AI Gateway](https://api.wpironman.top)** to unlock **automatic CJK/natural-language query translation** (`search --translate` & YAML workflows) and **batched abstract screening** (`screen`), or use the same API key across Codex, Claude Code, and Cursor:

```bash
export ACADEMIC_SEARCH_LLM_BASE_URL=https://api.wpironman.top/v1
export ACADEMIC_SEARCH_LLM_API_KEY=your-relay-key
export ACADEMIC_SEARCH_LLM_MODEL=your-model
export ACADEMIC_SEARCH_LLM_PROTOCOL=responses_http

nature-academic-search search "生成式 AI 在医学教育中的应用与风险" --translate --rows 5
```

- **Console:** [WPIRONMAN AI API Gateway](https://api.wpironman.top) · **Web Workbench:** [WPIRONMAN Chat](https://chat.wpironman.top)

---

## Documentation

- [Installation & Client Setup](docs/installation.md) · [CLI & MCP Usage Guide](docs/usage.md) · [Agent Skill Instructions](SKILL.md) · [Maintenance Runbook](docs/maintenance.md)

If Academic Paper Search saves you from a bad citation or streamlines your literature review, please give it a **⭐ [Star on GitHub](https://github.com/wp-a/nature-academic-search)**!

[MIT License](LICENSE) · [简体中文文档](README.md) · [CITATION.cff](CITATION.cff) · [TensorBlock MCP Server Directory](https://tensorblock.co/mcp/servers/github-wp-a-nature-academic-search-24b4493d)
