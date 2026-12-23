# Jalankan di setiap terminal baru:  source activate.sh
LAB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$LAB_DIR/.venv/bin/activate"
export AIRFLOW_HOME="$LAB_DIR/.airflow"
export AIRFLOW__CORE__DAGS_FOLDER="$LAB_DIR/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
