"""Tests for RAG knowledge base service."""
import json
import time
from unittest.mock import patch, MagicMock
from app.services.rag import (
    ingest_vendor_data,
    search_vendor_knowledge,
    has_fresh_vendor_data,
    search_knowledge,
    ingest_text,
    get_vendor_profile,
    NO_RESULTS_MSG,
)
from app.services.web_scraper import ScrapedVendorData


class TestIngestVendorData:
    @patch("app.services.rag.get_vectorstore")
    def test_ingests_with_metadata(self, mock_vs):
        vs = MagicMock()
        vs.get.return_value = {"ids": []}
        mock_vs.return_value = vs

        count = ingest_vendor_data(
            text="Product X is a great tool for teams. " * 20,
            vendor_name="Slack",
            category="Communication",
            source_url="https://slack.com",
            confidence=0.85,
        )

        assert count > 0
        call_args = vs.add_documents.call_args[0][0]
        assert call_args[0].metadata["vendor_name"] == "slack"
        assert call_args[0].metadata["category"] == "communication"
        assert call_args[0].metadata["confidence"] == 0.85
        assert "ingested_at" in call_args[0].metadata

    @patch("app.services.rag.get_vectorstore")
    def test_deletes_old_chunks_before_ingest(self, mock_vs):
        vs = MagicMock()
        vs.get.return_value = {"ids": ["old1", "old2"]}
        mock_vs.return_value = vs

        ingest_vendor_data(
            text="New data about Slack communication platform. " * 20,
            vendor_name="Slack",
        )

        vs.delete.assert_called_once_with(ids=["old1", "old2"])
        vs.add_documents.assert_called_once()

    @patch("app.services.rag.get_vectorstore")
    def test_returns_zero_for_empty_text(self, mock_vs):
        count = ingest_vendor_data(text="", vendor_name="Slack")
        assert count == 0

    @patch("app.services.rag.get_vectorstore")
    def test_returns_zero_for_none_text(self, mock_vs):
        count = ingest_vendor_data(text=None, vendor_name="Slack")
        assert count == 0

    @patch("app.services.rag.get_vectorstore")
    def test_skips_delete_when_no_existing_chunks(self, mock_vs):
        vs = MagicMock()
        vs.get.return_value = {"ids": []}
        mock_vs.return_value = vs

        ingest_vendor_data(
            text="Product data for testing the ingestion pipeline. " * 20,
            vendor_name="Notion",
        )

        vs.delete.assert_not_called()
        vs.add_documents.assert_called_once()


class TestSearchVendorKnowledge:
    @patch("app.services.rag.get_vectorstore")
    def test_filters_by_vendor_name(self, mock_vs):
        from langchain_core.documents import Document
        vs = MagicMock()
        vs.similarity_search.return_value = [
            Document(page_content="Slack is great for team communication", metadata={"vendor_name": "slack"}),
        ]
        mock_vs.return_value = vs

        result = search_vendor_knowledge("features", vendor_name="Slack")
        assert "Slack is great" in result
        vs.similarity_search.assert_called_once_with(
            "features", k=4, filter={"vendor_name": "slack"},
        )

    @patch("app.services.rag.get_vectorstore")
    def test_returns_no_results_msg_when_empty(self, mock_vs):
        vs = MagicMock()
        vs.similarity_search.return_value = []
        mock_vs.return_value = vs

        result = search_vendor_knowledge("features", vendor_name="Unknown")
        assert result == NO_RESULTS_MSG

    @patch("app.services.rag.get_vectorstore")
    def test_handles_exception(self, mock_vs):
        vs = MagicMock()
        vs.similarity_search.side_effect = Exception("DB error")
        mock_vs.return_value = vs

        result = search_vendor_knowledge("features", vendor_name="Slack")
        assert result == NO_RESULTS_MSG

    @patch("app.services.rag.get_vectorstore")
    def test_custom_k_parameter(self, mock_vs):
        vs = MagicMock()
        vs.similarity_search.return_value = []
        mock_vs.return_value = vs

        search_vendor_knowledge("query", vendor_name="Slack", k=8)
        vs.similarity_search.assert_called_once_with(
            "query", k=8, filter={"vendor_name": "slack"},
        )


