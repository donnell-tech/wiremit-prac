from app import create_app


def test_health_ok_when_database_is_up(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_health_503_when_database_is_down():
    # Point the app at a port where nothing listens, instead of mocking the database.
    # 127.0.0.1, not localhost: on Windows each refused address takes about 2 seconds,
    # and localhost would try two of them (::1, then 127.0.0.1).
    app = create_app({"TESTING": True, "DB_HOST": "127.0.0.1", "DB_PORT": 1})

    response = app.test_client().get("/health")

    assert response.status_code == 503
    assert response.get_json() == {"status": "error", "error": "Database unreachable"}


def test_unknown_url_gives_json_404(client):
    response = client.get("/nope")

    assert response.status_code == 404
    assert response.get_json() == {"error": "Not found"}


def test_wrong_method_gives_json_405(client):
    response = client.post("/health")

    assert response.status_code == 405
    assert response.get_json() == {"error": "Method not allowed"}
    assert "GET" in response.headers["Allow"]
