#!/usr/bin/env bash
# Create MLflow MySQL database on the cluster (separate from dataengineering_db).
# Run on the server: bash ensure_mlflow_mysql_db.sh
# Override: MLFLOW_MYSQL_DATABASE=mlflow_tracking bash ensure_mlflow_mysql_db.sh

set -euo pipefail

NS="${K8S_NAMESPACE:-datakru-prod}"
DB="${MLFLOW_MYSQL_DATABASE:-mlflow}"

export KUBECONFIG="${KUBECONFIG:-/etc/rancher/k3s/k3s.yaml}"

echo "Creating database '${DB}' in namespace ${NS} (using mysql-0 + pod env)..."

kubectl -n "${NS}" exec mysql-0 -- bash -c "
mysql -u root -p\"\$MYSQL_ROOT_PASSWORD\" -e \"
  CREATE DATABASE IF NOT EXISTS \\\`${DB}\\\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
  GRANT ALL PRIVILEGES ON \\\`${DB}\\\`.* TO \\\"\$MYSQL_USER\\\"@\\\"%\\\";
  FLUSH PRIVILEGES;
  SHOW DATABASES LIKE '${DB}';
\"
"

echo "Done. Set ml-platform-config MLFLOW_MYSQL_DATABASE=${DB} and re-apply mlflow.yaml if you changed the name."