class TestHasFreshVendorData:
    @patch("app.services.rag.settings")
    @patch("app.services.rag.get_vectorstore")
    def test_returns_true_for_recent_data(self, mock_vs, mock_settings):
        mock_settings.rag_freshness_hours = 24
        vs = MagicMock()
        vs.get.return_value = {
            "ids": ["chunk1"],
            "metadatas": [{"ingested_at": time.time() - 3600}],  # 1 hour ago
        }
        mock_vs.return_value = vs

        assert has_fresh_vendor_data("Slack") is True

    @patch("app.services.rag.settings")
    @patch("app.services.rag.get_vectorstore")
    def test_returns_false_for_stale_data(self, mock_vs, mock_settings):
        mock_settings.rag_freshness_hours = 24
        vs = MagicMock()
        vs.get.return_value = {
            "ids": ["chunk1"],
            "metadatas": [{"ingested_at": time.time() - 100000}],  # ~28 hours ago
        }
        mock_vs.return_value = vs

        assert has_fresh_vendor_data("Slack") is False

    @patch("app.services.rag.get_vectorstore")
    def test_returns_false_when_no_data(self, mock_vs):
        vs = MagicMock()
        vs.get.return_value = {"ids": [], "metadatas": []}
        mock_vs.return_value = vs

        assert has_fresh_vendor_data("Slack") is False

    @patch("app.services.rag.get_vectorstore")
    def test_returns_false_on_exception(self, mock_vs):
        vs = MagicMock()
        vs.get.side_effect = Exception("DB error")
        mock_vs.return_value = vs

        assert has_fresh_vendor_data("Slack") is False

    @patch("app.services.rag.settings")
    @patch("app.services.rag.get_vectorstore")
    def test_returns_false_when_no_ingested_at(self, mock_vs, mock_settings):
        mock_settings.rag_freshness_hours = 24
        vs = MagicMock()
        vs.get.return_value = {
            "ids": ["chunk1"],
            "metadatas": [{"source": "old_format"}],  # no ingested_at
        }
        mock_vs.return_value = vs

        # ingested_at defaults to 0 -> hours_old will be huge -> stale
        assert has_fresh_vendor_data("Slack") is False


class TestSearchKnowledge:
    """Ensure original search_knowledge still works unchanged."""

    @patch("app.services.rag.get_vectorstore")
    def test_returns_joined_content(self, mock_vs):
        from langchain_core.documents import Document
        vs = MagicMock()
        vs.similarity_search.return_value = [
            Document(page_content="chunk one", metadata={}),
            Document(page_content="chunk two", metadata={}),
        ]
        mock_vs.return_value = vs

        result = search_knowledge("test query")
        assert "chunk one" in result
        assert "chunk two" in result
        assert "---" in result

    @patch("app.services.rag.get_vectorstore")
    def test_returns_no_results_msg_when_empty(self, mock_vs):
        vs = MagicMock()
        vs.similarity_search.return_value = []
        mock_vs.return_value = vs

        assert search_knowledge("test") == NO_RESULTS_MSG


class TestIngestText:
    """Ensure original ingest_text still works unchanged."""

    @patch("app.services.rag.get_vectorstore")
    def test_ingests_with_source_only(self, mock_vs):
        vs = MagicMock()
        mock_vs.return_value = vs

        count = ingest_text(
            text="Some knowledge base content for testing. " * 20,
            source="manual_upload",
        )

        assert count > 0
        call_args = vs.add_documents.call_args[0][0]
        assert call_args[0].metadata["source"] == "manual_upload"
        # Original ingest_text should NOT have vendor_name metadata
        assert "vendor_name" not in call_args[0].metadata


class TestIngestVendorDataWithProfile:
    """Test that ingest_vendor_data stores a profile document when scraped_data is provided."""

    @patch("app.services.rag.get_vectorstore")
    def test_stores_profile_and_text_chunks(self, mock_vs):
        vs = MagicMock()
        vs.get.return_value = {"ids": []}
        mock_vs.return_value = vs

        data = ScrapedVendorData(
            vendor_name="Slack",
            source_url="https://slack.com",
            description="Team messaging",
            strengths=["Fast"],
            confidence=0.9,
        )

        count = ingest_vendor_data(
            text="Slack is a team messaging platform. " * 20,
            vendor_name="Slack",
            category="Communication",
            scraped_data=data,
        )

        assert count > 1  # At least 1 profile + 1 text chunk
        docs = vs.add_documents.call_args[0][0]
        profile_docs = [d for d in docs if d.metadata.get("chunk_type") == "profile"]
        text_docs = [d for d in docs if d.metadata.get("chunk_type") == "text"]
        assert len(profile_docs) == 1
        assert len(text_docs) >= 1
        # Profile doc contains valid JSON with all fields
        profile_json = json.loads(profile_docs[0].page_content)
        assert profile_json["vendor_name"] == "Slack"
        assert profile_json["description"] == "Team messaging"
        assert profile_json["confidence"] == 0.9

    @patch("app.services.rag.get_vectorstore")
    def test_no_profile_when_scraped_data_is_none(self, mock_vs):
        vs = MagicMock()
        vs.get.return_value = {"ids": []}
        mock_vs.return_value = vs

        ingest_vendor_data(
            text="Some vendor text content for testing. " * 20,
            vendor_name="Slack",
        )

        docs = vs.add_documents.call_args[0][0]
        profile_docs = [d for d in docs if d.metadata.get("chunk_type") == "profile"]
        assert len(profile_docs) == 0


