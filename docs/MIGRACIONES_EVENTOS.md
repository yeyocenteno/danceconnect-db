# Esquema y migraciones de Eventos

La referencia [esquema_produccion_2026-12-07.sql](esquema_produccion_2026-12-07.sql) contiene las seis tablas de MySQL 8.4.13 y carece de filas y de `alembic_version`. El dump contiene `DROP TABLE`. Cárgalo únicamente en una base local desechable.

## Etapas de integración

`feature/migraciones-solo` incorpora las revisiones de Alembic y conserva el ORM anterior y `db.create_all()` al arrancar. La verificación de MySQL documentada abajo se hizo con los cambios de arranque y modelos de la segunda etapa, en `feature/migraciones-eventos` (`aa7ba23`). Usa ese código para probar el baseline en una base vacía y comparar el ORM con `flask db check`. En esta primera etapa, Flask crea las tablas antes de que Alembic pueda aplicar el baseline y el ORM sigue describiendo el esquema anterior.

## Comparación con el ORM anterior a B1

| Área | Coincidencias y diferencias |
|---|---|
| `usuarios` | Las columnas, longitudes y nulabilidad coinciden, incluida `favorite_styles VARCHAR(255)`. El dump nombra las claves únicas `email` y `username`. El ORM anterior declaraba la unicidad de ambas sin nombrarla. El valor `student` es un default Python para `role` y el DDL permite `NULL` sin valor de servidor. |
| `clases` | Coinciden columnas, tipos y nulabilidad. Incluye `discipline`, `subdiscipline`, `startTime` y `endTime` en ambos. El dump tiene un índice `publisherId` y la FK `clases_ibfk_1` con nombre explícito. `publishDate` tiene un default Python en el ORM y carece de default de servidor. Las columnas de Eventos y su índice aún no existían. |
| `favoritos` y `seguidores` | Ambos admiten nulos en las dos columnas `VARCHAR(100)` y carecen de PK y de unicidad en el par. El dump declara los índices individuales y las FK con nombres explícitos. El ORM anterior solo declaraba las FK. |
| `vista_clase_feed` y `vista_clase_detalle` | MySQL las reporta como tablas físicas. Los modelos anteriores ya las mapeaban como tablas y coinciden en columnas y tipos, incluidos los IDs `VARCHAR(36)`. El índice y el nombre de la FK de `vista_clase_feed.publisherId` están explícitos en el dump. El esquema carece de vistas SQL. |
| Opciones físicas | El dump fija `InnoDB`, `utf8mb4` y `utf8mb4_0900_ai_ci` en las seis tablas. El ORM anterior heredaba los defaults de MySQL. |

## Baseline

`20261207_01_baseline` reemplaza la revisión previa `e7b267515166`, que intentaba eliminar `eventos` al empezar y no reproducía un esquema completo. La referencia indicada para este trabajo nunca fue versionada por Alembic. Una base que ya tenga otra revisión requiere conciliación aparte.

En una base vacía se ejecuta `flask --app app db upgrade 20261207_01_baseline`. En una base existente que coincida con la referencia, se registra con `flask --app app db stamp 20261207_01_baseline`. El comando `stamp` crea y actualiza el registro de Alembic. Las tablas de la aplicación se conservan.

## Limpieza opcional de las tablas de clases

La revisión `20261207_03_opcional` está en `migrations/optional/`, fuera de las revisiones activas. Incluso un `flask db upgrade` sin argumentos conserva ambas tablas. Tras confirmar que están vacías en producción y autorizar la limpieza, se podrá activar la revisión moviéndola a `migrations/versions/`. Su padre es la revisión de integridad `20261207_04_integridad`. La propia revisión vuelve a comprobar ambas tablas antes de borrarlas.

## Cadena activa e integridad

`20261207_01_baseline → 20261207_02_eventos → 20261207_04_integridad`.

- Eventos agrega las ocho columnas y el índice `ix_clases_post_type_event_date` sin actualizar filas con DML. Los registros existentes y los clientes que omitan ambos campos reciben `postType = 'class'` e `isFree = false`.
- Integridad exige pausar las escrituras en favoritos y seguidores mientras se deduplican y se aplican las PK. MySQL hace commits implícitos para el DDL. La revisión comprueba las dos tablas antes de modificar alguna. Si hay vínculos con un extremo `NULL`, se detiene para que se decida cómo resolverlos. Los registros duplicados válidos se reducen a un solo registro por par.
- El downgrade a baseline revierte columnas, índice, PK y nulabilidad. Los valores de las columnas de Eventos y las copias duplicadas eliminadas se pierden. El downgrade del propio baseline a `base` elimina sus seis tablas y es adecuado solo para una base desechable.

