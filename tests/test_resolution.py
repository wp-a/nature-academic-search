from __future__ import annotations

import sys
from types import SimpleNamespace
from unittest.mock import Mock, patch

from nature_academic_search import resolution
from nature_academic_search.workflow import WorkflowRunner


def test_default_workflow_lookup_does_not_load_mcp_server() -> None:
    record = {"title": "An example publication", "doi": "10.1000/example"}
    resolve = Mock(return_value=record)
    adapters = {"crossref": SimpleNamespace(get_by_doi=resolve)}
    with (
        patch.dict(sys.modules, {"nature_academic_search.server": None}),
        patch.object(resolution, "runtime_adapters", return_value=adapters),
    ):
        assert WorkflowRunner().lookup_fn("https://doi.org/10.1000/example", "doi") == record

    resolve.assert_called_once_with("10.1000/example")


def test_legacy_and_prefixed_arxiv_identifiers_resolve_and_detect() -> None:
    from nature_academic_search.server import detect_id_type
    from nature_academic_search.sources.arxiv import ArxivSource

    assert detect_id_type("hep-th/9905111") == "arxiv"
    assert detect_id_type("arXiv:math.GT/0309136v2") == "arxiv"
    assert detect_id_type("https://arxiv.org/pdf/cs/0112017v1.pdf") == "arxiv"
    assert detect_id_type("arXiv:2401.12345v1") == "arxiv"
    assert resolution.normalize_identifier(
        "https://arxiv.org/pdf/hep-th/9905111v2.pdf", "arxiv"
    ) == "hep-th/9905111v2"
    assert ArxivSource._normalize_id("https://arxiv.org/abs/HEP-TH/9905111v2") == "hep-th/9905111"
