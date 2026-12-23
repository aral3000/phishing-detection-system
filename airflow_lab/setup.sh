#!/usr/bin/env bash
# Pasang Airflow ke airflow_lab/.venv. Cukup sekali:  bash setup.sh
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

AIRFLOW_VERSION=3.4.1
PYTHON_VERSION=3.12
# File constraints mengunci semua dependensi ke versi yang sudah dites Airflow.
CONSTRAINTS="https://raw.githubusercontent.com/apache/airflow/constraints-${AIRFLOW_VERSION}/constraints-${PYTHON_VERSION}.txt"

python3 -m pip install --quiet uv
python3 -m uv venv --python "$PYTHON_VERSION" .venv
python3 -m uv pip install --python .venv/bin/python \
    "apache-airflow==${AIRFLOW_VERSION}" --constraint "$CONSTRAINTS"

source activate.sh
airflow db migrate
echo
echo "Selesai. Lanjutkan dengan:  source activate.sh"
