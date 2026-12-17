"""Tests for backend-only API server behavior and Admin Document Management APIs."""

from io import BytesIO

import pytest
from fastapi.testclient import TestClient

from app import config
from app.main import app
from app.routers import admin_documents


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(config, "ADMIN_API_KEY", "")
    return TestClient(app)


# ── Backend-only & FastAPI Default Docs Tests ────────────


def test_root_returns_api_metadata_without_static_frontend(client):
    resp = client.get("/")
    assert resp.status_code == 200
    body = resp.json()
    assert body["service"] == "RAG Chatbot API"
    assert body["docs"] == "/docs"
    assert body["redoc"] == "/redoc"
    assert body["health"] == "/api/health"


def test_static_route_is_removed(client):
    resp = client.get("/static/index.html")
    assert resp.status_code == 404


def test_cors_preflight_allows_any_localhost_port(client):
    for path in ("/api/health", "/api/admin/auth/login"):
        resp = client.options(
            path,
            headers={
                "Origin": "http://localhost:5174",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type,authorization",
            },
        )
        assert resp.status_code == 200
        assert resp.headers.get("access-control-allow-origin") == "http://localhost:5174"


def test_fastapi_default_docs_and_redoc_are_available(client):
    docs_resp = client.get("/docs")
    assert docs_resp.status_code == 200
    assert "swagger-ui" in docs_resp.text.lower()

    redoc_resp = client.get("/redoc")
    assert redoc_resp.status_code == 200
    assert "redoc" in redoc_resp.text.lower()

    openapi_resp = client.get("/openapi.json")
    assert openapi_resp.status_code == 200
    paths = openapi_resp.json()["paths"]
    assert "/api/admin/documents" in paths
    assert "/api/admin/documents/stats" in paths
    assert "/api/admin/documents/upload" in paths
    assert "/api/admin/documents/upload-batch" in paths
    assert "/api/admin/documents/bulk-delete" in paths


# ── Admin Auth Key Tests ─────────────────────────────────


def test_admin_endpoints_enforce_api_key_when_configured(monkeypatch):
    monkeypatch.setattr(config, "ADMIN_API_KEY", "super-secret-admin-key")
    monkeypatch.setattr(
        admin_documents,
        "get_documents_stats",
        lambda: {
            "total_documents": 2,
            "total_chunks": 10,
            "total_characters": 5000,
            "latest_upload_at": "2026-01-01T00:00:00Z",
        },
    )
    test_client = TestClient(app)

    # Missing header -> 403
    assert test_client.get("/api/admin/documents/stats").status_code == 403
    # Wrong header -> 403
    assert test_client.get("/api/admin/documents/stats", headers={"X-Admin-Key": "wrong"}).status_code == 403
    # Valid header -> 200
    ok = test_client.get(
        "/api/admin/documents/stats",
        headers={"X-Admin-Key": "super-secret-admin-key"},
    )
    assert ok.status_code == 200
    assert ok.json()["total_documents"] == 2