class TestGetVendorProfile:
    """Test retrieval of structured profile documents from ChromaDB."""

    @patch("app.services.rag.settings")
    @patch("app.services.rag.get_vectorstore")
    def test_retrieves_fresh_profile(self, mock_vs, mock_settings):
        mock_settings.rag_freshness_hours = 24
        data = ScrapedVendorData(
            vendor_name="Slack",
            description="Team messaging",
            strengths=["Fast", "Integrations"],
            weaknesses=["Pricing"],
            price_numeric=8.75,
            specs={"Users": "Unlimited", "Storage": "10GB"},
            review_summary="4.5/5 across 500 reviews",
            confidence=0.9,
        )
        vs = MagicMock()
        vs.get.return_value = {
            "ids": ["profile_1"],
            "documents": [json.dumps(data.model_dump())],
            "metadatas": [{"ingested_at": time.time() - 3600, "chunk_type": "profile"}],
        }
        mock_vs.return_value = vs

        result = get_vendor_profile("Slack")

        assert result is not None
        assert result.vendor_name == "Slack"
        assert result.description == "Team messaging"
        assert result.strengths == ["Fast", "Integrations"]
        assert result.price_numeric == 8.75
        assert result.specs == {"Users": "Unlimited", "Storage": "10GB"}
        assert result.review_summary == "4.5/5 across 500 reviews"
        assert result.confidence == 0.9

    @patch("app.services.rag.settings")
    @patch("app.services.rag.get_vectorstore")
    def test_returns_none_when_stale(self, mock_vs, mock_settings):
        mock_settings.rag_freshness_hours = 24
        vs = MagicMock()
        vs.get.return_value = {
            "ids": ["profile_1"],
            "documents": ['{"vendor_name": "Slack", "confidence": 0.9}'],
            "metadatas": [{"ingested_at": time.time() - 100000}],  # ~28 hours ago
        }
        mock_vs.return_value = vs

        assert get_vendor_profile("Slack") is None

    @patch("app.services.rag.get_vectorstore")
    def test_returns_none_when_no_profile(self, mock_vs):
        vs = MagicMock()
        vs.get.return_value = {"ids": [], "documents": [], "metadatas": []}
        mock_vs.return_value = vs

        assert get_vendor_profile("Unknown") is None

    @patch("app.services.rag.get_vectorstore")
    def test_returns_none_on_exception(self, mock_vs):
        vs = MagicMock()
        vs.get.side_effect = Exception("DB error")
        mock_vs.return_value = vs

        assert get_vendor_profile("Slack") is None

    @patch("app.services.rag.settings")
    @patch("app.services.rag.get_vectorstore")
    def test_preserves_all_fields(self, mock_vs, mock_settings):
        """Every ScrapedVendorData field survives the RAG round-trip."""
        mock_settings.rag_freshness_hours = 24
        data = ScrapedVendorData(
            vendor_name="Datadog",
            source_url="https://datadoghq.com",
            description="Monitoring platform",
            strengths=["APM", "Logs", "Metrics"],
            weaknesses=["Cost at scale"],
            pricing_info="$15/host/mo",
            price_numeric=15.0,
            specs={"Integrations": "500+", "Retention": "15 months"},
            review_summary="4.3/5 on G2",
            use_cases=["DevOps", "SRE"],
            raw_markdown="# Datadog\nMonitoring...",
            confidence=0.85,
        )
        vs = MagicMock()
        vs.get.return_value = {
            "ids": ["profile_1"],
            "documents": [json.dumps(data.model_dump())],
            "metadatas": [{"ingested_at": time.time(), "chunk_type": "profile"}],
        }
        mock_vs.return_value = vs

        result = get_vendor_profile("Datadog")

        assert result.vendor_name == data.vendor_name
        assert result.source_url == data.source_url
        assert result.description == data.description
        assert result.strengths == data.strengths
        assert result.weaknesses == data.weaknesses
        assert result.pricing_info == data.pricing_info
        assert result.price_numeric == data.price_numeric
        assert result.specs == data.specs
        assert result.review_summary == data.review_summary
        assert result.use_cases == data.use_cases
        assert result.raw_markdown == data.raw_markdown
        assert result.confidence == data.confidence
