from datetime import datetime, timedelta

import pytest

from database import Clase
from routes import classes


@pytest.fixture
def guardar_publicaciones(app, db, users):
    def guardar(*publicaciones):
        with app.app_context():
            db.session.add_all(
                [
                    Clase(**{
                        "name": datos["id"],
                        "publisherId": users["owner"].id,
                        "publishDate": datetime(2030, 1, 1),
                        **datos,
                    })
                    for datos in publicaciones
                ]
            )
            db.session.commit()

    return guardar


def test_filtrar_por_tipo_y_gratuidad_en_el_feed(client, guardar_publicaciones):
    fecha = datetime(2030, 2, 1)
    guardar_publicaciones(
        {"id": "clase-gratis", "price": 0},
        {"id": "clase-con-precio", "price": 50},
        {"id": "clase-sin-precio"},
        {"id": "evento-gratis", "postType": "event", "eventDate": fecha, "isFree": True},
        {"id": "evento-cero", "postType": "event", "eventDate": fecha, "price": 0},
        {"id": "evento-con-precio", "postType": "event", "eventDate": fecha, "price": 50},
    )

    clases = client.get("/classes?type=class")
    gratuitos = client.get("/classes?free=true")
    eventos_gratis = client.get("/classes?type=event&free=true")

    assert clases.status_code == gratuitos.status_code == eventos_gratis.status_code == 200
    assert {clase["id"] for clase in clases.get_json()} == {
        "clase-gratis", "clase-con-precio", "clase-sin-precio",
    }
    assert {clase["id"] for clase in gratuitos.get_json()} == {
        "clase-gratis", "evento-gratis", "evento-cero",
    }
    assert {clase["id"] for clase in eventos_gratis.get_json()} == {"evento-gratis", "evento-cero"}
    assert all(clase["free"] is True for clase in gratuitos.get_json())


def test_ordenar_eventos_proximos_antes_de_pasados_y_sin_fecha_al_final(
    client, guardar_publicaciones, monkeypatch
):
    ahora = datetime(2030, 1, 10, 12)
    monkeypatch.setattr(classes, "_utc_now", lambda: ahora)
    guardar_publicaciones(
        {"id": "clase"},
        {"id": "evento-sin-fecha", "postType": "event"},
        {"id": "pasado-antiguo", "postType": "event", "eventDate": ahora - timedelta(days=2)},
        {"id": "futuro-lejano", "postType": "event", "eventDate": ahora + timedelta(days=2)},
        {"id": "pasado-reciente", "postType": "event", "eventDate": ahora - timedelta(minutes=1)},
        {"id": "futuro-cercano", "postType": "event", "eventDate": ahora + timedelta(minutes=1)},
        {"id": "evento-ahora", "postType": "event", "eventDate": ahora},
    )

    respuesta = client.get("/classes?type=event")
    pagina = client.get("/classes?type=event&limit=2&offset=2")

    assert respuesta.status_code == pagina.status_code == 200
    assert [clase["id"] for clase in respuesta.get_json()] == [
        "evento-ahora", "futuro-cercano", "futuro-lejano",
        "pasado-reciente", "pasado-antiguo", "evento-sin-fecha",
    ]
    assert [clase["id"] for clase in pagina.get_json()] == ["futuro-lejano", "pasado-reciente"]


def test_feed_sin_tipo_ordena_por_publicacion_descendente_y_pagina_con_desempate(
    client, guardar_publicaciones
):
    reciente = datetime(2030, 1, 5)
    guardar_publicaciones(
        {"id": "antigua", "publishDate": datetime(2030, 1, 2)},
        {"id": "b", "publishDate": reciente},
        {"id": "a", "publishDate": reciente, "postType": "event", "eventDate": datetime(2035, 1, 1)},
    )

    sin_filtros = client.get("/classes")
    con_limite = client.get("/classes?limit=1")
    segunda = client.get("/classes?limit=1&offset=1")
    con_offset = client.get("/classes?offset=2")

    assert [clase["id"] for clase in sin_filtros.get_json()] == ["a", "b", "antigua"]
    assert [clase["id"] for clase in con_limite.get_json()] == ["a"]
    assert [clase["id"] for clase in segunda.get_json()] == ["b"]
    assert [clase["id"] for clase in con_offset.get_json()] == ["antigua"]
    assert client.get("/classes?offset=3").get_json() == []


def test_feed_aplica_tope_sin_paginacion_y_acepta_limit_50(client, guardar_publicaciones):
    guardar_publicaciones(*({"id": f"clase-{i:03}"} for i in range(501)))

    assert len(client.get("/classes").get_json()) == 500
    assert len(client.get("/classes?limit=50").get_json()) == 50
    assert len(client.get("/classes?offset=1").get_json()) == 500


@pytest.mark.parametrize(
    ("query", "parametro"),
    [
        ("type=show", "type"),
        ("type=", "type"),
        ("type=class&type=event", "type"),
        ("free=false", "free"),
        ("free=1", "free"),
        ("free=", "free"),
        ("limit=0", "limit"),
        ("limit=51", "limit"),
        ("limit=1.5", "limit"),
        ("limit=", "limit"),
        ("offset=-1", "offset"),
        ("offset=abc", "offset"),
        ("offset=9223372036854775808", "offset"),
    ],
)
def test_feed_rechaza_filtros_y_paginacion_invalidos(client, query, parametro):
    respuesta = client.get(f"/classes?{query}")

    assert respuesta.status_code == 400
    assert parametro in respuesta.get_json()["error"]
