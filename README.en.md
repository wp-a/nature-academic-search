# Academic Paper Search

[![CI](https://github.com/wp-a/nature-academic-search/actions/workflows/ci.yml/badge.svg)](https://github.com/wp-a/nature-academic-search/actions/workflows/ci.yml) [![PyPI](https://img.shields.io/pypi/v/nature-academic-search.svg)](https://pypi.org/project/nature-academic-search/) [![Python](https://img.shields.io/pypi/pyversions/nature-academic-search.svg)](https://pypi.org/project/nature-academic-search/) [![MIT](https://img.shields.io/badge/license-MIT-19765f)](LICENSE)

[简体中文](README.md) · **English** · [Quick start](#quick-start) · [Install](#install) · [Search and export](#search-and-export) · [Verification results](#verification-results)

**Does that DOI point to the paper you meant to cite?** Search multiple scholarly databases, check references field by field, follow citation links and export records to Zotero, EndNote or Overleaf. Use an agent skill, an MCP server or the standalone CLI.

<picture>
  <source media="(min-width: 1px)" srcset="docs/assets/hero-audit-showcase-en.svg">
  <img width="100%" src="https://raw.githubusercontent.com/wp-a/nature-academic-search/main/docs/assets/hero-audit-showcase-en.svg" alt="Deliberately mismatched citation: the journal matches, but Crossref returns Deep learning, published in 2015, for DOI 10.1038/nature14539.">
</picture>

**Two real papers can make one bad citation.** This example deliberately pairs the title and year of *Attention Is All You Need* with the [DOI for *Deep learning*](https://doi.org/10.1038/nature14539). A link checker would miss the error.

## Quick start

With Python 3.10+ and [uv](https://docs.astral.sh/uv/getting-started/installation/), run this in a terminal. No model key is needed. The optional [WPIRONMAN AI gateway](https://api.wpironman.top) rewrites queries and screens abstracts; it is not a scholarly source.

```bash
uvx nature-academic-search verify 10.1038/nature14539 \
  --expected-title "Attention Is All You Need" \
  --expected-year 2017 --expected-journal Nature
```

| Field | Supplied citation | Crossref record | Result |
| --- | --- | --- | --- |
| Title | Attention Is All You Need | **Deep learning** | `mismatch` |
| Year | 2017 | **2015** | `mismatch` |
| Journal | Nature | Nature | `match` |

**Read `verification.status` in the JSON.** This example returns `mismatch`. Change the title to `Deep learning` and the year to `2015` and the same DOI returns `verified`. Before editing your bibliography, check which paper the sentence actually refers to.

<details>
<summary>Inspect the verification object returned by the CLI</summary>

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

Passing an ID alone retrieves a record. Supply `--expected-*` fields to compare it with your draft. A successful command can still report a mismatch.

</details>

## Install

Choose one interface. For PubMed or MeSH requests, set `PUBMED_EMAIL` to a real contact address in your client’s environment.

<details>
<summary><strong>Codex / Claude Code</strong> · Install the skill and MCP server</summary>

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

Your client must be able to find `uvx`. If the pinned package is unavailable, follow the [source installation instructions](docs/installation.md).

</details>

<details>
<summary><strong>Cursor / Claude Desktop and other MCP clients</strong> · Configure stdio</summary>

Merge this entry into your client’s `mcpServers` and replace the sample email. The version matches the plugin configuration in this repository.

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

The [four MCP tools](docs/usage.md) are `search_papers` for discovery, `get_paper_by_id` for retrieval, verification and graphs, `lookup_mesh` for subject headings, and `get_citation` for formatting.

</details>

<details>
<summary><strong>Terminal / Python projects</strong> · Install the standalone CLI</summary>

```bash
uv tool install nature-academic-search
nature-academic-search --version
nature-academic-search preflight
```

For one-off commands, use `uvx` as in the quick start. [More installation options](docs/installation.md) · [DeepSeek Harness](https://github.com/wp-a/dsh-academic-paper-search)

</details>

**Try this in your agent:**

```text
Use $nature-academic-search to check my references.
Flag conflicting titles, authors, years, venues and identifiers.
Report any retraction signals and their sources.
For entries without DOIs, find candidates and look them up by ID.
Separate ambiguous records. Export only verified papers to BibTeX.
```

## Search and export

**Start by checking which sources actually responded.** This example requests up to three records each from Crossref and OpenAlex.

```bash
uvx nature-academic-search search "retrieval augmented generation" \
  --sources crossref,openalex --rows 3
```

Inspect `sources_succeeded`, `sources_skipped` and `errors` before reading the shortlist. Save `search_run` alongside your results to preserve the query, record counts before and after deduplication, and a result fingerprint.

| Goal | Start here | What to inspect |
| --- | --- | --- |
| Scope a topic | [Multi-source search](docs/examples/topic-scoping.md) | Record provenance, duplicates and conflicting fields |
| Expand a reading list | [Citation graphs](docs/usage.md) | Which paper cites which, who reported the link and whether the graph was truncated |
| Build a PubMed query | [MeSH example](docs/examples/pubmed-mesh.md) | Preferred headings, IDs and free-text alternatives |
| Separate trials from publications | [Source guide](references/source-tiers.md) | Use `--entity-type trial` for registry records and keep NCT identifiers |
| Import into Zotero, EndNote or Overleaf | [Citation formats](references/citation-files.md) | Workflows export RIS and BibTeX. The converter also supports NBIB and ENW. |

<details>
<summary><strong>Copy a YAML workflow: search, verify and export RIS and BibTeX</strong></summary>

Save this as `review.yml`. These steps do not require a language model.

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

The first run writes only `plan.json`. Review the question, sources and limits, then append `--approve` to run the plan. By default, only `verified` publications are exported. With `screen` enabled, each record also needs an explicit `include` decision. Inspect `results.json` and `verification.json` for records left out of the export.

If you already have identifiers and only need to download or convert records, use `citation`. It does not compare them with your original references. [Workflow guide](references/search-workflows.md)

</details>

<details>
<summary><strong>Which databases are covered?</strong></summary>

The default publication sources are Crossref, PubMed, arXiv, OpenAlex and Europe PMC. Request Semantic Scholar explicitly if needed. ClinicalTrials.gov is queried separately for trial registrations. Keep preprints, trial records and published articles distinct.

There are no connectors for Google Scholar, Web of Science, Scopus, Embase, CNKI or Wanfang. A failed or rate-limited source is a gap in coverage, not evidence that no relevant work exists.

</details>

## Verification results

| `verification.status` | Meaning | Next step |
| --- | --- | --- |
| `verified` | The compared fields match. | Read the paper to confirm it supports the cited claim. |
| `mismatch` | At least one field conflicts. | Compare `expected` with `actual` and identify the intended source. |
| `manual_needed` | A field is missing or cannot be checked. | Consult the publisher’s record or add an identifier. |
| `not_found` | The identifier lookup found no record. | Check the identifier, version and source before citing. |
| `retracted` | A retraction, withdrawal or related notice was detected. | Inspect the notice and identify which article it concerns. |

**A record can have a mismatch and a retraction signal.** In 0.3.5, `mismatch` takes precedence. Also check `verification.retracted` and any `retraction_details`. The absence of a flag does not rule out a retraction. [Field-by-field examples](docs/examples/citation-verification.md)

<details>
<summary><strong>Optional: query translation and abstract screening</strong></summary>

Configure the [WPIRONMAN AI gateway](https://api.wpironman.top) to translate Chinese research questions into English queries with `search --translate`, or add `screen` to a workflow. Search, verification and export work independently.

```bash
export ACADEMIC_SEARCH_LLM_BASE_URL=https://api.wpironman.top/v1
export ACADEMIC_SEARCH_LLM_PROTOCOL=responses_http
```

Set `ACADEMIC_SEARCH_LLM_API_KEY` and `ACADEMIC_SEARCH_LLM_MODEL` locally. Only send queries or abstracts you can share with the selected provider. [Configuration guide](docs/usage.md) · [WPIRONMAN Chat](https://chat.wpironman.top)

</details>

---

[Installation](docs/installation.md) · [CLI and MCP](docs/usage.md) · [Skill](SKILL.md) · [Maintenance](docs/maintenance.md) · [Tutorial](https://www.wpironman.top/2026/07/academic-paper-search-reproducible-literature-search/) · [Report an issue](https://github.com/wp-a/nature-academic-search/issues)

Academic Paper Search is distributed as `nature-academic-search`. It covers multiple disciplines and is not affiliated with Nature Portfolio.

[MIT License](LICENSE) · [Cite the project](CITATION.cff) · [TensorBlock MCP Server Directory](https://tensorblock.co/mcp/servers/github-wp-a-nature-academic-search-24b4493d)
