import base64
import secrets
from pathlib import Path
from unittest.mock import Mock

import pytest


@pytest.mark.parametrize(
    "tabla", ["usuarios", "clases", "eventos", "playlists", "videos", "seguidores"]
)
def test_tabla_heredada_sin_jwt_devuelve_401_sin_leer_archivos(client, monkeypatch, tabla):
    leer = Mock()
    monkeypatch.setattr("app.leer_json", leer)

    respuesta = client.get(f"/{tabla}")

    assert respuesta.status_code == 401
    leer.assert_not_called()


def test_tabla_heredada_con_jwt_devuelve_el_json(client, users, auth_header, monkeypatch, tmp_path):
    monkeypatch.setattr("shared.DATA_DIR", str(tmp_path))
    (tmp_path / "usuarios.json").write_text('[{"id":"usuario-de-prueba"}]', encoding="utf-8")

    respuesta = client.get("/usuarios", headers=auth_header(users["owner"]))

    assert respuesta.status_code == 200
    assert respuesta.get_json() == [{"id": "usuario-de-prueba"}]


def test_tabla_inexistente_conserva_respuesta_404_sin_jwt(client):
    respuesta = client.get("/tabla-inexistente")

    assert respuesta.status_code == 404
    assert respuesta.get_json() == {"error": "Tabla no existe"}


def test_arranque_y_lectura_sin_datos_no_crean_directorio_nfs(client, users, auth_header):
    from shared import DATA_DIR

    directorio = Path(DATA_DIR)
    assert not directorio.exists()

    respuesta = client.get("/usuarios", headers=auth_header(users["owner"]))

    assert respuesta.status_code == 200
    assert respuesta.get_json() == []
    assert not directorio.exists()


def test_guardar_json_plano_crea_directorio_solo_al_escribir(tmp_path, monkeypatch):
    from shared import load_json, save_json

    directorio = tmp_path / "datos"
    monkeypatch.setattr("shared.DATA_DIR", str(directorio))
    assert load_json("usuarios") == []
    assert not directorio.exists()

    save_json("usuarios", [{"id": "usuario-de-prueba"}])

    assert load_json("usuarios") == [{"id": "usuario-de-prueba"}]


def test_guardar_json_cifrado_crea_directorio_solo_al_escribir(tmp_path, monkeypatch):
    from utils import guardar_json, leer_json

    clave = base64.b64encode(secrets.token_bytes(16)).decode("ascii")
    monkeypatch.setenv("NFS_AES_KEY_BASE64", clave)
    archivo = tmp_path / "datos" / "usuarios.json"
    assert not archivo.parent.exists()

    guardar_json(archivo, [{"id": "usuario-de-prueba"}])

    assert leer_json(archivo) == [{"id": "usuario-de-prueba"}]
