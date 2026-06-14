from tests.conftest import login


def test_login_success_redirects_to_app(client):
    resp = login(client, "admin")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/app/incidents")


def test_login_bad_credentials(client):
    resp = client.post("/login", data={"username": "admin", "password": "nope"})
    assert resp.status_code == 200
    assert b"Invalid username or password" in resp.data


def test_protected_dash_redirects_when_logged_out(client):
    resp = client.get("/app/incidents")
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]


def test_root_redirects_to_login_when_logged_out(client):
    resp = client.get("/")
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]


def test_register_forbidden_for_reporter(client):
    login(client, "rep")
    resp = client.get("/register")
    assert resp.status_code == 403


def test_register_allowed_for_admin(client):
    login(client, "admin")
    resp = client.get("/register")
    assert resp.status_code == 200
    assert b"Create user" in resp.data


def test_logout_clears_session(client):
    login(client, "admin")
    resp = client.get("/logout")
    assert resp.status_code == 302
    # After logout, protected route bounces to login again.
    resp2 = client.get("/app/incidents")
    assert resp2.status_code == 302
    assert "/login" in resp2.headers["Location"]
