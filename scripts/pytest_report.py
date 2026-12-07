"""Write a Markdown record from pytest's collected results."""

import json
import os
import platform
import re
import subprocess
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import pytest


RUN_METADATA = pytest.StashKey[tuple[str, str, bool]]()
WARNING_CATEGORY = re.compile(r"\b(\w+Warning):")


def git_output(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def pytest_sessionstart(session):
    session.config.stash[RUN_METADATA] = (
        datetime.now(timezone.utc).isoformat(timespec="seconds"),
        git_output("rev-parse", "HEAD"),
        not git_output("status", "--porcelain"),
    )


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_sessionfinish(session):
    result = yield
    terminal = session.config.pluginmanager.get_plugin("terminalreporter")
    date, commit, clean = session.config.stash[RUN_METADATA]
    artifacts = Path(os.environ["DANCECONNECT_TEST_ARTIFACTS"])
    junit_path = artifacts / "junit.xml"
    coverage_path = artifacts / "coverage.json"
    duration = "No disponible"
    if junit_path.is_file():
        suite = ET.parse(junit_path).getroot().find("testsuite")
        if suite is not None and "time" in suite.attrib:
            duration = f"{float(suite.attrib['time']):.2f} s"

    coverage = "No disponible"
    if coverage_path.is_file():
        totals = json.loads(coverage_path.read_text(encoding="utf-8"))["totals"]
        coverage = f"{totals['percent_covered']:.2f} %"

    try:
        system = platform.freedesktop_os_release()["PRETTY_NAME"]
    except (OSError, KeyError):
        system = platform.system()

    stats = terminal.stats
    counts = [
        ("Aprobadas", "passed"),
        ("Fallidas", "failed"),
        ("XFAIL", "xfailed"),
        ("XPASS", "xpassed"),
        ("Omitidas", "skipped"),
        ("Errores de ejecución o de recolección", "error"),
        ("Advertencias", "warnings"),
    ]
    warning_categories = Counter()
    for warning in stats.get("warnings", []):
        match = WARNING_CATEGORY.search(warning.message)
        warning_categories[match[1] if match else "Otras"] += 1

    lines = [
        "# Resultados de pruebas del backend",
        "",
        f"- Fecha de inicio (UTC) {date}",
        f"- Commit probado `{commit}`",
        f"- Árbol de trabajo al inicio {'limpio' if clean else 'con cambios locales'}",
        f"- Entorno {system}, Python {platform.python_version()}, pytest {pytest.__version__}",
        "- SQLite en memoria, Google y Spotify simulados, sockets bloqueados",
        f"- Duración de la sesión según JUnit {duration}",
        f"- Casos recolectados {session.testscollected}",
        f"- Cobertura de líneas {coverage}",
        f"- Código de salida de pytest `{int(session.exitstatus)}`",
        "",
        "| Resultado | Cantidad |",
        "|---|---:|",
    ]
    lines.extend(f"| {label} | {len(stats.get(key, []))} |" for label, key in counts)
    if warning_categories:
        lines.extend(["", "## Advertencias", ""])
        lines.extend(
            f"- `{category}` · {count}"
            for category, count in sorted(warning_categories.items())
        )
        lines.extend(["", "Consulta la [deuda técnica](REPORTE_DEFECTOS.md#deuda-técnica)."])

    lines.extend([
        "",
        "## Artefactos locales",
        "",
        f"- Salida de pytest y cobertura en terminal `{artifacts / 'pytest.log'}`",
        f"- JUnit XML `{junit_path}`",
        f"- Cobertura HTML con alcance reducido `{artifacts / 'coverage-html' / 'index.html'}`",
        f"- Cobertura JSON `{coverage_path}`",
        "",
        "Consulta el [alcance de cobertura](ALCANCE_COBERTURA.md) para interpretar los porcentajes.",
        "",
        "Reproduce la corrida con `bash scripts/run_tests.sh` desde la raíz del repositorio.",
    ])
    Path("docs/RESULTADOS_PRUEBAS.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    return result
