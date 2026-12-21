from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from pytest import CaptureFixture

ROOT = Path(__file__).resolve().parents[1]


def run_module(*args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src")
    return subprocess.run(
        [sys.executable, "-m", "nature_academic_search", *args],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_module_help_lists_supported_commands() -> None:
    completed = run_module("--help")

    assert completed.returncode == 0, completed.stderr
    for command in ("serve", "search", "verify", "preflight", "citation", "install", "workflow"):
        assert command in completed.stdout


def test_version_comes_from_package_metadata() -> None:
    completed = run_module("--version")

    assert completed.returncode == 0, completed.stderr
    assert completed.stdout.strip() == "nature-academic-search 0.3.5"


def test_preflight_help_does_not_access_network() -> None:
    completed = run_module("preflight", "--help")

    assert completed.returncode == 0, completed.stderr
    assert "Check academic source connectivity" in completed.stdout


def test_legacy_preflight_script_delegates_to_packaged_command() -> None:
    completed = subprocess.run(
        [sys.executable, "scripts/preflight.py", "--help"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert "Check academic source connectivity" in completed.stdout


def test_citation_help_preserves_legacy_formats() -> None:
    completed = run_module("citation", "--help")

    assert completed.returncode == 0, completed.stderr
    for citation_format in ("nbib", "ris", "bib", "enw"):
        assert citation_format in completed.stdout


def preflight_config(
    *,
    openalex_api_key: str = "",
    semantic_scholar_api_key: str = "",
) -> SimpleNamespace:
    return SimpleNamespace(
        pubmed_email="researcher@example.org",
        pubmed_api_key="ncbi-secret",
        crossref_mailto="researcher@example.org",
        crossref_timeout=15,
        arxiv_timeout=30,
        openalex_api_key=openalex_api_key,
        openalex_timeout=20,
        semantic_scholar_api_key=semantic_scholar_api_key,
        semantic_scholar_timeout=20,
        europe_pmc_timeout=20,
        clinicaltrials_gov_timeout=20,
    )


def test_preflight_reports_all_sources_and_isolates_failures() -> None:
    from nature_academic_search import preflight

    def probe(endpoint: dict, _: SimpleNamespace) -> dict:
        if endpoint["source"] == "europe_pmc":
            return {"ok": False, "time": 0.2, "error": "HTTP 503", "metadata": {}}
        metadata = (
            {"data_version": "2026-07-20"}
            if endpoint["source"] == "clinicaltrials_gov"
            else {}
        )
        return {"ok": True, "time": 0.1, "error": None, "metadata": metadata}

    with (
        patch.object(preflight, "get_config", return_value=preflight_config()),
        patch.object(preflight, "_probe_endpoint", side_effect=probe) as probe_endpoint,
    ):
        results = preflight.check_endpoints()

    assert list(results) == [
        "crossref",
        "pubmed",
        "arxiv",
        "openalex",
        "europe_pmc",
        "semantic_scholar",
        "clinicaltrials_gov",
    ]
    assert results["europe_pmc"]["ok"] is False
    assert results["crossref"]["ok"] is True
    assert results["clinicaltrials_gov"]["metadata"]["data_version"] == (
        "2026-07-20"
    )
    assert results["semantic_scholar"]["ok"] is True
    assert results["semantic_scholar"]["skipped"] is True
    assert results["semantic_scholar"]["credential"] == {
        "name": "SEMANTIC_SCHOLAR_API_KEY",
        "status": "missing",
    }
    assert results["openalex"]["access_mode"] == "anonymous"
    assert probe_endpoint.call_count == 6
    assert "ncbi-secret" not in repr(results)
    assert "researcher@example.org" not in repr(results)


def test_preflight_runs_semantic_scholar_when_key_is_configured() -> None:
    from nature_academic_search import preflight

    config = preflight_config(
        openalex_api_key="openalex-secret",
        semantic_scholar_api_key="s2-secret",
    )
    successful = {"ok": True, "time": 0.1, "error": None, "metadata": {}}

    with (
        patch.object(preflight, "get_config", return_value=config),
        patch.object(
            preflight,
            "_probe_endpoint",
            return_value=successful,
        ) as probe_endpoint,
    ):
        results = preflight.check_endpoints()

    assert probe_endpoint.call_count == 7
    assert results["semantic_scholar"]["skipped"] is False
    assert results["semantic_scholar"]["credential"]["status"] == "configured"
    assert results["openalex"]["access_mode"] == "keyed"
    assert "openalex-secret" not in repr(results)
    assert "s2-secret" not in repr(results)


def test_clinicaltrials_version_extraction_is_optional() -> None:
    from nature_academic_search.preflight import _extract_clinicaltrials_version

    body = b'{"dataTimestamp":"2026-07-20T00:00:00Z"}'

    assert _extract_clinicaltrials_version(body, {}) == "2026-07-20T00:00:00Z"
    assert _extract_clinicaltrials_version(b"{}", {}) is None


def test_cli_search_help_documents_rows_and_ranking() -> None:
    completed = run_module("search", "--help")

    assert completed.returncode == 0, completed.stderr
    assert "--rows" in completed.stdout
    assert "relevance" in completed.stdout


def test_cli_search_prints_tool_json_without_network() -> None:
    from nature_academic_search.cli import main

    payload = json.dumps(
        {
            "search_run": {
                "query": "generative AI",
                "query_analysis": {"contains_cjk": False, "mesh_required": False},
            },
            "results": [],
        },
        ensure_ascii=False,
    )
    with patch(
        "nature_academic_search.server.search_papers",
        new=AsyncMock(return_value=payload),
    ) as search_papers:
        status = main(["search", "generative AI", "--rows", "3"])

    assert status == 0
    search_papers.assert_called_once()
    assert search_papers.call_args.args[0] == "generative AI"
    assert search_papers.call_args.kwargs["rows"] == 3
    assert search_papers.call_args.kwargs["ranking"] == "relevance"


def test_cli_verify_forwards_expected_metadata() -> None:
    from nature_academic_search.cli import main

    payload = json.dumps({"verification": {"status": "verified"}}, ensure_ascii=False)
    with patch(
        "nature_academic_search.server.get_paper_by_id",
        return_value=payload,
    ) as get_paper_by_id:
        status = main(
            [
                "verify",
                "10.1000/example",
                "--expected-title",
                "Example paper",
                "--expected-year",
                "2024",
            ]
        )

    assert status == 0
    get_paper_by_id.assert_called_once()
    assert get_paper_by_id.call_args.args[0] == "10.1000/example"
    assert get_paper_by_id.call_args.kwargs["expected"] == {
        "title": "Example paper",
        "year": 2024,
    }


def test_citation_preflight_uses_the_unified_skip_aware_reporter() -> None:
    from nature_academic_search import citation, preflight

    results = {
        "semantic_scholar": {
            "ok": True,
            "skipped": True,
            "time": 0.0,
            "error": None,
        }
    }
    with (
        patch.object(preflight, "check_endpoints", return_value=results),
        patch.object(preflight, "print_report", return_value=True) as print_report,
    ):
        status = citation.main(["--preflight"])

    assert status == 0
    print_report.assert_called_once_with(results)


def test_cli_workflow_exits_unsuccessfully_when_all_sources_fail(
    tmp_path: Path, capsys: CaptureFixture[str],
) -> None:
    from nature_academic_search.cli import main
    from nature_academic_search.errors import DataSourceError
    from nature_academic_search.sources.crossref import CrossRefSource

    config = tmp_path / "workflow.yml"
    config.write_text(
        "workflow: smoke\nquestion: deep learning\nsteps: [search, verify, export]\n"
        "search: {sources: [crossref]}\n",
        encoding="utf-8",
    )
    output = tmp_path / "artifacts"

    with patch.object(
        CrossRefSource, "search", side_effect=DataSourceError("crossref", "Request timed out"),
    ):
        exit_code = main(
            ["workflow", "run", "--file", str(config), "--output", str(output), "--approve"],
        )

    result = json.loads(capsys.readouterr().out)
    assert exit_code == 1
    assert result["status"] == "failed"
    assert result["errors"][0]["source"] == "crossref"
    assert (output / "run.json").exists()
    assert not (output / "references.ris").exists()


def test_cli_workflow_verifies_and_exports_without_injected_lookup(tmp_path: Path) -> None:
    from nature_academic_search import server, workflow
    from nature_academic_search.cli import main

    record = {"doi": "10.1038/nature14539", "title": "Deep learning", "year": 2015}
    config = tmp_path / "review.yml"
    config.write_text(
        'workflow: smoke\nquestion: "deep learning"\n'
        'steps: [plan, search, verify, export]\nsearch:\n  sources: [crossref]\n',
        encoding="utf-8",
    )
    output = tmp_path / "artifacts"
    arguments = ["workflow", "run", "--file", str(config), "--output", str(output)]

    async def search(*args: object, **kwargs: object) -> dict:
        return {"results": [record], "errors": None}

    with (
        patch.object(workflow, "search_all", side_effect=search) as searched,
        patch.object(server._crossref, "get_by_doi", return_value=record) as resolved,
        patch("nature_academic_search.relay.OpenAICompatibleRelay.from_env", return_value=None),
    ):
        assert main(arguments) == 0
        searched.assert_not_called()
        resolved.assert_not_called()
        assert main([*arguments, "--approve"]) == 0
        resolved.assert_called_once_with(record["doi"])

    checked = json.loads((output / "verification.json").read_text())[0]
    assert checked["status"] == "verified"
    assert record["doi"] in (output / "references.ris").read_text()


def test_cli_search_translate_rewrites_query_via_relay(capsys) -> None:
    from nature_academic_search.cli import main

    fake_relay = SimpleNamespace(
        translate_search_query=lambda q, entity_type="publication": {
            "english_query": "generative AI medical education",
            "keywords": ["generative AI", "medical education"],
            "mesh_terms": ["Education, Medical"],
        }
    )
    with (
        patch(
            "nature_academic_search.relay.OpenAICompatibleRelay.from_env",
            return_value=fake_relay,
        ),
        patch(
            "nature_academic_search.server.search_papers",
            new=AsyncMock(return_value=json.dumps({"results": [], "result_count": 0})),
        ) as search_mock,
    ):
        exit_code = main(["search", "生成式 AI 医学教育", "--translate", "--rows", "3"])

    assert exit_code == 0
    search_mock.assert_called_once()
    assert search_mock.call_args.args[0] == "generative AI medical education"
    output = json.loads(capsys.readouterr().out)
    assert output["query_translation"]["original_query"] == "生成式 AI 医学教育"
    assert output["query_translation"]["english_query"] == "generative AI medical education"


def test_preflight_check_relay_skips_cleanly_without_credentials(monkeypatch) -> None:
    from nature_academic_search.preflight import check_relay

    monkeypatch.delenv("ACADEMIC_SEARCH_LLM_API_KEY", raising=False)
    monkeypatch.delenv("ACADEMIC_SEARCH_LLM_MODEL", raising=False)
    info = check_relay()

    assert info["ok"] is True
    assert info["skipped"] is True
    assert "api.wpironman.top" in info["skip_reason"]


def test_cli_search_filters_and_verify_relations_pass_through(capsys) -> None:
    from nature_academic_search.cli import main

    with patch(
        "nature_academic_search.server.search_papers",
        new=AsyncMock(return_value=json.dumps({"results": [], "result_count": 0})),
    ) as search_mock:
        code = main(
            [
                "search",
                "deep learning",
                "--date-from",
                "2023-01-01",
                "--date-to",
                "2025-12-31",
                "--author",
                "LeCun",
                "--language",
                "en",
                "--document-type",
                "journal-article",
            ]
        )

    assert code == 0
    assert search_mock.call_args.kwargs["filters"] == {
        "date_from": "2023-01-01",
        "date_to": "2025-12-31",
        "author": "LeCun",
        "language": "en",
        "document_type": ["journal-article"],
    }

    with patch(
        "nature_academic_search.server.get_paper_by_id",
        return_value=json.dumps({"doi": "10.1038/nature14539", "citation_graph": {"nodes": []}}),
    ) as get_mock:
        code = main(
            [
                "verify",
                "10.1038/nature14539",
                "--include-relations",
                "--relation",
                "references",
                "--depth",
                "1",
                "--rows",
                "10",
            ]
        )

    assert code == 0
    assert get_mock.call_args.kwargs["include_relations"] is True
    assert get_mock.call_args.kwargs["relation"] == "references"
    assert get_mock.call_args.kwargs["rows"] == 10
    capsys.readouterr()
