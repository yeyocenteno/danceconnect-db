from unittest.mock import Mock

import pytest
from sqlalchemy.exc import SQLAlchemyError


def test_health_devuelve_200_con_la_base_de_datos_disponible(client):
    respuesta = client.get("/health")

    assert respuesta.status_code == 200
    assert respuesta.get_json() == {"status": "ok", "database_connected": True}


def test_health_devuelve_503_si_falla_la_consulta(client, db, monkeypatch):
    ejecutar = Mock(side_effect=SQLAlchemyError("Falla de base de datos simulada"))
    monkeypatch.setattr(db.session, "execute", ejecutar)

    respuesta = client.get("/health")

    assert respuesta.status_code == 503
    assert respuesta.get_json() == {"status": "error", "database_connected": False}
    ejecutar.assert_called_once()


def test_rutas_de_tablas_retiradas_devuelven_404_con_y_sin_jwt(client, users, auth_header):
    headers = auth_header(users["owner"])
    for tabla in ("usuarios", "clases", "eventos", "playlists", "videos", "seguidores"):
        ruta = f"/{tabla}"
        assert client.get(ruta).status_code == 404, ruta
        assert client.get(ruta, headers=headers).status_code == 404, ruta


# POST /classes already checks the missing JWT in tests/classes/test_classes.py.
@pytest.mark.parametrize(
    ("metodo", "ruta"),
    [
        pytest.param("GET", "/classes/me", id="listar-mis-clases"),
        pytest.param("PUT", "/classes/clase-de-prueba", id="editar-clase"),
        pytest.param("DELETE", "/classes/clase-de-prueba", id="borrar-clase"),
        pytest.param("GET", "/usuarios/me", id="obtener-mi-perfil"),
        pytest.param("PUT", "/usuarios/me", id="editar-mi-perfil"),
        pytest.param("DELETE", "/usuarios/me", id="borrar-mi-perfil"),
        pytest.param("PUT", "/usuarios/setup-initial", id="configurar-perfil"),
        pytest.param("GET", "/usuarios/search", id="buscar-usuarios"),
        pytest.param("GET", "/usuarios/usuario-de-prueba", id="ver-perfil-publico"),
        pytest.param("POST", "/usuarios/usuario-de-prueba/follow", id="seguir-usuario"),
        pytest.param(
            "DELETE", "/usuarios/usuario-de-prueba/follow", id="dejar-de-seguir-usuario"
        ),
        pytest.param("POST", "/usuarios/me/favorites", id="agregar-favorito"),
        pytest.param("DELETE", "/usuarios/me/favorites", id="quitar-favorito"),
    ],
)
def test_ruta_protegida_sin_token_devuelve_401(client, metodo, ruta):
    respuesta = client.open(ruta, method=metodo)

    assert respuesta.status_code == 401
