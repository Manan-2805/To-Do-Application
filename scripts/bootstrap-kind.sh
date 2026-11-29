#!/usr/bin/env bash
# Bootstrap a named local cluster after its owner has provisioned the two secrets.
set -euo pipefail
cd "$(dirname "$0")/.."
context=${1:?Usage: bootstrap-kind.sh kind-context}
[[ "$context" =~ ^kind-[a-z0-9-]+$ ]] || { echo "Supply a KinD context." >&2; exit 1; }
k=(kubectl --context "$context")
"${k[@]}" apply -f k8s/namespace.yml
"${k[@]}" -n todosphere get secret todosphere-secrets todosphere-migration -o name
"${k[@]}" apply   -f k8s/configmap.yml -f k8s/postgres -f k8s/redis -f k8s/localstack   -f k8s/frontend/service.yml -f k8s/backend/service.yml   -f k8s/frontend/hpa.yml -f k8s/backend/hpa.yml
"${k[@]}" -n todosphere rollout status statefulset/postgres --timeout=180s
"${k[@]}" -n todosphere rollout status deployment/redis --timeout=180s
"${k[@]}" -n todosphere rollout status deployment/localstack --timeout=180s
