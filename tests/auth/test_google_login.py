import pytest
import requests
from flask_jwt_extended import decode_token
from sqlalchemy import select

from database import Usuario


def google_payload(**overrides):
    return {
        "aud": "test-google-audience",
        "sub": "google-new-user",
        "email": "new-user@example.invalid",
        "name": "Google Test User",
        "picture": "https://images.example.invalid/profile.png",
        **overrides,
    }


def test_google_login_valid_token_creates_user_and_issues_jwt(
    app, client, db, google_tokeninfo
):
    payload = google_payload()
    google_tokeninfo.return_value.status_code = 200
    google_tokeninfo.return_value.json.return_value = payload

    response = client.post("/auth/google-login", json={"id_token": "test-id-token"})

    assert response.status_code == 200
    body = response.get_json()
    assert body["is_new_user"] is True
    assert body["id"] == payload["sub"]
    assert body["email"] == payload["email"]
    assert body["picture"] == payload["picture"]
    with app.app_context():
        assert decode_token(body["accessToken"])["sub"] == payload["sub"]
        created_user = db.session.get(Usuario, payload["sub"])
        assert created_user.email == payload["email"]
        assert created_user.username is None
    google_tokeninfo.assert_called_once_with(
        "https://oauth2.googleapis.com/tokeninfo?id_token=test-id-token",
        timeout=10,
    )


def test_google_login_valid_token_updates_existing_user_and_issues_jwt(
    app, client, db, users, google_tokeninfo
):
    owner = users["owner"]
    payload = google_payload(sub=owner.id, email=owner.email)
    google_tokeninfo.return_value.status_code = 200
    google_tokeninfo.return_value.json.return_value = payload

    response = client.post("/auth/google-login", json={"id_token": "test-id-token"})

    assert response.status_code == 200
    body = response.get_json()
    assert body["is_new_user"] is False
    assert body["id"] == owner.id
    with app.app_context():
        assert decode_token(body["accessToken"])["sub"] == owner.id
        existing_user = db.session.get(Usuario, owner.id)
        assert existing_user.name == payload["name"]
        assert existing_user.picture == payload["picture"]
        assert existing_user.username == owner.username
    google_tokeninfo.assert_called_once()


def test_google_login_invalid_token_returns_401(client, google_tokeninfo):
    google_tokeninfo.return_value.status_code = 400

    response = client.post("/auth/google-login", json={"id_token": "invalid-id-token"})

    assert response.status_code == 401
    assert response.get_json() == {"error": "Invalid token from Google"}
    google_tokeninfo.assert_called_once()


def test_google_login_wrong_audience_returns_403_without_creating_user(
    app, client, db, google_tokeninfo
):
    google_tokeninfo.return_value.status_code = 200
    google_tokeninfo.return_value.json.return_value = google_payload(aud="another-app")

    response = client.post("/auth/google-login", json={"id_token": "wrong-audience-token"})

    assert response.status_code == 403
    assert response.get_json() == {"error": "Token was not issued for this server"}
    with app.app_context():
        assert db.session.scalar(select(Usuario.id)) is None
    google_tokeninfo.assert_called_once()


def test_login_google_sin_id_token_devuelve_400_sin_llamar_a_google(client, google_tokeninfo):
    respuesta = client.post("/auth/google-login", json={"campo_invalido": "valor"})

    assert respuesta.status_code == 400
    assert respuesta.get_json() == {"error": "Missing id_token"}
    google_tokeninfo.assert_not_called()


@pytest.mark.parametrize(
    "error",
    [requests.exceptions.ConnectionError, requests.exceptions.Timeout],
    ids=["conexion", "timeout"],
)
def test_login_google_con_falla_de_red_devuelve_502_o_503(
    app, client, db, google_tokeninfo, error
):
    google_tokeninfo.side_effect = error("tokeninfo?id_token=test-id-token")

    respuesta = client.post("/auth/google-login", json={"id_token": "test-id-token"})

    google_tokeninfo.assert_called_once()
    assert respuesta.status_code == 502
    assert respuesta.get_json() == {"error": "No se pudo verificar el token con Google"}
    with app.app_context():
        assert db.session.scalar(select(Usuario.id)) is None
