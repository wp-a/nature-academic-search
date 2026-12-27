"""Command-line entry point for the academic search package."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from argparse import Namespace
from collections.abc import Sequence
from typing import Any

from . import __version__


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="nature-academic-search",
        description="Search, verify, and export academic literature records.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("serve", help="Run the MCP server over stdio")
    search_parser = subparsers.add_parser(
        "search",
        help="Search publications or trial registrations",
    )
    search_parser.add_argument("query", help="Search keywords or query string")
    search_parser.add_argument("--rows", type=int, default=5, help="Results per source")
    search_parser.add_argument(
        "--sources",
        help="Comma-separated source names; defaults follow entity type",
    )
    search_parser.add_argument(
        "--entity-type",
        default="publication",
        choices=("publication", "trial"),
    )
    search_parser.add_argument(
        "--ranking",
        default="relevance",
        choices=("relevance", "none"),
    )
    search_parser.add_argument(
        "--enrich",
        help="Comma-separated enrichers, currently semantic_scholar",
    )
    search_parser.add_argument(
        "--translate",
        action="store_true",
        help=(
            "Rewrite Chinese or natural-language questions into English academic queries "
            "via the configured OpenAI-compatible relay (e.g. https://api.wpironman.top/v1)"
        ),
    )
    search_parser.add_argument("--date-from", help="Filter start date (YYYY-MM-DD)")
    search_parser.add_argument("--date-to", help="Filter end date (YYYY-MM-DD)")
    search_parser.add_argument("--author", help="Filter by author name")
    search_parser.add_argument("--language", help="Filter by 2- or 3-letter language code")
    search_parser.add_argument(
        "--document-type",
        help="Comma-separated publication types (e.g. journal-article)",
    )
    search_parser.add_argument(
        "--identifiers",
        help="Comma-separated strong identifiers to post-filter merged results",
    )
    verify_parser = subparsers.add_parser(
        "verify",
        help="Resolve an identifier, compare expected metadata, or expand citation graphs",
    )
    verify_parser.add_argument("id", help="DOI, PMID, PMCID, arXiv, OpenAlex, NCT, or URL")
    verify_parser.add_argument("--id-type", default="auto")
    verify_parser.add_argument("--expected-title")
    verify_parser.add_argument("--expected-year", type=int)
    verify_parser.add_argument("--expected-journal")
    verify_parser.add_argument("--expected-authors", help="Comma-separated author names")
    verify_parser.add_argument("--expected-doi")
    verify_parser.add_argument("--expected-pmid")
    verify_parser.add_argument(
        "--include-relations",
        action="store_true",
        help="Attach a bounded citation graph to the resolved publication",
    )
    verify_parser.add_argument(
        "--relation",
        default="both",
        choices=("references", "cited_by", "both"),
        help="Citation graph direction when --include-relations is set",
    )
    verify_parser.add_argument(
        "--depth",
        type=int,
        default=1,
        choices=(1, 2),
        help="Citation expansion depth (1 or 2)",
    )
    verify_parser.add_argument(
        "--rows",
        type=int,
        default=20,
        help="Maximum neighbors per source and direction (1-100)",
    )
    verify_parser.add_argument(
        "--relation-sources",
        help="Comma-separated sources for citation graph expansion",
    )
    subparsers.add_parser(
        "preflight",
        help="Check academic source connectivity",
    )
    subparsers.add_parser(
        "citation",
        help="Download and convert citations (nbib, ris, bib, enw)",
    )
    subparsers.add_parser(
        "install",
        help="Register the package with Codex, Claude Code, or both",
    )
    workflow_parser = subparsers.add_parser(
        "workflow",
        help="Run a local declarative research workflow",
    )
    workflow_subparsers = workflow_parser.add_subparsers(dest="workflow_command", required=True)
    workflow_run = workflow_subparsers.add_parser("run", help="Run a YAML workflow")
    workflow_run.add_argument("--file", required=True, help="Workflow YAML path")
    workflow_run.add_argument(
        "--output",
        default="workflow-artifacts",
        help="Artifact directory (default: workflow-artifacts)",
    )
    workflow_run.add_argument(
        "--approve",
        action="store_true",
        help="Approve the plan and allow source retrieval",
    )
    memory_parser = subparsers.add_parser(
        "memory",
        help="Opt-in Claude-Mem (:37777) session memory bridge",
    )
    memory_subparsers = memory_parser.add_subparsers(dest="memory_command", required=True)
    for action_name, help_text in (
        ("status", "Check opt-in Claude-Mem worker health"),
        ("mcp-config", "Print pinned disabled-by-default Claude-Mem MCP presets"),
    ):
        action_parser = memory_subparsers.add_parser(action_name, help=help_text)
        action_parser.add_argument("--enable", action="store_true", help="Enable for this command")
        action_parser.add_argument("--project", help="Explicit project scope override")

    search_mem_parser = memory_subparsers.add_parser(
        "search",
        help="Search project-isolated Claude-Mem observations",
    )
    search_mem_parser.add_argument("query", help="Memory search query")
    search_mem_parser.add_argument("--limit", type=int, default=10, help="Maximum observations")
    search_mem_parser.add_argument("--project", help="Explicit project scope")
    search_mem_parser.add_argument("--enable", action="store_true", help="Enable for this command")

    recall_mem_parser = memory_subparsers.add_parser(
        "recall",
        help="Run 3-step progressive disclosure recall from Claude-Mem",
    )
    recall_mem_parser.add_argument("query", help="Recall query")
    recall_mem_parser.add_argument("--limit", type=int, default=5, help="Maximum observations")
    recall_mem_parser.add_argument("--project", help="Explicit project scope")
    recall_mem_parser.add_argument("--enable", action="store_true", help="Enable for this command")

    save_mem_parser = memory_subparsers.add_parser(
        "save",
        help="Save a redacted note when allow_save is explicitly enabled",
    )
    save_mem_parser.add_argument("text", help="Observation text")
    save_mem_parser.add_argument("--title", default="", help="Optional observation title")
    save_mem_parser.add_argument("--project", help="Explicit project scope")
    save_mem_parser.add_argument("--enable", action="store_true", help="Enable for this command")
    save_mem_parser.add_argument(
        "--allow-save",
        action="store_true",
        help="Explicitly allow writing to /api/memory/save",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    arguments = list(argv) if argv is not None else sys.argv[1:]

    if arguments and arguments[0] == "preflight":
        from .preflight import main as preflight_main

        return preflight_main(arguments[1:])
    if arguments and arguments[0] == "citation":
        from .citation import main as citation_main

        result = citation_main(arguments[1:])
        return int(result or 0)
    if arguments and arguments[0] == "install":
        from .installer import main as installer_main

        return installer_main(arguments[1:])

    args = build_parser().parse_args(arguments)
    if args.command == "serve":
        from .server import main as server_main

        server_main()
        return 0
    if args.command == "search":
        from .server import search_papers

        effective_query = args.query
        translation_meta: dict[str, Any] | None = None
        if args.translate:
            from .relay import OpenAICompatibleRelay

            relay = OpenAICompatibleRelay.from_env()
            if relay is None:
                return _print_json(
                    json.dumps(
                        {
                            "error": (
                                "LLM relay is not configured for --translate. "
                                "Set ACADEMIC_SEARCH_LLM_API_KEY and ACADEMIC_SEARCH_LLM_MODEL "
                                "(default gateway: https://api.wpironman.top/v1)."
                            )
                        },
                        ensure_ascii=False,
                        indent=2,
                    )
                )
            try:
                translated = relay.translate_search_query(
                    args.query, entity_type=args.entity_type
                )
            except Exception as exc:
                return _print_json(
                    json.dumps({"error": str(exc)}, ensure_ascii=False, indent=2)
                )
            effective_query = translated["english_query"]
            translation_meta = {
                "original_query": args.query,
                **translated,
            }

        # search_papers is a coroutine function (required for MCP stdio
        # dispatch); the CLI has no running event loop, so drive it here.
        raw_payload = asyncio.run(
            search_papers(
                effective_query,
                sources=_csv(args.sources),
                rows=args.rows,
                entity_type=args.entity_type,
                enrich=_csv(args.enrich),
                filters=_search_filters(args) or None,
                ranking=args.ranking,
            )
        )
        if translation_meta is not None:
            try:
                parsed_payload = json.loads(raw_payload)
                if isinstance(parsed_payload, dict) and not parsed_payload.get("error"):
                    parsed_payload["query_translation"] = translation_meta
                    raw_payload = json.dumps(parsed_payload, ensure_ascii=False, indent=2)
            except json.JSONDecodeError:
                pass
        return _print_json(raw_payload)
    if args.command == "verify":
        from .server import get_paper_by_id

        verify_kwargs: dict[str, Any] = {
            "id_type": args.id_type,
            "expected": _expected_metadata(args) or None,
        }
        if args.include_relations:
            verify_kwargs.update(
                {
                    "include_relations": True,
                    "relation": args.relation,
                    "depth": args.depth,
                    "rows": args.rows,
                    "relation_sources": _csv(args.relation_sources),
                }
            )
        return _print_json(get_paper_by_id(args.id, **verify_kwargs))
    if args.command == "workflow" and args.workflow_command == "run":
        from .relay import OpenAICompatibleRelay
        from .workflow import WorkflowRunner, WorkflowSpec

        try:
            workflow = WorkflowSpec.from_yaml(args.file)
            result = WorkflowRunner(provider=OpenAICompatibleRelay.from_env()).run(
                workflow,
                args.output,
                approve=args.approve,
            )
        except Exception as exc:
            print(json.dumps({"error": str(exc)}, ensure_ascii=False))
            return 1
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return int(result.get("status") == "failed")
    if args.command == "memory":
        return _run_memory_command(args)
    return 0


def _run_memory_command(args: Namespace) -> int:
    from .claude_mem import ClaudeMemClient, get_claude_mem_mcp_servers
    from .config import get_config

    cfg = get_config().claude_mem
    if getattr(args, "enable", False):
        cfg.enabled = True
    if getattr(args, "allow_save", False):
        cfg.allow_save = True
    if getattr(args, "project", None):
        cfg.project = args.project

    if args.memory_command == "mcp-config":
        payload = get_claude_mem_mcp_servers(enabled=cfg.enabled)
        return _print_json(json.dumps(payload, ensure_ascii=False, indent=2))

    client = ClaudeMemClient(cfg)
    try:
        if args.memory_command == "status":
            result = client.health()
        elif args.memory_command == "search":
            result = client.search(args.query, limit=args.limit)
        elif args.memory_command == "recall":
            result = client.recall(args.query, limit=args.limit)
        elif args.memory_command == "save":
            result = client.save(args.text, title=args.title)
        else:
            result = {"ok": False, "error": f"Unsupported memory command: {args.memory_command}"}
    except ValueError as exc:
        result = {"ok": False, "error": str(exc)}
    return _print_json(json.dumps(result, ensure_ascii=False, indent=2))


def _csv(value: str | None) -> list[str] | None:
    if not value:
        return None
    items = [item.strip() for item in value.split(",") if item.strip()]
    return items or None


def _search_filters(args: Namespace) -> dict[str, Any]:
    filters: dict[str, Any] = {}
    if getattr(args, "date_from", None):
        filters["date_from"] = args.date_from
    if getattr(args, "date_to", None):
        filters["date_to"] = args.date_to
    if getattr(args, "author", None):
        filters["author"] = args.author
    if getattr(args, "language", None):
        filters["language"] = args.language
    doc_types = _csv(getattr(args, "document_type", None))
    if doc_types:
        filters["document_type"] = doc_types
    identifiers = _csv(getattr(args, "identifiers", None))
    if identifiers:
        filters["identifiers"] = identifiers
    return filters


def _expected_metadata(args: Namespace) -> dict[str, Any]:
    expected: dict[str, Any] = {}
    if args.expected_title:
        expected["title"] = args.expected_title
    if args.expected_year is not None:
        expected["year"] = args.expected_year
    if args.expected_journal:
        expected["journal"] = args.expected_journal
    if args.expected_authors:
        expected["authors"] = [
            item.strip() for item in args.expected_authors.split(",") if item.strip()
        ]
    if args.expected_doi:
        expected["doi"] = args.expected_doi
    if args.expected_pmid:
        expected["pmid"] = args.expected_pmid
    return expected


def _print_json(payload: str) -> int:
    print(payload)
    try:
        data = json.loads(payload)
    except json.JSONDecodeError:
        return 1
    if isinstance(data, dict) and data.get("error"):
        return 1
    return 0
