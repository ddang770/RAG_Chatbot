"""Unit tests for PostgreSQL connection lifecycle and pgvector registration."""
from unittest.mock import MagicMock

import pytest

from app.database import postgres


def test_connection_registers_vector_commits_and_closes(monkeypatch):
    connection = MagicMock()
    register = MagicMock()
    monkeypatch.setattr(postgres.psycopg, "connect", MagicMock(return_value=connection))
    monkeypatch.setattr(postgres, "register_vector", register)

    with postgres.get_connection() as yielded:
        assert yielded is connection

    register.assert_called_once_with(connection)
    connection.commit.assert_called_once()
    connection.rollback.assert_not_called()
    connection.close.assert_called_once()


def test_connection_rolls_back_on_error_and_closes(monkeypatch):
    connection = MagicMock()
    monkeypatch.setattr(postgres.psycopg, "connect", MagicMock(return_value=connection))
    monkeypatch.setattr(postgres, "register_vector", MagicMock())

    with pytest.raises(RuntimeError, match="test failure"):
        with postgres.get_connection():
            raise RuntimeError("test failure")

    connection.rollback.assert_called_once()
    connection.commit.assert_not_called()
    connection.close.assert_called_once()
