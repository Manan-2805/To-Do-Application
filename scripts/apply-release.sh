#!/usr/bin/env bash
# Internal cluster operations. The public entry point verifies attestation first.
[[ "$sha" =~ ^[a-f0-9]{40}$ ]] || { echo "Require a full release SHA." >&2; exit 1; }
k=(kubectl --context "$context" -n todosphere)
route() {
  "${k[@]}" get ingress todosphere-ingress --ignore-not-found -o jsonpath='{.spec.rules[0].http.paths[0].backend.service.name}'
}
switch_to() {
  local color=$1
  if [[ -z $(route) ]]; then
    sed "s/todosphere-frontend-blue/todosphere-frontend-$color/" k8s/ingress/ingress.yml |
      "${k[@]}" create -f -
  else
    "${k[@]}" patch ingress todosphere-ingress --type=json -p \
      "[{\"op\":\"replace\",\"path\":\"/spec/rules/0/http/paths/0/backend/service/name\",\"value\":\"todosphere-frontend-$color\"}]"
  fi
}
wait_release() {
  local endpoint=$1 expected=$2 headers
  for ((tries=0; tries<30; tries++)); do
    if headers=$(curl -fsS --max-time 3 -D - -o "$scratch/readiness" "$endpoint/health/ready") &&
      grep -Fqix "X-TodoSphere-Frontend-Release: $expected" <<<"${headers//$'\r'/}" &&
      grep -Fqix "X-TodoSphere-Backend-Release: $expected" <<<"${headers//$'\r'/}" &&
      jq -e '.data | .postgres == "healthy" and .redis == "healthy" and .storage == "healthy"' \
        "$scratch/readiness" >/dev/null &&
      [[ $(curl -s --max-time 3 -w '%{http_code}' -o /dev/null "$endpoint/api/v1/auth/me") == 401 ]]; then
      return 0
    fi
    sleep 2
  done
  return 1
}
# Creating one named object is atomic. Recover a stale lock only after verifying that
# the original operator process is gone and reviewing the saved release journal.
"${k[@]}" create configmap todosphere-deploy-lock --from-literal=release="$sha"
scratch=$(mktemp -d)
forward_pid=
cleanup() {
  if [[ -n "$forward_pid" ]]; then
    kill "$forward_pid" 2>/dev/null || true
    wait "$forward_pid" 2>/dev/null || true
  fi
  rm -f -- "$scratch/forward" "$scratch/readiness"
  rmdir -- "$scratch"
  "${k[@]}" delete configmap todosphere-deploy-lock --ignore-not-found >/dev/null
}
trap cleanup EXIT

journal() {
  "${k[@]}" create configmap todosphere-release-journal \
    --from-literal=phase="$1" --from-literal=previous="$2" --from-literal=standby="$3" \
    --from-literal=previous_release="$4" \
    --from-literal=release="$sha" --from-literal=backend="$backend" --from-literal=frontend="$frontend" \
    --dry-run=client -o yaml | "${k[@]}" apply -f -
}
journal_data() {
  "${k[@]}" get configmap todosphere-release-journal --ignore-not-found -o "jsonpath={.data.$1}"
}

if [[ $(journal_data phase) == switching ]]; then
  prior=$(journal_data previous)
  prior_sha=$(journal_data previous_release)
  pending=$(journal_data standby)
  observed=$(route)
  if [[ -n "$prior" && ( "$observed" == "todosphere-frontend-$prior" || "$observed" == "todosphere-frontend-$pending" ) ]]; then
    switch_to "$prior"
    wait_release "$url" "$prior_sha"
  elif [[ -z "$prior" && "$observed" == "todosphere-frontend-$pending" ]]; then
    "${k[@]}" delete ingress todosphere-ingress
  elif [[ -n "$observed" || -n "$prior" ]]; then
    echo "Observed route differs from the saved journal. Review before proceeding." >&2
    exit 1
  fi
  journal rolled-back "$prior" "$pending" "$prior_sha"
fi

active_service=$(route)
active=${active_service#todosphere-frontend-}
[[ -z "$active_service" || "$active_service" == todosphere-frontend-blue || "$active_service" == todosphere-frontend-green ]] ||
  { echo "Unrecognized route. Review before deploying." >&2; exit 1; }
previous_sha=
if [[ -n "$active" ]]; then
  previous_sha=$("${k[@]}" get deploy "todosphere-frontend-$active" -o json |
    jq -er '.spec.template.spec.containers[0].env[] | select(.name == "RELEASE_ID") | .value')
  wait_release "$url" "$previous_sha" ||
    { echo "Active release could not be verified." >&2; exit 1; }
fi
[[ "$previous_sha" != "$sha" ]] || { echo "This release is already active."; exit 0; }
standby=blue
[[ "$active" != blue ]] || standby=green

job="todosphere-migrate-$sha"
if ! "${k[@]}" get job "$job" >/dev/null 2>&1; then
  kubectl create --dry-run=client -f k8s/backend/migration-job.yml -o json |
    jq --arg name "$job" --arg image "$backend" \
      '.metadata.name = $name | .spec.template.spec.containers[0].image = $image' |
    "${k[@]}" create -f -
fi
existing_migration_image=$("${k[@]}" get job "$job" -o jsonpath='{.spec.template.spec.containers[0].image}')
[[ "$existing_migration_image" == "$backend" ]] || { echo "Release migration image mismatch" >&2; exit 1; }
"${k[@]}" wait --for=condition=complete --timeout=190s "job/$job"

for component in backend frontend; do
  image=$backend
  [[ "$component" != frontend ]] || image=$frontend
  kubectl set image --local -f "k8s/$component/deployment-$standby.yml" "$component=$image" -o yaml |
    kubectl set env --local -f - "RELEASE_ID=$sha" -o yaml | "${k[@]}" apply -f -
  "${k[@]}" rollout status "deployment/todosphere-$component-$standby" --timeout=180s
  actual=$("${k[@]}" get deploy "todosphere-$component-$standby" -o jsonpath='{.spec.template.spec.containers[0].image}')
  [[ "$actual" == "$image" ]] || { echo "Standby image mismatch" >&2; exit 1; }
done
"${k[@]}" port-forward "service/todosphere-frontend-$standby" :8080 >"$scratch/forward" 2>&1 &
forward_pid=$!
for ((tries=0; tries<20; tries++)); do
  standby_port=$(sed -nE 's/^Forwarding from 127\.0\.0\.1:([0-9]+).*/\1/p' "$scratch/forward" | head -n1)
  [[ -z "$standby_port" ]] || break
  sleep 0.5
done
if [[ -z "$standby_port" ]] || ! wait_release "http://127.0.0.1:$standby_port" "$sha"; then
  echo "Standby release could not be verified. Routing is unchanged." >&2
  exit 1
fi
[[ $(route) == "$active_service" ]] || { echo "Routing changed during standby verification" >&2; exit 1; }
journal switching "$active" "$standby" "$previous_sha"
if switch_to "$standby" && wait_release "$url" "$sha"; then
  journal active "$active" "$standby" "$previous_sha"
  echo "Verified release $sha is active on $standby."
  exit 0
fi

if [[ -n "$active" ]]; then
  switch_to "$active"
  wait_release "$url" "$previous_sha"
else
  "${k[@]}" delete ingress todosphere-ingress --ignore-not-found
fi
journal rolled-back "$active" "$standby" "$previous_sha"
echo "Post-switch checks failed. Restored previous routing." >&2
exit 1