El ORM nuevo consulta las columnas de Eventos. Coordina las migraciones activas antes de poner ese código en servicio.

## Prueba local con Docker Compose en Ubuntu

Prepara el entorno desde la raíz del repositorio con Python 3.12 y `venv`.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

Ejecuta la verificación en Bash con ese entorno activo y Docker Compose. Usa un proyecto y un volumen nuevos y el puerto local 33307. Si ya está ocupado, cambia `MYSQL_PORT` antes de correr el bloque.

```bash
(
set -euo pipefail
dir_b1="$(mktemp -d)"
proyecto_b1="danceconnect-b1-$(date +%s)-$$"
printf 'services:\n  mysql:\n    image: mysql:8.4\n' > "$dir_b1/mysql84.yml"

export MYSQL_DATABASE=danceconnect_b1 MYSQL_USER=danceconnect_b1 MYSQL_PORT=33307
export MYSQL_PASSWORD="$(python -c 'import secrets; print(secrets.token_hex(20))')"
export MYSQL_ROOT_PASSWORD="$(python -c 'import secrets; print(secrets.token_hex(20))')"
export JWT_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export PYTHON_DOTENV_DISABLED=1
export DATABASE_URL="mysql+pymysql://${MYSQL_USER}:${MYSQL_PASSWORD}@127.0.0.1:${MYSQL_PORT}/${MYSQL_DATABASE}"

dc_b1() {
    docker compose --env-file /dev/null -p "$proyecto_b1" \
        -f docker-compose.yml -f "$dir_b1/mysql84.yml" "$@"
}
mysql_b1() {
    dc_b1 exec -T mysql sh -c 'export MYSQL_PWD="$MYSQL_ROOT_PASSWORD"; exec mysql --default-character-set=utf8mb4 -uroot "$@"' sh "$@"
}
ddl_b1() {
    dc_b1 exec -T mysql sh -c 'export MYSQL_PWD="$MYSQL_ROOT_PASSWORD"; exec mysqldump -uroot --no-data --no-tablespaces --skip-dump-date --ignore-table="$MYSQL_DATABASE.alembic_version" "$MYSQL_DATABASE"'
}
trap 'dc_b1 down --volumes; rm -r -- "$dir_b1"' EXIT

dc_b1 up -d mysql
for intento in {1..60}; do
    if mysql_b1 --protocol=TCP -h127.0.0.1 -Nse 'SELECT 1' >/dev/null 2>&1; then
        break
    fi
    sleep 1
done
mysql_b1 --protocol=TCP -h127.0.0.1 -Nse 'SELECT VERSION()'
mysql_b1 "$MYSQL_DATABASE" < docs/esquema_produccion_2026-12-07.sql
ddl_b1 > "$dir_b1/antes.sql"

mysql_b1 "$MYSQL_DATABASE" <<'SQL'
INSERT INTO usuarios (id, email)
VALUES ('owner', 'owner@example.invalid'), ('member', 'member@example.invalid');
INSERT INTO clases (id, publisherId, name) VALUES ('clase', 'owner', 'Clase anterior');
INSERT INTO favoritos (usuario_id, clase_id) VALUES ('member', 'clase'), ('member', 'clase');
INSERT INTO seguidores (follower_id, followed_id) VALUES ('member', 'owner'), ('member', 'owner');
SQL

python -m flask --app app db stamp 20261207_01_baseline
python -m flask --app app db upgrade
python -m flask --app app db current
python -m flask --app app db check
mysql_b1 "$MYSQL_DATABASE" -e "
    SELECT id, postType, isFree FROM clases;
    SELECT COUNT(*) AS favoritos FROM favoritos;
    SELECT COUNT(*) AS seguidores FROM seguidores;
    SHOW FULL TABLES LIKE 'vista_clase_%';
"

python -m flask --app app db downgrade 20261207_01_baseline
ddl_b1 > "$dir_b1/despues.sql"
diff -u "$dir_b1/antes.sql" "$dir_b1/despues.sql"

)
```

Tras el upgrade, `current` debe indicar `20261207_04_integridad`. Se espera la clase con `class` y `0`, un vínculo en cada asociación y las dos tablas `vista_clase_*` como `BASE TABLE`. Tras el downgrade, `diff` debe quedar vacío.

## Verificación realizada

En MySQL 8.4.13, el baseline aplicado a una base vacía produjo las mismas seis definiciones `SHOW CREATE TABLE` que el dump. El bloque de Docker Compose completó el ciclo de carga, stamp, upgrade y downgrade con el diff final vacío. `flask db check` no detectó operaciones pendientes. En una base de prueba aparte, un vínculo con `NULL` canceló la revisión de integridad antes de que se deduplicara la otra tabla.
