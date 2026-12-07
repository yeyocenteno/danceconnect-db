# Alcance de la cobertura

## Reproducir en Ubuntu

Desde la raíz del repositorio, con Git, Python 3.12 y su módulo `venv` instalados:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
bash scripts/run_tests.sh
```

Cada corrida crea un subdirectorio nuevo en `artifacts/` y actualiza `docs/RESULTADOS_PRUEBAS.md`. El script devuelve un estado distinto de cero si pytest o la generación del HTML falla. La documentación conserva el commit probado. El archivo con la evidencia puede quedar en un commit posterior a ese commit.

## Qué se mide

La cifra global de terminal y JSON mide líneas del backend versionado. Incluye módulos activos, utilidades heredadas, scripts operativos y migraciones. Excluye `tests/`, los archivos de prueba de la raíz, los scripts de reporte, los artefactos y los entornos virtuales. El alcance está en [.coveragerc](../.coveragerc). El 77 % comunicado para T3 es una referencia de otra corrida y su alcance de medición no forma parte de esta evidencia.

Coverage HTML incorpora el texto del código fuente. Su alcance omite `cargar_datos.py`, `config.py`, `shared.py` y `utils.py` para evitar copiar valores sensibles versionados al artefacto. El porcentaje global de esta entrega se toma del informe de terminal y JSON, que sí incluyen las líneas de esos archivos.

## Módulos con 0 % de líneas ejecutadas

| Archivo | ¿Forma parte de la aplicación activa? | Evidencia |
|---|---|---|
| `auth.py` | Fuera del flujo activo | Contiene un decorador heredado. El login activo usa el blueprint `google` y las rutas protegidas usan Flask-JWT-Extended. [auth.py:13](../auth.py#L13) · [app.py:44–53](../app.py#L44-L53) |
| `helpers/auth_helpers.py` | Fuera del flujo activo | Es otro helper heredado de autenticación. Importa `models`, módulo ausente del árbol revisado. [helpers/auth_helpers.py:6–8](../helpers/auth_helpers.py#L6-L8) |
| `routes/events.py` | Fuera del flujo activo | El blueprint histórico de eventos queda fuera de los registros de Flask y referencia el modelo `Evento`. [routes/events.py:4–8](../routes/events.py#L4-L8) · [app.py:44–53](../app.py#L44-L53) |
| `cargar_datos.py` | Operación manual | Es un importador de datos para MySQL. Abrirlo como script inicializa una conexión y carga los CSV. [cargar_datos.py:5–25](../cargar_datos.py#L5-L25) |
| `migrations/env.py` | Operación de migración | Es el punto de entrada de Alembic para migraciones. La suite utiliza el esquema creado en SQLite en memoria. [migrations/env.py](../migrations/env.py) · [tests/conftest.py:19–21](../tests/conftest.py#L19-L21) |
| `migrations/versions/e7b267515166_add_description_to_clase.py` | Operación de migración | Es una revisión de Alembic que el arranque de Flask y la suite no ejecutan. [Revisión e7b267515166:13–29](../migrations/versions/e7b267515166_add_description_to_clase.py#L13-L29) · [app.py:55–57](../app.py#L55-L57) |

`routes/__init__.py` contiene cero líneas ejecutables. `test_conexion.py` y `test_env.py` quedan fuera de la métrica y de la recolección configurada. La cobertura de SQLite describe el comportamiento ejercitado por esta suite, sin validar migraciones, particularidades de MySQL ni las integraciones externas reales.
