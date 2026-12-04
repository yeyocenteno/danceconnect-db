#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
python_bin="${PYTHON:-python3}"
mkdir -p artifacts
export DANCECONNECT_TEST_ARTIFACTS
DANCECONNECT_TEST_ARTIFACTS="$(mktemp -d artifacts/run-XXXXXXXX)"
export COVERAGE_FILE="$DANCECONNECT_TEST_ARTIFACTS/.coverage"
unset PYTEST_ADDOPTS

printf 'Artefactos de la corrida en %s\n' "$DANCECONNECT_TEST_ARTIFACTS"
pytest_status=0
"$python_bin" -m pytest -v -rx --color=no --tb=short --disable-socket \
    -p scripts.pytest_report \
    --junitxml="$DANCECONNECT_TEST_ARTIFACTS/junit.xml" \
    --cov --cov-config=.coveragerc --cov-report=term-missing \
    --cov-report="json:$DANCECONNECT_TEST_ARTIFACTS/coverage.json" \
    2>&1 | tee "$DANCECONNECT_TEST_ARTIFACTS/pytest.log" || pytest_status=$?

html_status=0
if [[ -f "$COVERAGE_FILE" ]]; then
    # The HTML report embeds source lines. Keep credential literals out of it.
    "$python_bin" -m coverage html --rcfile=.coveragerc \
        --omit=config.py,cargar_datos.py,shared.py,utils.py \
        --directory="$DANCECONNECT_TEST_ARTIFACTS/coverage-html" \
        2>&1 | tee -a "$DANCECONNECT_TEST_ARTIFACTS/pytest.log" || html_status=$?
fi

if (( pytest_status != 0 )); then
    exit "$pytest_status"
fi
exit "$html_status"
