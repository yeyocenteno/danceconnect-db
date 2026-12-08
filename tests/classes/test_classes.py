from datetime import datetime
from decimal import Decimal
from uuid import UUID

import pytest

from database import Clase
from routes import classes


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
    client, users, auth_header, datos_clase, monkeypatch
):
    monkeypatch.setattr(classes, "_utc_now", lambda: datetime(2030, 7, 16, 2))
    datos_clase["publisherId"] = users["other"].id
    respuesta = client.post(
        "/classes", json=datos_clase, headers=auth_header(users["owner"])
    )

    assert respuesta.status_code == 201
    creada = respuesta.get_json()
    assert UUID(creada["id"]).version == 4
    assert creada["publisherId"] == users["owner"].id
    assert creada["postType"] == "class"
    assert creada["isFree"] is False
    assert creada["price"] is None
    assert creada["eventDate"] is None
    assert creada["publishDate"] == "2030-07-16"
    assert creada["date"] == "2030-07-15"
    detalle = client.get(f"/classes/{creada['id']}")
    assert detalle.status_code == 200
    datos_guardados = detalle.get_json()
    for campo in ("title", "discipline", "subdiscipline", "startTime", "endTime"):
        assert datos_guardados[campo] == datos_clase[campo]


def test_crear_clase_sin_jwt_devuelve_401(client, datos_clase):
    respuesta = client.post("/classes", json=datos_clase)

    assert respuesta.status_code == 401


@pytest.mark.parametrize("nombre", ["María López", "Á" * 120], ids=["personalizado", "limite"])
def test_crear_clase_persiste_y_lista_el_instructor_personalizado(
    app, db, client, users, auth_header, datos_clase, nombre
):
    respuesta = client.post(
        "/classes",
        headers=auth_header(users["owner"]),
        json={**datos_clase, "instructorName": f"  {nombre}  "},
    )
    assert respuesta.status_code == 201
    creada = respuesta.get_json()
    assert creada["instructorName"] == nombre
    with app.app_context():
        assert db.session.get(Clase, creada["id"]).instructor_name == nombre

    listado = client.get("/classes")
    assert listado.status_code == 200
    publicacion, = listado.get_json()
    assert publicacion["id"] == creada["id"]
    assert publicacion["instructorName"] == nombre
    assert publicacion["publisherUsername"] == users["owner"].username


@pytest.mark.parametrize(
    "campo",
    [{}, {"instructorName": "   "}, {"instructorName": None}],
    ids=["omitido", "espacios", "nulo"],
)
def test_crear_clase_sin_instructor_usa_el_nombre_del_publicador(
    app, db, client, users, auth_header, datos_clase, campo
):
    publicador = users["owner"]
    respuesta = client.post(
        "/classes", headers=auth_header(publicador), json={**datos_clase, **campo}
    )
    assert respuesta.status_code == 201
    creada = respuesta.get_json()
    assert creada["instructorName"] == publicador.name
    with app.app_context():
        assert db.session.get(Clase, creada["id"]).instructor_name is None


@pytest.mark.parametrize("vacio", ["", "   ", None], ids=["vacio", "espacios", "nulo"])
def test_editar_clase_actualiza_y_limpia_el_instructor(
    app, db, client, clase, users, auth_header, vacio
):
    publicador = users["owner"]
    headers = auth_header(publicador)
    ruta = f"/classes/{clase.id}"
    assert client.get(ruta).get_json()["instructorName"] == publicador.name

    assert client.put(ruta, headers=headers, json={"instructorName": "  Ana Pérez  "}).status_code == 200
    assert client.put(ruta, headers=headers, json={"title": "Salsa avanzada"}).status_code == 200
    assert client.get(ruta).get_json()["instructorName"] == "Ana Pérez"

    assert client.put(ruta, headers=headers, json={"instructorName": vacio}).status_code == 200
    assert client.get(ruta).get_json()["instructorName"] == publicador.name
    with app.app_context():
        assert db.session.get(Clase, clase.id).instructor_name is None


