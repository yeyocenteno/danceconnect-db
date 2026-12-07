# Reporte de defectos del backend

Los cuatro defectos siguen abiertos y se reproducen con la suite de Flask. Los comandos se ejecutan desde la raíz del repositorio, con SQLite en memoria, mocks y sockets bloqueados. Cada reproducción usa `--runxfail` para que el comportamiento actual aparezca como un fallo de pytest.

## DEF-001

**Fallo de red hacia Google clasificado como error interno.** Severidad propuesta **media**. Estado **abierto**. Caso **AUTH-06**.

- **Actual.** Un `ConnectionError` de `tokeninfo` hace que `POST /auth/google-login` devuelva `500`.
- **Esperado.** La API devuelve `502` o `503` para identificar que la dependencia externa falló.
- **Ubicación.** El bloque de captura devuelve `500` para cualquier excepción de la llamada. [routes/google_auth.py:22–34](../routes/google_auth.py#L22-L34)
- **Reproducción.** Configura el mock de `tokeninfo` para lanzar `ConnectionError`. Envía `POST /auth/google-login` con un `id_token` sintético y compara el estado de la respuesta.

```bash
python -m pytest --runxfail --tb=short tests/auth/test_google_login.py::test_login_google_con_falla_de_red_devuelve_502_o_503
```

## DEF-002

**La edición permite guardar un horario invertido.** Severidad propuesta **media**. Estado **abierto**. Caso **CLA-12**.

- **Actual.** El `PUT` guarda `endTime: "09:59"` para una clase con `startTime: "10:00"` y devuelve `200`.
- **Esperado.** La API devuelve `400` y conserva el horario anterior, de forma coherente con la validación del alta.
- **Ubicación.** El `PUT` asigna los campos y confirma la transacción sin revisar el rango. [routes/classes.py:211–225](../routes/classes.py#L211-L225) · [Validación del POST, routes/classes.py:128–132](../routes/classes.py#L128-L132)
- **Reproducción.** Carga una clase propia de `10:00` a `11:00`; envía `PUT /classes/{id}` con el JWT del dueño y `{"endTime": "09:59"}`. Compara el estado de la respuesta.

```bash
python -m pytest --runxfail --tb=short tests/classes/test_classes.py::test_editar_clase_propia_con_hora_final_anterior_devuelve_400
```

## DEF-003

**La configuración inicial acepta una disciplina en blanco.** Severidad propuesta **media**. Estado **abierto**. Caso **USR-06**.

- **Actual.** `favoriteStyles: ["  "]` satisface el mínimo de un elemento. Después de normalizarse se guarda sin disciplinas y la API devuelve `200`.
- **Esperado.** Una lista que queda vacía después de eliminar espacios se rechaza con `400`.
- **Ubicación.** Se valida el tamaño de la lista original y se limpian sus elementos al guardarla. [routes/usuarios.py:21–29](../routes/usuarios.py#L21-L29) · [routes/usuarios.py:296–332](../routes/usuarios.py#L296-L332)
- **Reproducción.** Autentica a un usuario de prueba y envía `PUT /usuarios/setup-initial` con un username libre y `{"favoriteStyles": ["  "]}` en el mismo cuerpo. Compara el estado de la respuesta.

```bash
python -m pytest --runxfail --tb=short tests/usuarios/test_usuarios.py::test_setup_inicial_con_disciplinas_en_blanco_devuelve_400
```

## DEF-004

**Las publicaciones del perfil público usan claves distintas de las que lee Android.** Severidad propuesta **media**. Estado **abierto**. Caso **USR-09**.

- **Actual.** Cada publicación de `GET /usuarios/{id}` trae `name` y `thumbnailUrl`. En Android, la cuadrícula lee `title` e `imageUrl`; esos valores faltan en el JSON de la publicación.
- **Esperado.** La respuesta incluye `title` e `imageUrl` con el título y la URL de imagen, como espera el cliente.
- **Ubicación.** Serialización de las publicaciones del perfil y consumo en Android. [routes/usuarios.py:218–225](../routes/usuarios.py#L218-L225) · [ProfileScreen.kt:453–465](https://github.com/yeyocenteno/DanceConnectApp/blob/470efcd/app/src/main/java/com/example/danceconnectapp/ui/screens/ProfileScreen.kt#L453-L465)
- **Reproducción.** Carga una clase con título e imagen para el usuario A. Consulta `GET /usuarios/{id-de-A}` con el JWT del usuario B. Inspecciona las claves del primer objeto de `posts`.

```bash
python -m pytest --runxfail --tb=short tests/usuarios/test_usuarios.py::test_publicaciones_del_perfil_publico_usan_campos_del_cliente_android
```

## Deuda técnica

| Advertencia | Evidencia e impacto técnico |
|---|---|
| `LegacyAPIWarning` de SQLAlchemy | Varias rutas usan `Model.query.get()`, una API heredada. SQLAlchemy 2.0 ofrece `Session.get()` como reemplazo. El aviso aparece en casos aprobados y en XFAIL y se contabiliza aparte. [routes/google_auth.py:59](../routes/google_auth.py#L59) · [routes/classes.py:47](../routes/classes.py#L47) · [routes/usuarios.py:41](../routes/usuarios.py#L41) |
| `DeprecationWarning` de Python | `datetime.datetime.utcnow()` está deprecado desde Python 3.12 y devuelve un valor sin zona horaria. Aparece en el alta de clases y también figura como valor por defecto del modelo. Cualquier sustitución debe conservar el contrato de fechas y ser compatible con la columna existente. [routes/classes.py:152](../routes/classes.py#L152) · [database.py:63](../database.py#L63) |
