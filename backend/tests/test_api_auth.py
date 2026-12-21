def test_optional_api_token_and_pages_cors(monkeypatch, tmp_path):
    monkeypatch.setenv("AVITO_DB_PATH", str(tmp_path / "api-auth.db"))
    monkeypatch.delenv("AVITO_API_TOKEN", raising=False)
    monkeypatch.setenv("AVITO_CORS_ORIGINS", "https://jdf.io")

    # Import after environment setup so the app uses an isolated SQLite database
    # and the configured Pages origin for this test.
    from fastapi.testclient import TestClient
    from backend.app.main import app

    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200
        assert client.get("/api/categories").status_code == 200
        monkeypatch.setenv("AVITO_API_TOKEN", "test-only-token")

        denied = client.get("/api/categories", headers={"Origin": "https://jdf.io"})
        assert denied.status_code == 401
        assert denied.headers["access-control-allow-origin"] == "https://jdf.io"

        allowed = client.get("/api/categories", headers={
            "Origin": "https://jdf.io",
            "Authorization": "Bearer test-only-token",
        })
        assert allowed.status_code == 200

        preflight = client.options("/api/listings", headers={
            "Origin": "https://jdf.io",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        })
        assert preflight.status_code == 200
        assert preflight.headers["access-control-allow-origin"] == "https://jdf.io"