def test_clase_con_eventdate_persiste_la_fecha_programada_en_el_detalle(
    client, users, auth_header, datos_clase, monkeypatch
):
    monkeypatch.setattr(classes, "_utc_now", lambda: datetime(2026, 12, 8, 18))
    datos_clase.update(
        postType="class",
        date="2026-12-16",
        eventDate="2026-12-16T23:30",
        startTime="23:30",
        endTime="23:59",
    )
    creada = client.post("/classes", json=datos_clase, headers=auth_header(users["owner"]))
    assert creada.status_code == 201

    detalle = client.get(f"/classes/{creada.get_json()['id']}")
    assert detalle.status_code == 200
    publicacion = detalle.get_json()
    assert publicacion["postType"] == "class"
    assert publicacion["eventDate"] == "2026-12-17T05:30:00+00:00"
    assert publicacion["date"] == "2026-12-16"
    assert publicacion["publishDate"] == "2026-12-08"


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


def test_editar_clase_propia_con_hora_final_anterior_devuelve_400(
    client, clase, users, auth_header
):
    respuesta = client.put(
        f"/classes/{clase.id}",
        json={"endTime": "09:59"},
        headers=auth_header(users["owner"]),
    )

    assert respuesta.status_code == 400
    assert respuesta.get_json()["error"] == "endTime no puede ser anterior a startTime"
    assert client.get(f"/classes/{clase.id}").get_json()["endTime"] == clase.endTime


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


def test_publicar_desde_android_con_alias_heredados_y_campos_ignorados(
    client, users, auth_header
):
    propietario = users["owner"]
    respuesta = client.post(
        "/classes",
        headers=auth_header(propietario),
        json={
            "id": "",
            "title": "Clase de salsa",
            "style": "Salsa",
            "difficulty": "Principiante",
            "date": "2001-01-01",
            "publishDate": "2001-01-01",
            "imageUrl": "content://danceconnect/images/1",
            "publisherId": "mock-user",
            "publisherUsername": "mock-name",
            "publisherImageUrl": "",
            "instructorName": "Instructor simulado",
            "description": "Practica con nosotros",
            "time": "19:30",
            "endTime": "20:30",
            "location": "",
            "address": "",
            "price": 150.0,
            "currency": "MXN",
            "capacity": 30,
            "currentAttendees": 0,
            "isAvailable": True,
            "totalFavorites": 0,
        },
    )

    assert respuesta.status_code == 201
    clase_creada = respuesta.get_json()
    assert clase_creada["postType"] == "class"
    assert clase_creada["publisherId"] == propietario.id
    assert clase_creada["publisherUsername"] == propietario.username
    assert clase_creada["imageUrl"] == "content://danceconnect/images/1"
    assert clase_creada["discipline"] == "Salsa"
    assert clase_creada["time"] == clase_creada["startTime"] == "19:30"
    assert clase_creada["date"] != "2001-01-01"
    assert clase_creada["publishDate"] != "2001-01-01"
    assert clase_creada["price"] == 150.0
    assert clase_creada["currency"] == "MXN"
    assert clase_creada["isAvailable"] is True


