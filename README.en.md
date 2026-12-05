# Academic Paper Search

**Evidence-preserving Academic Literature Search, Hallucinated Citation Verification, and Citation Graph MCP Server + Agent Skill + CLI**

Search scholarly publications and clinical trials across **CrossRef, PubMed, arXiv, OpenAlex, Europe PMC, Semantic Scholar, and ClinicalTrials.gov**, validate NCBI **MeSH** descriptors, catch hallucinated or mismatched AI citations field by field, and export verified records to **Zotero, EndNote, and Overleaf (RIS, BibTeX, NBIB, ENW)**.

[![CI](https://github.com/wp-a/nature-academic-search/actions/workflows/ci.yml/badge.svg)](https://github.com/wp-a/nature-academic-search/actions/workflows/ci.yml) [![PyPI](https://img.shields.io/pypi/v/nature-academic-search.svg)](https://pypi.org/project/nature-academic-search/) [![Downloads](https://img.shields.io/pypi/dm/nature-academic-search.svg)](https://pypi.org/project/nature-academic-search/) [![Python](https://img.shields.io/pypi/pyversions/nature-academic-search.svg)](https://pypi.org/project/nature-academic-search/) [![License](https://img.shields.io/github/license/wp-a/nature-academic-search.svg)](LICENSE) [![GitHub stars](https://img.shields.io/github/stars/wp-a/nature-academic-search?style=social)](https://github.com/wp-a/nature-academic-search/stargazers)

[简体中文](README.md) · **English** · [Quick Start](#30-second-quick-start) · [Why Academic Paper Search](#why-academic-paper-search) · [MCP Tools & CLI](#mcp-tools--cli) · [Optional AI Gateway](#optional-llm-gateway-wpironman-ai) · [Documentation](#documentation)

> 🚀 **Optional Companion Model Service: [WPIRONMAN AI Gateway](https://api.wpironman.top) · [WPIRONMAN Chat Workbench](https://chat.wpironman.top)**
> Need a unified OpenAI-compatible API endpoint (`responses` & `chat/completions`) for Codex, Claude Code, Cursor, or automated workflow screening and multilingual query translation? Manage keys and quotas in one console. *Strictly optional model layer — never treated as a scholarly source; all academic searches and verifications work standalone.*

---

## Why Academic Paper Search?

General-purpose LLMs frequently fabricate plausible-sounding paper titles or attach a **real, resolvable DOI to the wrong title, author, and year**. **Academic Paper Search** gives AI coding and research agents deterministic, auditable scholarly tools:

| Capability | Generic LLM Prompting | Academic Paper Search |
|---|---|---|
| **Citation Verification** | Hallucinates citations or trusts a DOI without checking metadata | Resolves DOI / PMID / PMCID / arXiv / OpenAlex IDs and compares title, authors, year, and journal (`verified`, `mismatch`, `not_found`, `manual_needed`) |
| **Multi-Source Discovery** | Single web search or stale training cutoff | Concurrent search across 5 default scholarly APIs + explicit **Semantic Scholar** enrichment + separate **ClinicalTrials.gov** trial search |
| **Biomedical MeSH Queries** | Ad-hoc keyword guessing | Validates official **NCBI MeSH** descriptors & unique IDs via `lookup_mesh` before building PubMed queries |
| **Citation Graphs & Export** | Manual copy-paste with silent omissions | Bounded 1–2 hop `citing → cited` citation graphs + verified-only export to **RIS, BibTeX, NBIB, and ENW** |

Works out of the box with **Codex CLI / Desktop**, **Claude Code**, **DeepSeek Harness**, **Cursor**, **Windsurf**, **Claude Desktop**, **Cline**, **Cherry Studio**, and any standard MCP (`stdio`) client.

---

## 30-Second Quick Start

Requires Python 3.10+ and [`uv`](https://docs.astral.sh/uv/getting-started/installation/). For PubMed / MeSH E-utilities access, set a contact email in your client launch environment: `export PUBMED_EMAIL=researcher@example.com`.

### Option 1: One-Command Plugin Install (Codex & Claude Code)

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

### Option 2: Universal MCP Config (Cursor, Claude Desktop, Windsurf, Cline, Cherry Studio)

Add to `.cursor/mcp.json` or `claude_desktop_config.json`:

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

### Verify Your Setup: Catch a Mismatched Citation

Start a fresh session and paste this intentionally mismatched reference (a real *Nature* DOI paired with a fabricated 2024 clinical title):

```text
Use nature-academic-search to verify this citation by DOI. Compare the title,
first author, year, and journal field by field, and report the verification status:
Smith et al. (2024). Large language models for clinical diagnosis. Nature.
DOI: 10.1038/nature14539
```

**Expected status: `mismatch`.** `10.1038/nature14539` resolves to Yann LeCun, Yoshua Bengio, and Geoffrey Hinton's *Deep learning* (2015) — catching the fabricated title, author, and year while preserving source provenance.

---

## Real-World Verified Examples

<table>
  <tr>
    <td align="center" width="33%">
      <a href="docs/examples/topic-scoping.md"><img src="https://raw.githubusercontent.com/wp-a/nature-academic-search/main/docs/assets/academic-search-topic-scoping.png" width="300" alt="Multi-source topic scoping with per-source status"></a><br>
      <strong>Topic Scoping</strong><br>
      Deduplicated candidates with source-level success & rate-limit audit.
    </td>
    <td align="center" width="33%">
      <a href="docs/examples/citation-verification.md"><img src="https://raw.githubusercontent.com/wp-a/nature-academic-search/main/docs/assets/academic-search-citation-verification.png" width="300" alt="Field-level citation verification catching DOI mismatch"></a><br>
      <strong>Hallucinated Citation Check</strong><br>
      Valid DOI, wrong title/author/year flagged as <code>mismatch</code>.
    </td>
    <td align="center" width="33%">
      <a href="docs/examples/pubmed-mesh.md"><img src="https://raw.githubusercontent.com/wp-a/nature-academic-search/main/docs/assets/academic-search-pubmed-mesh.png" width="300" alt="PubMed MeSH descriptor lookup and query construction"></a><br>
      <strong>PubMed / MeSH Strategy</strong><br>
      Verified MeSH headings & IDs combined with free-text terms.
    </td>
  </tr>
</table>

---

## MCP Tools & CLI

### Four Focused MCP Tools

| Tool | Purpose | Key Arguments |
|---|---|---|
| `search_papers` | Multi-source search, deduplication, date/author/type filtering & local relevance ranking | `query`, `sources`, `rows`, `filters`, `ranking`, `entity_type`, `enrich` |
| `get_paper_by_id` | Identifier resolution (DOI, PMID, PMCID, modern & pre-2007 arXiv, OpenAlex, S2, NCT), field-level `expected` verification & 1–2 hop citation graphs | `id`, `id_type`, `expected`, `include_relations`, `relation`, `depth`, `rows` |
| `get_citation` | Formatted bibliography string via CrossRef content negotiation or metadata fallback | `id`, `id_type`, `style` (`apa`, `nature`, `ieee`, `vancouver`, `chicago`, `mla`) |
| `lookup_mesh` | Official NCBI MeSH descriptor & unique UI lookup | `term` |

### Standalone CLI & Declarative YAML Workflows

```bash
uv tool install nature-academic-search

# Check endpoint connectivity across all 7 scholarly APIs
nature-academic-search preflight

# Multi-source search with date & author filters
nature-academic-search search "generative AI medical education" \
  --date-from 2022-01-01 --ranking relevance --rows 5

# Verify metadata or inspect 1-hop incoming/outgoing citation graph
nature-academic-search verify 10.1038/nature14539 \
  --expected-title "Deep learning" --expected-authors "LeCun et al." --expected-year 2015
nature-academic-search verify 10.1038/nature14539 --include-relations --relation both --rows 10

# Run an auditable literature review workflow (exports verified RIS & BibTeX)
nature-academic-search workflow run --file review.yml --output workflow-artifacts/run-01 --approve
```

**Scope Disclosure:** This package does **not** connect to Google Scholar, Web of Science, Scopus, Embase, CNKI, or Wanfang. Supplement with institutional databases when conducting formal PRISMA systematic reviews.

---

## Optional LLM Gateway: WPIRONMAN AI

To enable **multilingual query translation** (`nature-academic-search search "..." --translate` or CJK questions in YAML workflows) and **batched abstract screening** (`screen` workflow step), or to power your local Codex / Claude Code / Cursor agents with a unified API key:

```bash
export ACADEMIC_SEARCH_LLM_BASE_URL=https://api.wpironman.top/v1
export ACADEMIC_SEARCH_LLM_API_KEY=your-relay-key
export ACADEMIC_SEARCH_LLM_MODEL=your-model
export ACADEMIC_SEARCH_LLM_PROTOCOL=responses_http
```

- Supports both OpenAI `responses_http` (standard HTTP, no WebSocket required) and `chat_completions`.
- Sends only titles, abstracts, and identifiers by default (`privacy.allow_full_text: false`).
- **Console:** [WPIRONMAN AI API Gateway](https://api.wpironman.top) · **Web Workbench:** [WPIRONMAN Chat](https://chat.wpironman.top)

---

## Documentation

- [Installation & Client Setup](docs/installation.md) — PyPI, source, Codex/Claude plugins, DeepSeek Harness Bundle, and troubleshooting
- [CLI & MCP Usage Guide](docs/usage.md) — Tool schemas, output contracts, and workflow artifacts
- [Agent Skill Instructions](SKILL.md) — Routing rules and scholarly evidence guardrails
- [Maintenance & Release Runbook](docs/maintenance.md) — Testing, wheel smoke gates, and OIDC Trusted Publishing

**Note:** Package technical ID is `nature-academic-search` (display name **Academic Paper Search**). Coverage spans seven cross-disciplinary scholarly registries and is not affiliated with Nature Portfolio.

If this project saves you time verifying citations and organizing literature, please consider giving it a **⭐ [Star on GitHub](https://github.com/wp-a/nature-academic-search)**!

[MIT License](LICENSE) · [简体中文文档](README.md) · [CITATION.cff](CITATION.cff) · [TensorBlock MCP Server Directory](https://tensorblock.co/mcp/servers/github-wp-a-nature-academic-search-24b4493d)
