#!/usr/bin/env bash
# Optional manual deployment of a release that already passed the restricted lab.
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/release-evidence.sh

context=${1:?Usage: deploy-release.sh kind-context release.json testing.json ingress-url}
record=${2:?Supply release.json from the hosted candidate run}
testing=${3:?Supply testing.json from the successful lab run}
url=${4:?Supply the loopback ingress URL}
[[ "$context" =~ ^kind-[a-z0-9-]+$ && "$url" =~ ^http://127\.0\.0\.1:[0-9]+$ ]] ||
  { echo "Require an explicit KinD context and a loopback ingress URL." >&2; exit 1; }
repo=${GITHUB_REPOSITORY:-$(gh repo view --json nameWithOwner --jq '.nameWithOwner')}
sha=$(jq -er '.source_sha' "$record")
verify_candidate "$record" "$sha" "$(jq -er '.run_id' "$record")" "$(jq -er '.run_attempt' "$record")"
verify_testing "$record" "$testing" "$sha" "$(jq -er '.test_run_id' "$testing")" "$(jq -er '.test_run_attempt' "$testing")"
backend=$(jq -er '.backend' "$record")
frontend=$(jq -er '.frontend' "$record")
source scripts/apply-release.sh