def test_admin_login_and_bearer_token_flow(monkeypatch):
    monkeypatch.setattr(config, "ADMIN_USERNAME", "admin")
    monkeypatch.setattr(config, "ADMIN_PASSWORD", "123456")
    monkeypatch.setattr(config, "ADMIN_API_KEY", "required-when-no-bearer")
    monkeypatch.setattr(
        admin_documents,
        "get_documents_stats",
        lambda: {
            "total_documents": 1,
            "total_chunks": 5,
            "total_characters": 1200,
            "latest_upload_at": "2026-01-01T00:00:00Z",
        },
    )
    test_client = TestClient(app)

    # Wrong password -> 401
    bad = test_client.post("/api/admin/auth/login", json={"username": "admin", "password": "wrong"})
    assert bad.status_code == 401

    # Valid default credentials -> 200 + token
    login = test_client.post("/api/admin/auth/login", json={"username": "admin", "password": "123456"})
    assert login.status_code == 200
    token = login.json()["access_token"]
    assert login.json()["username"] == "admin"

    # /me requires valid token
    assert test_client.get("/api/admin/auth/me").status_code == 401
    me = test_client.get("/api/admin/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json() == {"username": "admin", "authenticated": True}

    # Invalid bearer token on admin documents -> 401
    bad_doc = test_client.get("/api/admin/documents/stats", headers={"Authorization": "Bearer invalid.token"})
    assert bad_doc.status_code == 401

    # Valid bearer token authorizes admin documents even when ADMIN_API_KEY is set
    ok_doc = test_client.get("/api/admin/documents/stats", headers={"Authorization": f"Bearer {token}"})
    assert ok_doc.status_code == 200
    assert ok_doc.json()["total_chunks"] == 5


# ── Admin Document Management Tests ──────────────────────


def test_admin_stats(client, monkeypatch):
    monkeypatch.setattr(
        admin_documents,
        "get_documents_stats",
        lambda: {
            "total_documents": 3,
            "total_chunks": 42,
            "total_characters": 31000,
            "latest_upload_at": "2026-05-01T12:00:00Z",
        },
    )
    resp = client.get("/api/admin/documents/stats")
    assert resp.status_code == 200
    assert resp.json() == {
        "total_documents": 3,
        "total_chunks": 42,
        "total_characters": 31000,
        "latest_upload_at": "2026-05-01T12:00:00Z",
    }


def test_admin_list_documents_with_search_and_pagination(client, monkeypatch):
    captured = {}

    def fake_list(search=None, limit=50, offset=0):
        captured.update(search=search, limit=limit, offset=offset)
        return (
            [
                {
                    "title": "policy.pdf",
                    "chunk_count": 5,
                    "total_characters": 4200,
                    "created_at": "2026-05-01T10:00:00Z",
                }
            ],
            1,
        )

    monkeypatch.setattr(admin_documents, "list_documents_admin", fake_list)

    resp = client.get("/api/admin/documents?search=policy&limit=10&offset=0")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["documents"][0]["title"] == "policy.pdf"
    assert captured == {"search": "policy", "limit": 10, "offset": 0}


def test_admin_get_document_detail_and_not_found(client, monkeypatch):
    monkeypatch.setattr(
        admin_documents,
        "get_document_detail",
        lambda title: (
            {
                "title": title,
                "chunk_count": 4,
                "total_characters": 3200,
                "created_at": "2026-05-01T10:00:00Z",
            }
            if title == "handbook.pdf"
            else None
        ),
    )

    ok = client.get("/api/admin/documents/handbook.pdf")
    assert ok.status_code == 200
    assert ok.json()["chunk_count"] == 4

    missing = client.get("/api/admin/documents/missing.pdf")
    assert missing.status_code == 404


def test_admin_get_document_chunks(client, monkeypatch):
    monkeypatch.setattr(
        admin_documents,
        "get_document_chunks",
        lambda title, limit=50, offset=0: (
            (
                [
                    {
                        "id": 1,
                        "chunk_index": 0,
                        "content": "First chunk",
                        "char_count": 11,
                        "created_at": "2026-05-01T10:00:00Z",
                    }
                ],
                1,
            )
            if title == "handbook.pdf"
            else ([], 0)
        ),
    )

    ok = client.get("/api/admin/documents/handbook.pdf/chunks?limit=20&offset=0")
    assert ok.status_code == 200
    body = ok.json()
    assert body["total_chunks"] == 1
    assert body["chunks"][0]["content"] == "First chunk"

    missing = client.get("/api/admin/documents/missing.pdf/chunks")
    assert missing.status_code == 404


def test_admin_upload_respects_overwrite_flag(client, monkeypatch):
    monkeypatch.setattr(admin_documents, "document_exists", lambda title: title == "existing.pdf")
    monkeypatch.setattr(admin_documents, "ingest_upload_file", lambda file, **kwargs: (file.filename, 3))

    # overwrite=false on existing file -> 409
    conflict = client.post(
        "/api/admin/documents/upload?overwrite=false",
        files={"file": ("existing.pdf", BytesIO(b"%PDF-1.4"), "application/pdf")},
    )
    assert conflict.status_code == 409

    # overwrite=true on existing file -> 200 with replaced=True
    replaced = client.post(
        "/api/admin/documents/upload?overwrite=true",
        files={"file": ("existing.pdf", BytesIO(b"%PDF-1.4"), "application/pdf")},
    )
    assert replaced.status_code == 200
    assert replaced.json()["replaced"] is True
    assert replaced.json()["chunks_created"] == 3


def test_admin_upload_batch_handles_partial_failures(client, monkeypatch):
    monkeypatch.setattr(admin_documents, "document_exists", lambda title: False)

    def fake_ingest(file, **kwargs):
        if file.filename.endswith(".txt"):
            from fastapi import HTTPException

            raise HTTPException(status_code=400, detail="Unsupported file type")
        return file.filename, 2

    monkeypatch.setattr(admin_documents, "ingest_upload_file", fake_ingest)

    resp = client.post(
        "/api/admin/documents/upload-batch",
        files=[
            ("files", ("doc1.pdf", BytesIO(b"%PDF-1.4"), "application/pdf")),
            ("files", ("notes.txt", BytesIO(b"hello"), "text/plain")),
        ],
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_files"] == 2
    assert body["total_chunks_created"] == 2
    assert len(body["uploaded"]) == 1
    assert body["uploaded"][0]["filename"] == "doc1.pdf"
    assert len(body["failed"]) == 1
    assert body["failed"][0]["filename"] == "notes.txt"


def test_admin_replace_document(client, monkeypatch):
    monkeypatch.setattr(admin_documents, "document_exists", lambda title: title == "report.pdf")
    monkeypatch.setattr(
        admin_documents,
        "ingest_upload_file",
        lambda file, target_title=None, **kwargs: (target_title or file.filename, 6),
    )

    ok = client.put(
        "/api/admin/documents/report.pdf",
        files={"file": ("report_v2.pdf", BytesIO(b"%PDF-1.4"), "application/pdf")},
    )
    assert ok.status_code == 200
    assert ok.json()["filename"] == "report.pdf"
    assert ok.json()["replaced"] is True
    assert ok.json()["chunks_created"] == 6

    missing = client.put(
        "/api/admin/documents/unknown.pdf",
        files={"file": ("report_v2.pdf", BytesIO(b"%PDF-1.4"), "application/pdf")},
    )
    assert missing.status_code == 404


def test_admin_rename_document(client, monkeypatch):
    def fake_rename(old_title, new_title):
        if new_title == "taken.pdf":
            raise FileExistsError("Document 'taken.pdf' already exists")
        if old_title == "missing.pdf":
            return 0
        return 4

    monkeypatch.setattr(admin_documents, "rename_document", fake_rename)

    ok = client.patch("/api/admin/documents/old.pdf", json={"new_title": "new.pdf"})
    assert ok.status_code == 200
    assert ok.json()["new_title"] == "new.pdf"
    assert ok.json()["chunks_updated"] == 4

    conflict = client.patch("/api/admin/documents/old.pdf", json={"new_title": "taken.pdf"})
    assert conflict.status_code == 409

    missing = client.patch("/api/admin/documents/missing.pdf", json={"new_title": "new.pdf"})
    assert missing.status_code == 404


def test_admin_delete_and_bulk_delete(client, monkeypatch):
    monkeypatch.setattr(admin_documents, "delete_document", lambda title: 5 if title == "a.pdf" else 0)
    monkeypatch.setattr(
        admin_documents,
        "delete_documents_bulk",
        lambda titles: {
            "deleted_documents": ["a.pdf"],
            "not_found_documents": ["z.pdf"],
            "total_chunks_deleted": 5,
        },
    )

    ok = client.delete("/api/admin/documents/a.pdf")
    assert ok.status_code == 200
    assert ok.json()["chunks_deleted"] == 5

    missing = client.delete("/api/admin/documents/missing.pdf")
    assert missing.status_code == 404

    bulk = client.post("/api/admin/documents/bulk-delete", json={"titles": ["a.pdf", "z.pdf"]})
    assert bulk.status_code == 200
    assert bulk.json()["deleted_documents"] == ["a.pdf"]
    assert bulk.json()["not_found_documents"] == ["z.pdf"]
    assert bulk.json()["total_chunks_deleted"] == 5