@pytest.mark.parametrize(
    "android_470efcd",
    [pytest.param(True, id="android-470efcd"), pytest.param(False, id="sin-campos-nuevos")],
)
def test_post_de_android_crea_una_clase_y_conserva_la_respuesta_historica(
    client, users, auth_header, monkeypatch, android_470efcd
):
    monkeypatch.setattr(classes, "_utc_now", lambda: datetime(2030, 7, 15, 16))
    cuerpo = {
        "id": "",
        "title": "Introducción a la bachata",
        "style": "Bachata",
        "difficulty": "Principiante",
        "date": "2030-07-20",
        "imageUrl": "https://picsum.photos/400/300",
        "publisherId": "test-owner",
        "publisherUsername": "test_owner",
        "instructorName": "Test Owner",
        "description": "Pasos básicos y vueltas.",
        "publishDate": "2030-07-15",
        "time": "16:00",
        "capacity": 30,
        "discipline": "Danza",
        "subdiscipline": "Bachata",
        "startTime": "16:00",
        "endTime": "17:00",
        "currentAttendees": 0,
        "isAvailable": True,
        "totalFavorites": 0,
    }
    if android_470efcd:
        # Gson omits nulls for the profile picture, playlist and event date.
        cuerpo.update(
            location="Estudio de baile",
            address="Calle Uno 15",
            price=0.0,
            currency="MXN",
            postType="class",
            isFree=False,
        )

    respuesta = client.post("/classes", headers=auth_header(users["owner"]), json=cuerpo)

    assert respuesta.status_code == 201
    creada = respuesta.get_json()
    assert UUID(creada["id"]).version == 4
    respuesta_historica = {
        campo: cuerpo[campo]
        for campo in (
            "publisherId", "publisherUsername", "publishDate", "title", "style", "discipline",
            "subdiscipline", "startTime", "endTime", "time", "difficulty",
            "imageUrl", "description", "instructorName", "totalFavorites", "isAvailable",
        )
    }
    respuesta_historica["publisherImageUrl"] = ""
    assert {campo: creada[campo] for campo in respuesta_historica} == respuesta_historica
    assert creada["postType"] == "class"
    assert creada["isFree"] is False
    assert creada["eventDate"] is None
    assert creada["price"] == cuerpo.get("price")
    assert client.get(f"/classes/{creada['id']}").get_json() == creada


def test_evento_persiste_y_usa_la_misma_respuesta_en_todas_las_lecturas(
    app, client, db, users, auth_header, datos_clase
):
    headers = auth_header(users["owner"])
    datos_clase.update(
        postType="event",
        eventDate="2030-01-15T19:15:00-06:00",
        price="123.45",
        location="Salón principal",
        address="Calle Uno 15",
        spotifyPlaylistUrl="https://open.spotify.com/playlist/abc?si=xyz",
    )

    respuesta = client.post("/classes", headers=headers, json=datos_clase)

    assert respuesta.status_code == 201
    class_id = respuesta.get_json()["id"]
    with app.app_context():
        assert db.session.get(Clase, class_id).price == Decimal("123.45")
    favorito = client.post(
        "/usuarios/me/favorites",
        headers=auth_header(users["other"]),
        json={"class_id": class_id},
    )
    assert favorito.status_code == 200

    detalle = client.get(f"/classes/{class_id}").get_json()
    resumen, = client.get("/classes").get_json()
    propia, = client.get("/classes/me", headers=headers).get_json()
    assert detalle == resumen == propia
    assert set(detalle) == {
        "id", "publisherId", "publisherUsername", "publisherImageUrl", "publishDate",
        "title", "description", "style", "discipline", "subdiscipline", "startTime",
        "endTime", "time", "difficulty", "date", "imageUrl", "videoUrl", "duration",
        "instructorName", "isAvailable", "totalFavorites", "postType", "isFree", "price",
        "currency", "eventDate", "location", "address", "spotifyPlaylistUrl", "free",
    }
    assert detalle["postType"] == "event"
    assert detalle["eventDate"] == "2030-01-16T01:15:00+00:00"
    assert detalle["date"] == "2030-01-15"
    assert detalle["price"] == 123.45
    assert detalle["currency"] == "MXN"
    assert detalle["location"] == datos_clase["location"]
    assert detalle["address"] == datos_clase["address"]
    assert detalle["spotifyPlaylistUrl"] == datos_clase["spotifyPlaylistUrl"]
    assert detalle["free"] is False
    assert detalle["totalFavorites"] == 1


