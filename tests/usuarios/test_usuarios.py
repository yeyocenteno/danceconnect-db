import pytest


@pytest.fixture
def sesion(users, auth_header):
    return auth_header(users["owner"])


@pytest.fixture
def perfil_ajeno(users):
    return f"/usuarios/{users['other'].id}"


def test_obtener_mi_perfil_devuelve_al_usuario_del_jwt(client, users, sesion):
    respuesta = client.get("/usuarios/me", headers=sesion)

    assert respuesta.status_code == 200
    perfil = respuesta.get_json()
    assert perfil["id"] == users["owner"].id
    assert perfil["email"] == users["owner"].email
    assert perfil["username"] == users["owner"].username
    assert perfil["favorite_class_ids"] == []


def test_actualizar_mi_perfil_persiste_nombre_biografia_y_foto(client, sesion):
    cambios = {
        "name": "Instructora de baile",
        "bio": "Clases de ritmos latinos.",
        "picture": "https://images.example.invalid/perfil.png",
    }

    respuesta = client.put("/usuarios/me", json=cambios, headers=sesion)

    assert respuesta.status_code == 200
    perfil = client.get("/usuarios/me", headers=sesion).get_json()
    assert perfil["name"] == cambios["name"]
    assert perfil["bio"] == cambios["bio"]
    assert perfil["profileImageUrl"] == cambios["picture"]


def test_setup_inicial_guarda_username_y_disciplinas(client, sesion):
    datos = {"username": "salsa_profesora", "favoriteStyles": ["Salsa", "Bachata"]}

    respuesta = client.put("/usuarios/setup-initial", json=datos, headers=sesion)

    assert respuesta.status_code == 200
    perfil = client.get("/usuarios/me", headers=sesion).get_json()
    assert perfil["username"] == datos["username"]
    assert perfil["favoriteStyles"] == datos["favoriteStyles"]


@pytest.mark.parametrize(
    "disciplinas", [[], ["Salsa", "Bachata", "Tango"]], ids=["ninguna", "mas-de-dos"]
)
def test_setup_inicial_fuera_del_limite_de_disciplinas_devuelve_400(
    client, sesion, disciplinas
):
    respuesta = client.put(
        "/usuarios/setup-initial",
        json={"username": "salsa_profesora", "favoriteStyles": disciplinas},
        headers=sesion,
    )

    assert respuesta.status_code == 400


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="routes/usuarios.py:305-331 valida la longitud antes de quitar los blancos",
)
def test_setup_inicial_con_disciplinas_en_blanco_devuelve_400(client, sesion):
    respuesta = client.put(
        "/usuarios/setup-initial",
        json={"username": "salsa_profesora", "favoriteStyles": ["  "]},
        headers=sesion,
    )

    assert respuesta.status_code == 400


def test_buscar_usuarios_filtra_por_username_sin_distinguir_mayusculas(
    client, users, sesion
):
    respuesta = client.get(
        "/usuarios/search", query_string={"query": "OwNeR"}, headers=sesion
    )

    assert respuesta.status_code == 200
    resultado, = respuesta.get_json()
    assert resultado["id"] == users["owner"].id
    assert resultado["username"] == users["owner"].username
    assert "profile_image_url" in resultado


def test_perfil_publico_devuelve_identidad_y_publicaciones_sin_email(
    client, users, sesion, perfil_ajeno, guardar_clase
):
    clase = guardar_clase(users["other"])

    respuesta = client.get(perfil_ajeno, headers=sesion)

    assert respuesta.status_code == 200
    perfil = respuesta.get_json()
    assert perfil["id"] == users["other"].id
    assert perfil["username"] == users["other"].username
    assert perfil["isOwnProfile"] is False
    assert perfil["isFollowing"] is False
    assert "email" not in perfil
    assert perfil["postCount"] == 1
    assert [publicacion["id"] for publicacion in perfil["posts"]] == [clase.id]


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="routes/usuarios.py:218-225 devuelve name y thumbnailUrl; Android usa title e imageUrl",
)
def test_publicaciones_del_perfil_publico_usan_campos_del_cliente_android(
    client, users, sesion, perfil_ajeno, guardar_clase
):
    clase = guardar_clase(users["other"])

    respuesta = client.get(perfil_ajeno, headers=sesion)
    assert respuesta.status_code == 200
    publicacion, = respuesta.get_json()["posts"]

    assert (publicacion.get("title"), publicacion.get("imageUrl")) == (
        clase.name,
        clase.thumbnailUrl,
    )


