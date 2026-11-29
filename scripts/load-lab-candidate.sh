#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/release-evidence.sh

destination=${1:?Supply evidence download directory}
repo=${GITHUB_REPOSITORY:?}
sha=${GITHUB_SHA:?}
[[ "$GITHUB_EVENT_NAME" == workflow_run && "$GITHUB_REF" == refs/heads/development ]]
fields=$(jq -er --arg repo "$repo" --arg sha "$sha" '
  .workflow_run | select(.head_repository.full_name == $repo and .head_branch == "development" and
    .head_sha == $sha and .event == "push" and .conclusion == "success" and
    (.path | split("@")[0]) == ".github/workflows/release-candidate.yml") |
  [.id, .run_attempt, .updated_at] | @tsv
' "${GITHUB_EVENT_PATH:?}")
read -r run attempt completed <<< "$fields"
# A delayed runner may be assigned an old job. Give up before touching the cluster.
age=$(( $(date -u +%s) - $(date -u -d "$completed" +%s) ))
(( age >= 0 && age <= 5400 )) || { evidence_error "Candidate is older than 90 minutes."; exit 1; }
require_tip "$sha"
require_current_attempt release-candidate.yml push "$sha" "$run" "$attempt"
mkdir -p "$destination"
download_evidence "$run" "candidate-$attempt" "$destination"
verify_candidate "$destination/release.json" "$sha" "$run" "$attempt"
