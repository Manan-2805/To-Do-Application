#!/usr/bin/env bash
# Called only on a fresh GitHub-hosted VM. No workstation cluster is used.
set -euo pipefail
umask 077

[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted &&
   "${RUNNER_OS:-}" == Linux && "${RUNNER_ARCH:-}" == X64 ]] ||
   { echo "Use the hosted Linux x64 release workflow to provision the lab." >&2; exit 1; }

scratch=$(mktemp -d "${RUNNER_TEMP:?}/todosphere-lab.XXXXXXXX")
mkdir -p "$scratch/bin" "$scratch/backups" "$scratch/registry"
export KUBECONFIG="$scratch/kubeconfig"
export PATH="$scratch/bin:$PATH"
context=kind-todosphere-ci
k=(kubectl --context "$context")
ns=("${k[@]}" -n todosphere)
trap 'rm -rf -- "$scratch/registry"' EXIT

download() {
  local url=$1 destination=$2 checksum=$3
  curl -fLsS --retry 3 -o "$destination" "$url"
  printf '%s  %s\n' "$checksum" "$destination" | sha256sum -c
}

download https://github.com/kubernetes-sigs/kind/releases/download/v0.33.0/kind-linux-amd64 \
  "$scratch/bin/kind" aee6151561422756b764a4ae28e7f44cda5af5a9eead3cc9985112b1de8d8e0d
download https://dl.k8s.io/release/v1.37.0/bin/linux/amd64/kubectl \
  "$scratch/bin/kubectl" 6129359f4e1f3848a5572ccb0b26cf28b8ca08cef38c95a765b2f64a2c961a2f
download https://get.helm.sh/helm-v3.20.0-linux-amd64.tar.gz \
  "$scratch/helm.tar.gz" dbb4c8fc8e19d159d1a63dda8db655f9ffa4aac1b9a6b188b34a40957119b286
tar -xzf "$scratch/helm.tar.gz" -C "$scratch/bin" --strip-components=1 linux-amd64/helm
chmod 755 "$scratch/bin/"{kind,kubectl,helm}

kind create cluster --name todosphere-ci --config k8s/kind-config.yml --wait 120s
helm --kube-context "$context" install traefik traefik \
  --repo https://traefik.github.io/charts --version 43.0.0 \
  -f k8s/ingress/traefik-values.yml -n kube-system --wait --timeout 120s
"${k[@]}" apply -f https://github.com/kubernetes-sigs/metrics-server/releases/download/v0.8.1/components.yaml
"${k[@]}" -n kube-system patch deployment metrics-server --type=json \
  -p '[{"op":"add","path":"/spec/template/spec/containers/0/args/-","value":"--kubelet-insecure-tls"}]'

"${k[@]}" apply -f k8s/namespace.yml
postgres_password=$(openssl rand -hex 24)
application_password=$(openssl rand -hex 24)
"${ns[@]}" create secret generic todosphere-secrets \
  --from-literal="DB_PASSWORD=$postgres_password" \
  --from-literal="DATABASE_URL=postgresql+asyncpg://lab_application:$application_password@postgres:5432/todosphere" \
  --from-literal="JWT_ACCESS_SECRET=$(openssl rand -hex 32)" \
  --from-literal="JWT_REFRESH_SECRET=$(openssl rand -hex 32)" \
  --from-literal=S3_ACCESS_KEY=test --from-literal=S3_SECRET_KEY=test
"${ns[@]}" create secret generic todosphere-migration \
  --from-literal="DATABASE_URL=postgresql+asyncpg://postgres:$postgres_password@postgres:5432/todosphere"

# Allow the ephemeral node to pull private packages using the job's packages:read token.
printf '%s' "${GH_TOKEN:?}" | docker --config "$scratch/registry" login ghcr.io \
  --username "${GITHUB_ACTOR:?}" --password-stdin
"${ns[@]}" create secret generic todosphere-registry --type=kubernetes.io/dockerconfigjson \
  --from-file=".dockerconfigjson=$scratch/registry/config.json"
"${ns[@]}" patch serviceaccount default --type=merge \
  -p '{"imagePullSecrets":[{"name":"todosphere-registry"}]}'

bash scripts/bootstrap-kind.sh "$context"
"${ns[@]}" exec -i statefulset/postgres -- psql -U postgres -d todosphere -v ON_ERROR_STOP=1 <<SQL
CREATE ROLE lab_application LOGIN PASSWORD '$application_password';
GRANT CONNECT ON DATABASE todosphere TO lab_application;
GRANT USAGE ON SCHEMA public TO lab_application;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO lab_application;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO lab_application;
SQL
"${ns[@]}" create configmap todosphere-release-lab --from-literal=purpose=isolated-test-only
"${k[@]}" wait --for=condition=Available --timeout=150s apiservice/v1beta1.metrics.k8s.io

printf '%s\n' "$scratch/bin" >> "$GITHUB_PATH"
printf 'KUBECONFIG=%s\nTODOSPHERE_LAB_BACKUP_DIR=%s\n' "$KUBECONFIG" "$scratch/backups" >> "$GITHUB_ENV"