@pytest.mark.parametrize(
    ("entrada", "instante_utc"),
    [
        pytest.param("2030-07-15T20:00:00", "2030-07-16T02:00:00+00:00", id="mexico-20h"),
        pytest.param("2030-07-15T23:30:00", "2030-07-16T05:30:00+00:00", id="mexico-23h30"),
        pytest.param("2030-07-16T03:30:00+02:00", "2030-07-16T01:30:00+00:00", id="zona-mas-2"),
    ],
)
def test_eventdate_guarda_utc_y_date_devuelve_el_dia_en_mexico(
    app, client, db, users, auth_header, datos_clase, entrada, instante_utc
):
    respuesta = client.post(
        "/classes",
        headers=auth_header(users["owner"]),
        json={**datos_clase, "postType": "event", "eventDate": entrada},
    )

    assert respuesta.status_code == 201
    creada = respuesta.get_json()
    detalle = client.get(f"/classes/{creada['id']}").get_json()
    assert detalle == creada
    assert detalle["eventDate"] == instante_utc
    assert detalle["date"] == "2030-07-15"
    with app.app_context():
        guardada = db.session.get(Clase, creada["id"])
        assert guardada.eventDate == datetime.fromisoformat(instante_utc).replace(tzinfo=None)


def test_feed_ordena_eventos_del_mismo_dia_en_mexico_segun_el_instante_actual(
    client, users, auth_header, datos_clase, monkeypatch
):
    # 20:30 del 15 de julio en Ciudad de México.
    monkeypatch.setattr(classes, "_utc_now", lambda: datetime(2030, 7, 16, 2, 30))
    headers = auth_header(users["owner"])
    eventos = []
    for hora in ("20:00:00", "23:30:00"):
        respuesta = client.post(
            "/classes",
            headers=headers,
            json={**datos_clase, "postType": "event", "eventDate": f"2030-07-15T{hora}"},
        )
        assert respuesta.status_code == 201
        eventos.append(respuesta.get_json())

    listado = client.get("/classes?type=event")
    assert listado.status_code == 200
    assert listado.get_json() == [eventos[1], eventos[0]]


@pytest.mark.parametrize(
    ("price", "is_free", "expected_price", "free"),
    [(200, True, None, True), (0, False, 0, True), (None, False, None, False)],
    ids=["is-free", "precio-cero", "sin-precio"],
)
def test_guardar_y_calcular_gratuidad(
    client, users, auth_header, datos_clase, price, is_free, expected_price, free
):
    respuesta = client.post(
        "/classes",
        headers=auth_header(users["owner"]),
        json={**datos_clase, "price": price, "isFree": is_free},
    )

    assert respuesta.status_code == 201
    creada = respuesta.get_json()
    assert creada["price"] == expected_price
    assert creada["isFree"] is is_free
    assert creada["free"] is free
    assert creada["currency"] == ("MXN" if expected_price is not None else None)


def test_put_preserva_datos_omitidos_y_elimina_el_precio_al_cambiar_a_gratuito(
    client, users, auth_header, clase
):
    ruta = f"/classes/{clase.id}"
    headers = auth_header(users["owner"])

    respuesta = client.put(
        ruta,
        headers=headers,
        json={
            "postType": "event",
            "eventDate": "2030-01-02",
            "price": 89.5,
            "currency": "usd",
            "location": "Teatro",
            "address": "Calle Uno",
            "spotifyPlaylistUrl": "https://open.spotify.com/playlist/abc",
            "endTime": clase.startTime,
        },
    )
    assert respuesta.status_code == 200
    antes = client.get(ruta).get_json()
    assert antes["eventDate"] == "2030-01-02T06:00:00+00:00"
    assert antes["price"] == 89.5
    assert antes["currency"] == "USD"
    assert antes["startTime"] == antes["endTime"] == clase.startTime

    assert client.put(ruta, headers=headers, json={"isFree": True}).status_code == 200

    despues = client.get(ruta).get_json()
    assert despues == {**antes, "isFree": True, "price": None, "free": True}