@pytest.mark.parametrize("veces", [1, 2], ids=["primera-vez", "repetido"])
def test_seguir_a_otro_usuario_deja_un_solo_vinculo(client, sesion, perfil_ajeno, veces):
    for _ in range(veces):
        respuesta = client.post(f"{perfil_ajeno}/follow", headers=sesion)
        assert respuesta.status_code == 200

    perfil = client.get(perfil_ajeno, headers=sesion).get_json()
    assert perfil["isFollowing"] is True
    assert perfil["followerCount"] == 1


@pytest.mark.parametrize("veces", [1, 2], ids=["primera-vez", "repetido"])
def test_dejar_de_seguir_a_otro_usuario_elimina_el_vinculo(
    client, sesion, perfil_ajeno, veces
):
    ruta = f"{perfil_ajeno}/follow"
    assert client.post(ruta, headers=sesion).status_code == 200

    for _ in range(veces):
        respuesta = client.delete(ruta, headers=sesion)
        assert respuesta.status_code == 200

    perfil = client.get(perfil_ajeno, headers=sesion).get_json()
    assert perfil["isFollowing"] is False
    assert perfil["followerCount"] == 0


def test_seguirse_a_si_mismo_devuelve_400(client, users, sesion):
    respuesta = client.post(f"/usuarios/{users['owner'].id}/follow", headers=sesion)

    assert respuesta.status_code == 400
    assert client.get("/usuarios/me", headers=sesion).get_json()["followingCount"] == 0


def test_dejar_de_seguirse_a_si_mismo_es_idempotente(client, users, sesion):
    respuesta = client.delete(f"/usuarios/{users['owner'].id}/follow", headers=sesion)

    assert respuesta.status_code == 200
    assert client.get("/usuarios/me", headers=sesion).get_json()["followingCount"] == 0


@pytest.mark.parametrize("veces", [1, 2], ids=["primera-vez", "repetido"])
def test_agregar_favorito_guarda_la_clase_una_sola_vez(
    client, users, sesion, guardar_clase, veces
):
    clase = guardar_clase(users["other"])

    for _ in range(veces):
        respuesta = client.post(
            "/usuarios/me/favorites", json={"class_id": clase.id}, headers=sesion
        )
        assert respuesta.status_code == 200

    perfil = client.get("/usuarios/me", headers=sesion).get_json()
    assert perfil["favorite_class_ids"] == [clase.id]
    detalle = client.get(f"/classes/{clase.id}").get_json()
    assert detalle["totalFavorites"] == 1


def test_quitar_favorito_elimina_la_clase_del_perfil(client, users, sesion, guardar_clase):
    clase = guardar_clase(users["other"])
    ruta = "/usuarios/me/favorites"
    assert client.post(ruta, json={"class_id": clase.id}, headers=sesion).status_code == 200

    respuesta = client.delete(ruta, query_string={"class_id": clase.id}, headers=sesion)

    assert respuesta.status_code == 200
    perfil = client.get("/usuarios/me", headers=sesion).get_json()
    assert perfil["favorite_class_ids"] == []
    detalle = client.get(f"/classes/{clase.id}").get_json()
    assert detalle["totalFavorites"] == 0


@pytest.mark.parametrize("metodo", ["POST", "DELETE"], ids=["agregar", "quitar"])
def test_favoritos_sin_class_id_devuelve_400(client, sesion, metodo):
    respuesta = client.open("/usuarios/me/favorites", method=metodo, headers=sesion)

    assert respuesta.status_code == 400
    assert respuesta.get_json()["error"] == "Falta el ID de la clase (class_id)"
