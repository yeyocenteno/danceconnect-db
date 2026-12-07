from uuid import UUID

import pytest


@pytest.fixture
def clase(users, guardar_clase):
    return guardar_clase(users["owner"])


@pytest.fixture
def datos_clase():
    return {
        "title": "Introducción a la bachata",
        "discipline": "Danza",
        "subdiscipline": "Bachata",
        "difficulty": "Principiante",
        "imageUrl": "https://images.example.invalid/bachata.png",
        "startTime": "16:00",
        "endTime": "17:00",
    }


def test_listar_clases_devuelve_resumen_publico(client, clase, users):
    respuesta = client.get("/classes")

    assert respuesta.status_code == 200
    resumen, = respuesta.get_json()
    assert resumen["id"] == clase.id
    assert resumen["title"] == clase.name
    assert resumen["publisherId"] == users["owner"].id
    assert resumen["publisherUsername"] == users["owner"].username
    assert resumen["imageUrl"] == clase.thumbnailUrl


def test_detalle_de_clase_devuelve_descripcion_video_y_duracion(client, clase):
    respuesta = client.get(f"/classes/{clase.id}")

    assert respuesta.status_code == 200
    detalle = respuesta.get_json()
    assert detalle["id"] == clase.id
    assert detalle["description"] == clase.description
    assert detalle["videoUrl"] == clase.videoUrl
    assert detalle["duration"] == clase.duration
    assert detalle["totalFavorites"] == 0


def test_detalle_de_clase_inexistente_devuelve_404(client):
    respuesta = client.get("/classes/clase-inexistente")

    assert respuesta.status_code == 404


def test_crear_clase_con_jwt_persiste_y_asigna_el_publicador_del_token(
    client, users, auth_header, datos_clase
):
    datos_clase["publisherId"] = users["other"].id
    respuesta = client.post(
        "/classes", json=datos_clase, headers=auth_header(users["owner"])
    )

    assert respuesta.status_code == 201
    creada = respuesta.get_json()
    assert UUID(creada["id"]).version == 4
    assert creada["publisherId"] == users["owner"].id
    detalle = client.get(f"/classes/{creada['id']}")
    assert detalle.status_code == 200
    datos_guardados = detalle.get_json()
    for campo in ("title", "discipline", "subdiscipline", "startTime", "endTime"):
        assert datos_guardados[campo] == datos_clase[campo]


def test_crear_clase_sin_jwt_devuelve_401(client, datos_clase):
    respuesta = client.post("/classes", json=datos_clase)

    assert respuesta.status_code == 401


@pytest.mark.parametrize("campo", ["title", "discipline", "difficulty", "imageUrl"])
def test_crear_clase_sin_campo_obligatorio_devuelve_400(
    client, users, auth_header, datos_clase, campo
):
    del datos_clase[campo]

    respuesta = client.post(
        "/classes", json=datos_clase, headers=auth_header(users["owner"])
    )

    assert respuesta.status_code == 400
    assert campo in respuesta.get_json()["error"]
    assert client.get("/classes").get_json() == []


def test_crear_clase_con_hora_final_anterior_devuelve_400(
    client, users, auth_header, datos_clase
):
    datos_clase["endTime"] = "15:59"

    respuesta = client.post(
        "/classes", json=datos_clase, headers=auth_header(users["owner"])
    )

    assert respuesta.status_code == 400
    assert respuesta.get_json()["error"] == "endTime no puede ser anterior a startTime"
    assert client.get("/classes").get_json() == []


def test_editar_clase_propia_persiste_los_cambios(client, clase, users, auth_header):
    ruta = f"/classes/{clase.id}"
    cambios = {"title": "Salsa intermedia", "description": "Trabajo en pareja."}

    respuesta = client.put(ruta, json=cambios, headers=auth_header(users["owner"]))

    assert respuesta.status_code == 200
    detalle = client.get(ruta).get_json()
    assert detalle["title"] == cambios["title"]
    assert detalle["description"] == cambios["description"]


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="routes/classes.py:211-225 guarda un horario invertido y devuelve 200",
)
def test_editar_clase_propia_con_hora_final_anterior_devuelve_400(
    client, clase, users, auth_header
):
    respuesta = client.put(
        f"/classes/{clase.id}",
        json={"endTime": "09:59"},
        headers=auth_header(users["owner"]),
    )

    assert respuesta.status_code == 400


def test_editar_clase_ajena_devuelve_403(client, clase, users, auth_header):
    ruta = f"/classes/{clase.id}"
    respuesta = client.put(
        ruta, json={"title": "Cambio ajeno"}, headers=auth_header(users["other"])
    )

    assert respuesta.status_code == 403
    assert client.get(ruta).get_json()["title"] == clase.name


def test_borrar_clase_propia_la_elimina(client, clase, users, auth_header):
    ruta = f"/classes/{clase.id}"
    respuesta = client.delete(ruta, headers=auth_header(users["owner"]))

    assert respuesta.status_code == 200
    assert client.get(ruta).status_code == 404


def test_borrar_clase_ajena_devuelve_403(client, clase, users, auth_header):
    ruta = f"/classes/{clase.id}"
    respuesta = client.delete(ruta, headers=auth_header(users["other"]))

    assert respuesta.status_code == 403
    assert client.get(ruta).status_code == 200


@pytest.mark.parametrize(
    ("metodo", "opciones"),
    [("PUT", {"json": {"title": "Cambio"}}), ("DELETE", {})],
    ids=["editar", "borrar"],
)
def test_modificar_clase_inexistente_devuelve_404(
    client, users, auth_header, metodo, opciones
):
    respuesta = client.open(
        "/classes/clase-inexistente",
        method=metodo,
        headers=auth_header(users["owner"]),
        **opciones,
    )

    assert respuesta.status_code == 404


def test_listar_mis_clases_excluye_publicaciones_ajenas(
    client, clase, users, auth_header, guardar_clase
):
    guardar_clase(users["other"])

    respuesta = client.get("/classes/me", headers=auth_header(users["owner"]))

    assert respuesta.status_code == 200
    assert [publicacion["id"] for publicacion in respuesta.get_json()] == [clase.id]