@pytest.mark.parametrize("method", ["POST", "PUT"])
@pytest.mark.parametrize(
    ("cambios", "campo"),
    [
        pytest.param({"postType": "show"}, "postType", id="tipo-invalido"),
        pytest.param({"postType": "event"}, "eventDate", id="evento-sin-fecha"),
        pytest.param({"eventDate": "2030-02-30"}, "eventDate", id="fecha-inexistente"),
        pytest.param({"eventDate": "2030-01-02X12:30"}, "eventDate", id="fecha-no-iso"),
        pytest.param({"isFree": "true"}, "isFree", id="gratuidad-no-booleana"),
        pytest.param({"isFree": True, "price": -1}, "price", id="precio-negativo"),
        pytest.param({"price": "ABC"}, "price", id="precio-no-numerico"),
        pytest.param({"price": "NaN"}, "price", id="precio-no-finito"),
        pytest.param({"price": True}, "price", id="precio-booleano"),
        pytest.param({"price": 1.234}, "price", id="precio-mas-de-dos-decimales"),
        pytest.param({"price": 100_000_000}, "price", id="precio-fuera-de-rango"),
        pytest.param({"currency": "US1"}, "currency", id="moneda-invalida"),
        pytest.param({"location": "x" * 151}, "location", id="ubicacion-larga"),
        pytest.param({"instructorName": "x" * 121}, "instructorName", id="instructor-largo"),
        pytest.param({"instructorName": 12}, "instructorName", id="instructor-no-textual"),
        pytest.param({"address": 12}, "address", id="direccion-no-textual"),
        pytest.param({"startTime": "25:00"}, "startTime", id="horario-invalido"),
        pytest.param(
            {"spotifyPlaylistUrl": "http://open.spotify.com/playlist/x"},
            "spotifyPlaylistUrl",
            id="spotify-sin-https",
        ),
        pytest.param(
            {"spotifyPlaylistUrl": "https://open.spotify.com.example.invalid/playlist/x"},
            "spotifyPlaylistUrl",
            id="spotify-otro-host",
        ),
        pytest.param(
            {"spotifyPlaylistUrl": "https://open.spotify.com@example.invalid/playlist/x"},
            "spotifyPlaylistUrl",
            id="spotify-host-enganoso",
        ),
    ],
)
def test_post_y_put_comparten_validaciones(
    method, cambios, campo, client, clase, auth_header, users, datos_clase
):
    ruta = f"/classes/{clase.id}" if method == "PUT" else "/classes"
    datos = {"title": "No guardar"} if method == "PUT" else datos_clase
    respuesta = client.open(
        ruta, method=method, headers=auth_header(users["owner"]), json={**datos, **cambios}
    )

    assert respuesta.status_code == 400
    assert campo in respuesta.get_json()["error"]
    assert client.get(f"/classes/{clase.id}").get_json()["title"] == clase.name
    assert len(client.get("/classes").get_json()) == 1


def test_put_no_puede_quitar_fecha_a_evento_sin_cambiar_el_tipo(
    client, users, auth_header, clase
):
    ruta = f"/classes/{clase.id}"
    headers = auth_header(users["owner"])
    evento = {"postType": "event", "eventDate": "2030-01-02"}
    assert client.put(ruta, headers=headers, json=evento).status_code == 200

    assert client.put(ruta, headers=headers, json={"eventDate": None}).status_code == 400
    assert client.get(ruta).get_json()["eventDate"] == "2030-01-02T06:00:00+00:00"

    clase_normal = {"postType": "class", "eventDate": None}
    assert client.put(ruta, headers=headers, json=clase_normal).status_code == 200
    detalle = client.get(ruta).get_json()
    assert detalle["eventDate"] is None
    assert detalle["publishDate"] == "2026-01-15"
    assert detalle["date"] == "2026-01-14"
