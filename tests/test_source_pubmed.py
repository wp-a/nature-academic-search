from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch


def config() -> SimpleNamespace:
    return SimpleNamespace(
        pubmed_email="researcher@example.com",
        pubmed_api_key="",
        max_rows=50,
    )


def response(*, content: bytes = b"", payload: dict | None = None) -> SimpleNamespace:
    return SimpleNamespace(
        content=content,
        json=lambda: payload,
    )


def test_lookup_mesh_uses_esummary_for_descriptor_metadata() -> None:
    from nature_academic_search.sources.pubmed import PubMedSource

    search_xml = b"""\
<eSearchResult>
  <IdList><Id>68001185</Id><Id>2108164</Id></IdList>
</eSearchResult>
"""
    summary = {
        "result": {
            "uids": ["68001185", "2108164"],
            "68001185": {
                "ds_meshterms": ["Artificial Intelligence", "Computer Reasoning"],
                "ds_meshui": "D001185",
            },
            "2108164": {
                "ds_meshterms": ["Generative Artificial Intelligence", "GenAI"],
                "ds_meshui": "D000098842",
            },
        }
    }

    with (
        patch(
            "nature_academic_search.sources.pubmed.get_config",
            return_value=config(),
        ),
        patch(
            "nature_academic_search.sources.pubmed._get",
            side_effect=[
                response(content=search_xml),
                response(payload=summary),
            ],
        ) as request,
    ):
        result = PubMedSource().lookup_mesh("Artificial Intelligence")

    assert result == {
        "term": "Artificial Intelligence",
        "results": [
            {
                "name": "Artificial Intelligence",
                "mesh_id": "D001185",
                "ui": "D001185",
            },
            {
                "name": "Generative Artificial Intelligence",
                "mesh_id": "D000098842",
                "ui": "D000098842",
            },
        ],
    }
    endpoint, params = request.call_args_list[1].args
    assert endpoint == "esummary.fcgi"
    assert params == {
        "db": "mesh",
        "id": "68001185,2108164",
        "retmode": "json",
        "version": "2.0",
    }


def test_pubmed_citation_relations_batch_efetch_into_single_call() -> None:
    from nature_academic_search.sources.pubmed import PubMedSource

    elink_payload = {
        "linksets": [
            {
                "linksetdbs": [
                    {
                        "linkname": "pubmed_pubmed_refs",
                        "links": ["11111111", "22222222", "33333333"],
                    }
                ]
            }
        ]
    }
    efetch_xml = b"""\
<PubmedArticleSet>
  <PubmedArticle>
    <MedlineCitation>
      <PMID>11111111</PMID><Article><ArticleTitle>Paper 1</ArticleTitle></Article>
    </MedlineCitation>
  </PubmedArticle>
  <PubmedArticle>
    <MedlineCitation>
      <PMID>22222222</PMID><Article><ArticleTitle>Paper 2</ArticleTitle></Article>
    </MedlineCitation>
  </PubmedArticle>
  <PubmedArticle>
    <MedlineCitation>
      <PMID>33333333</PMID><Article><ArticleTitle>Paper 3</ArticleTitle></Article>
    </MedlineCitation>
  </PubmedArticle>
</PubmedArticleSet>
"""

    with (
        patch("nature_academic_search.sources.pubmed.get_config", return_value=config()),
        patch(
            "nature_academic_search.sources.pubmed._get",
            side_effect=[
                response(payload=elink_payload),
                response(content=efetch_xml),
            ],
        ) as mocked_get,
    ):
        relations = PubMedSource().get_citation_relations("99999999", "references", rows=10)

    assert [item["pmid"] for item in relations["references"]] == [
        "11111111",
        "22222222",
        "33333333",
    ]
    # 1 elink + 1 batched efetch instead of 1 + 3 sequential efetch calls
    assert mocked_get.call_count == 2
    endpoint, params = mocked_get.call_args_list[1].args
    assert endpoint == "efetch.fcgi"
    assert params["id"] == "11111111,22222222,33333333"


def test_pubmed_extracts_retracted_publication_type_and_retraction_in_notice() -> None:
    import xml.etree.ElementTree as ET

    from nature_academic_search.sources.pubmed import _parse_article

    article_xml = ET.fromstring(
        """\
<PubmedArticle>
  <MedlineCitation>
    <PMID>44445555</PMID>
    <Article>
      <ArticleTitle>Questionable trial results</ArticleTitle>
      <PublicationTypeList>
        <PublicationType>Journal Article</PublicationType>
        <PublicationType>Retracted Publication</PublicationType>
      </PublicationTypeList>
    </Article>
    <CommentsCorrectionsList>
      <CommentsCorrections RefType="RetractionIn">
        <RefSource>Lancet. 2024 Jan 1;403:10</RefSource>
        <PMID>55556666</PMID>
      </CommentsCorrections>
    </CommentsCorrectionsList>
  </MedlineCitation>
</PubmedArticle>
"""
    )

    parsed = _parse_article(article_xml)

    assert parsed["is_retracted"] is True
    assert parsed["retraction_details"] == [
        {
            "type": "retraction",
            "pmid": "55556666",
            "ref_source": "Lancet. 2024 Jan 1;403:10",
        }
    ]


def test_pubmed_get_retries_connection_errors_and_surfaces_exception_class() -> None:
    import pytest
    import requests

    from nature_academic_search.errors import DataSourceError
    from nature_academic_search.sources import pubmed

    with (
        patch.object(pubmed, "get_config", return_value=config()),
        patch.object(pubmed.time, "sleep"),
        patch.object(
            pubmed.requests,
            "get",
            side_effect=requests.ConnectionError("reset by peer"),
        ) as mocked_get,
    ):
        with pytest.raises(DataSourceError) as excinfo:
            pubmed._get("esearch.fcgi", {"db": "pubmed", "term": "cancer"}, max_retries=2)

    assert mocked_get.call_count == 3
    assert "ConnectionError" in str(excinfo.value)
