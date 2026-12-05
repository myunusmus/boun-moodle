"""App-wide response behaviour: JSON content type and UTF-8 encoding."""


def test_json_declares_utf8_charset(client, seed):
    r = client.get("/api/v1/courses")
    assert r.status_code == 200
    assert r.headers["Content-Type"] == "application/json; charset=utf-8"
    # Non-ASCII names are sent as raw UTF-8, not \u escapes.
    assert "Ayşe".encode("utf-8") in r.data


def test_error_responses_declare_utf8_charset(client):
    r = client.get("/api/v1/does-not-exist")
    assert r.status_code == 404
    assert r.headers["Content-Type"] == "application/json; charset=utf-8"
