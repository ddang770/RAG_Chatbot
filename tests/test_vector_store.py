"""Unit tests for pgvector adaptation and SQL parameter ordering."""
from contextlib import contextmanager
from unittest.mock import MagicMock

import pytest
from pgvector import Vector

from app.database import vector_store


@pytest.fixture
def fake_db(monkeypatch):
    cursor = MagicMock()
    cursor.fetchall.return_value = [
        {"id": 1, "title": "sample.pdf", "content": "chunk", "chunk_index": 0, "similarity": 0.9}
    ]
    connection = MagicMock()
    connection.cursor.return_value.__enter__.return_value = cursor

    @contextmanager
    def connection_context():
        yield connection

    monkeypatch.setattr(vector_store, "get_connection", connection_context)
    return cursor


def embedding():
    return [0.01] * vector_store.EMBEDDING_DIMENSION


def test_search_passes_vector_type_to_both_distance_placeholders(fake_db):
    results = vector_store.search_similar(embedding(), top_k=3)

    assert results[0]["id"] == 1
    sql, params = fake_db.execute.call_args.args
    assert "embedding <=> %s" in sql
    assert isinstance(params[0], Vector)
    assert isinstance(params[1], Vector)
    assert params[2] == 3


def test_search_adds_title_filter_and_clamps_limit(fake_db):
    vector_store.search_similar(embedding(), top_k=500, filter_titles=["a.pdf", "b.pdf"])

    sql, params = fake_db.execute.call_args.args
    assert "title = ANY(%s)" in sql
    assert params[1] == ["a.pdf", "b.pdf"]
    assert isinstance(params[0], Vector)
    assert isinstance(params[2], Vector)
    assert params[3] == 50


def test_search_rejects_wrong_embedding_dimension(fake_db):
    with pytest.raises(ValueError, match="dimension mismatch"):
        vector_store.search_similar([0.1, 0.2])
    fake_db.execute.assert_not_called()


def test_search_rejects_non_finite_embedding(fake_db):
    values = embedding()
    values[0] = float("nan")
    with pytest.raises(ValueError, match="finite"):
        vector_store.search_similar(values)
    fake_db.execute.assert_not_called()


def test_store_chunks_adapts_vectors_and_replaces_document(fake_db):
    chunks = ["first", "second"]
    embeddings = [embedding(), embedding()]

    count = vector_store.store_chunks(chunks, embeddings, "sample.pdf")

    assert count == 2
    fake_db.execute.assert_called_once_with(
        "DELETE FROM documents WHERE title = %s", ("sample.pdf",)
    )
    insert_rows = fake_db.executemany.call_args.args[1]
    assert len(insert_rows) == 2
    assert all(isinstance(row[3], Vector) for row in insert_rows)


def test_store_chunks_rejects_dimension_mismatch_before_database_write(fake_db):
    with pytest.raises(ValueError, match="dimension mismatch"):
        vector_store.store_chunks(["text"], [[0.1, 0.2]], "sample.pdf")
    fake_db.execute.assert_not_called()


def test_store_chunks_empty_input_is_noop(fake_db):
    assert vector_store.store_chunks([], [], "sample.pdf") == 0
    fake_db.execute.assert_not_called()
