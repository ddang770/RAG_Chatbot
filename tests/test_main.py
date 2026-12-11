"""Smoke tests for utility functions in app/main.py.

Tests here mock the database-backed ``list_documents`` call so they
can run without a live database connection.
"""

from unittest.mock import patch

import pytest

from app.main import resolve_document_references


class TestResolveDocumentReferencesNoMentionedDocs:
    """resolve_document_references called without an explicit mentioned_docs list."""

    @patch("app.main.list_documents")
    def test_query_contains_doc_name(self, mock_list_docs):
        """When query contains a document title, it should be extracted."""
        mock_list_docs.return_value = [
            {"title": "annual_report_2025.pdf"},
            {"title": "budget.xlsx"},
        ]

        titles, query = resolve_document_references(
            "What does the annual_report_2025.pdf say about revenue?",
            None,
        )

        assert titles == ["annual_report_2025.pdf"]
        # The title should be stripped from the retrieval query
        assert "annual_report_2025.pdf" not in query
        assert "revenue" in query.lower()

    @patch("app.main.list_documents")
    def test_no_doc_match(self, mock_list_docs):
        """When query does not name any document, titles should be empty."""
        mock_list_docs.return_value = [
            {"title": "report.pdf"},
        ]

        titles, query = resolve_document_references(
            "What is the capital of France?",
            None,
        )

        assert titles is None
        assert "capital of France" in query

    @patch("app.main.list_documents")
    def test_case_insensitive_match(self, mock_list_docs):
        """Document title matching should be case-insensitive."""
        mock_list_docs.return_value = [
            {"title": "MyDoc.PDF"},
        ]

        titles, query = resolve_document_references(
            "Summarize mydoc.pdf",
            None,
        )

        assert titles == ["MyDoc.PDF"]
        assert "mydoc.pdf" not in query.lower()

    @patch("app.main.list_documents")
    def test_multiple_docs_mentioned(self, mock_list_docs):
        """Multiple document titles in one query should all be captured."""
        mock_list_docs.return_value = [
            {"title": "doc1.pdf"},
            {"title": "doc2.pdf"},
            {"title": "doc3.pdf"},
        ]

        titles, query = resolve_document_references(
            "Compare doc1.pdf and doc2.pdf",
            None,
        )

        assert len(titles) == 2
        assert "doc1.pdf" in titles
        assert "doc2.pdf" in titles
        assert "doc3.pdf" not in titles


class TestResolveDocumentReferencesWithMentionedDocs:
    """resolve_document_references called with an explicit mentioned_docs list."""

    @patch("app.main.list_documents")
    def test_mentioned_docs_merged_with_query_match(self, mock_list_docs):
        """Explicit mentioned_docs + doc name in query should be merged."""
        mock_list_docs.return_value = [
            {"title": "report.pdf"},
        ]

        titles, query = resolve_document_references(
            "Tell me about report.pdf",
            mentioned_docs=["budget.xlsx"],
        )

        assert "report.pdf" in titles
        assert "budget.xlsx" in titles
        assert len(titles) == 2

    @patch("app.main.list_documents")
    def test_mentioned_docs_no_dedup(self, mock_list_docs):
        """If a title matches both mentioned_docs and the query, it should appear once."""
        mock_list_docs.return_value = [
            {"title": "shared.pdf"},
        ]

        titles, query = resolve_document_references(
            "Analyze shared.pdf",
            mentioned_docs=["shared.pdf"],
        )

        assert titles == ["shared.pdf"]


def test_chat_uses_retrieved_context_even_below_old_similarity_threshold(monkeypatch):
    """A low cosine score must not trigger an ungrounded general-chat fallback."""
    from app import main

    retrieved = [{
        "id": 7,
        "title": "test.pdf",
        "content": "Requests must be submitted on AetherDesk before 17:00 on the preceding business day.",
        "similarity": 0.21,
    }]
    monkeypatch.setattr(main, "resolve_document_references", lambda query, docs: (None, query))
    monkeypatch.setattr(main, "embed_batch", lambda texts: [[0.1, 0.2]])
    monkeypatch.setattr(main, "search_similar", lambda *args, **kwargs: retrieved)
    monkeypatch.setattr(main, "_answer_with_fallback", lambda query, results, history=None: (
        "Submit on AetherDesk before 17:00 on the preceding business day. [Source 1]",
        [{"id": 7, "content": retrieved[0]["content"], "similarity": 0.21}],
    ))

    response = main.chat(main.ChatRequest(query="Where do I submit remote work requests?"))

    assert "AetherDesk" in response.answer
    assert "17:00" in response.answer
    assert response.sources


def test_chat_abstains_when_retrieval_returns_no_chunks(monkeypatch):
    """No retrieved document context must not invoke a general-purpose answer."""
    from app import main

    monkeypatch.setattr(main, "resolve_document_references", lambda query, docs: (None, query))
    monkeypatch.setattr(main, "embed_batch", lambda texts: [[0.1, 0.2]])
    monkeypatch.setattr(main, "search_similar", lambda *args, **kwargs: [])
    monkeypatch.setattr(main, "_answer_with_fallback", lambda *args, **kwargs: pytest.fail(
        "LLM must not be called when retrieval returns no chunks"
    ))

    response = main.chat(main.ChatRequest(query="What is the company's CEO's name?"))

    assert response.answer == main.NO_CONTEXT_ANSWER
    assert response.sources == []


def test_session_chat_uses_rag_for_low_similarity_results(monkeypatch):
    """Session endpoint must follow the same strict-RAG policy as /api/chat."""
    from app import main

    retrieved = [{
        "id": 9,
        "title": "test.pdf",
        "content": "For their own marriage, employees receive 4 paid leave days.",
        "similarity": 0.18,
    }]
    monkeypatch.setattr(main, "get_session", lambda session_id: {"id": session_id, "title": "Existing chat"})
    monkeypatch.setattr(main, "resolve_document_references", lambda query, docs: (None, query))
    monkeypatch.setattr(main, "add_message", lambda **kwargs: {"created_at": "2026-01-01T00:00:00"})
    monkeypatch.setattr(main, "embed_batch", lambda texts: [[0.1, 0.2]])
    monkeypatch.setattr(main, "search_similar", lambda *args, **kwargs: retrieved)
    monkeypatch.setattr(main, "get_messages", lambda session_id: [
        {"role": "user", "content": "How many marriage leave days?"}
    ])
    monkeypatch.setattr(main, "_answer_with_fallback", lambda query, results, history=None: (
        "Employees receive 4 paid leave days. [Source 1]",
        [{"id": 9, "content": retrieved[0]["content"], "similarity": 0.18}],
    ))

    response = main.api_send_message(
        123,
        main.SessionMessageRequest(query="How many paid leave days for marriage?"),
    )

    assert "4 paid leave days" in response.content
    assert response.sources
