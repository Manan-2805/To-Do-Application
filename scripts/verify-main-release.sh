#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/release-evidence.sh

repo=${GITHUB_REPOSITORY:?}
sha=${PR_HEAD_SHA:?}
if [[ "$PR_HEAD_REPO" != "$repo" || "$PR_HEAD_REF" != development ]]; then
  evidence_error "Main accepts release PRs from this repository's development branch."
  exit 1
fi
valid_source "$sha"
require_tip "$sha"
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
candidate_ids=$(latest_ids release-candidate.yml push "$sha")
read -r build_run build_attempt <<< "$candidate_ids"
test_ids=$(latest_ids local-release-test.yml workflow_run "$sha")
read -r test_run test_attempt <<< "$test_ids"
download_evidence "$build_run" "candidate-$build_attempt" "$scratch/build"
download_evidence "$test_run" "tested-$test_attempt" "$scratch/test"
verify_candidate "$scratch/build/release.json" "$sha" "$build_run" "$build_attempt"
verify_testing "$scratch/build/release.json" "$scratch/test/testing.json" "$sha" "$test_run" "$test_attempt"
require_current_attempt release-candidate.yml push "$sha" "$build_run" "$build_attempt"
require_current_attempt local-release-test.yml workflow_run "$sha" "$test_run" "$test_attempt"
require_tip "$sha"
jq -r '"Verified source: \(.candidate.source_sha)\nBackend: \(.candidate.backend)\nFrontend: \(.candidate.frontend)"' "$scratch/test/testing.json" |
  tee -a "${GITHUB_STEP_SUMMARY:-/dev/null}"
