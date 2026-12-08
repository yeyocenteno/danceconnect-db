# Esquema y migraciones de Eventos

La referencia [esquema_produccion_2026-12-07.sql](esquema_produccion_2026-12-07.sql) contiene las seis tablas de MySQL 8.4.13 y carece de filas y de `alembic_version`. El dump contiene `DROP TABLE`. Cárgalo únicamente en una base local desechable.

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
