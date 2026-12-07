# Resultados de pruebas del backend

- Fecha de inicio (UTC) 2026-12-04T15:01:19+00:00
- Commit probado `3047f3d2044e38953cc15ebf718fc593bd5cca01`
- Árbol de trabajo al inicio limpio
- Entorno Ubuntu 24.04.5 LTS, Python 3.12.3, pytest 9.2.0
- SQLite en memoria, Google y Spotify simulados, sockets bloqueados
- Duración de la sesión según JUnit 2.07 s
- Casos recolectados 61
- Cobertura de líneas 58.40 %
- Código de salida de pytest `0`

| Resultado | Cantidad |
|---|---:|
| Aprobadas | 57 |
| Fallidas | 0 |
| XFAIL | 4 |
| XPASS | 0 |
| Omitidas | 0 |
| Errores de ejecución o de recolección | 0 |
| Advertencias | 72 |

## Advertencias

- `DeprecationWarning` · 1
- `LegacyAPIWarning` · 71

Consulta la [deuda técnica](REPORTE_DEFECTOS.md#deuda-técnica).

## Artefactos locales

- Salida de pytest y cobertura en terminal `artifacts/run-F6jYwPci/pytest.log`
- JUnit XML `artifacts/run-F6jYwPci/junit.xml`
- Cobertura HTML con alcance reducido `artifacts/run-F6jYwPci/coverage-html/index.html`
- Cobertura JSON `artifacts/run-F6jYwPci/coverage.json`

Consulta el [alcance de cobertura](ALCANCE_COBERTURA.md) para interpretar los porcentajes.

Reproduce la corrida con `bash scripts/run_tests.sh` desde la raíz del repositorio.
