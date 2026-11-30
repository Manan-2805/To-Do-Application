#!/usr/bin/env bash
# Read-only report. Successful, unknown, untagged and mixed-tag digests are retained.
set -euo pipefail
source "$(dirname "$0")/release-evidence.sh"

repo=${1:?Supply the GitHub repository as OWNER/REPO}
context=${2:?Supply the dedicated kind test context to protect active and rollback digests}
[[ "$context" =~ ^kind-todosphere-ci(-[a-z0-9-]+)?$ ]]
k=(kubectl --context "$context" -n todosphere)
[[ $("${k[@]}" get configmap todosphere-release-lab -o jsonpath='{.data.purpose}') == isolated-test-only ]]
pinned=$("${k[@]}" get deployments,jobs -o json |
  jq -er '[.items[].spec.template.spec.containers[]?.image | select(contains("@")) | split("@")[1]]')
owner=${repo%/*}
owner_type=$(gh api "repos/$repo" --jq '.owner.type')
case "$owner_type" in
  Organization) package_scope="orgs/$owner" ;;
  User)
    [[ $(gh api user --jq '.login') == "$owner" ]]
    package_scope=user
    ;;
  *) exit 1 ;;
esac

cutoff=$(( $(date -u +%s) - 45 * 86400 ))
for component in backend frontend; do
  package=$(jq -nr --arg name "${repo#*/}/$component" '$name | ascii_downcase | @uri')
  gh api --paginate "$package_scope/packages/container/$package/versions?per_page=100" |
    jq -cr --argjson cutoff "$cutoff" --argjson pinned "$pinned" '
      .[] | select((.created_at | fromdateiso8601) < $cutoff and
        (.metadata.container.tags | length) > 0 and (.name as $digest | $pinned | index($digest) | not))
    ' |
    while IFS= read -r version; do
      tags=$(jq -r '.metadata.container.tags[]' <<< "$version")
      safe=true
      while IFS= read -r tag; do
        if [[ ! "$tag" =~ ^candidate-([a-f0-9]{40})-([0-9]+)-([0-9]+)$ ]]; then
          safe=false
          break
        fi
        sha=${BASH_REMATCH[1]}
        run=${BASH_REMATCH[2]}
        attempt=${BASH_REMATCH[3]}
        if ! gh api "repos/$repo/actions/runs/$run/attempts/$attempt" |
          jq -e --arg sha "$sha" --arg repo "$repo" '
            .head_sha == $sha and .head_repository.full_name == $repo and
            .head_branch == "development" and .event == "push" and
            (.path | split("@")[0]) == ".github/workflows/release-candidate.yml" and
            .status == "completed" and (.conclusion == "failure" or .conclusion == "cancelled")
          ' >/dev/null; then
          safe=false
          break
        fi
      done <<< "$tags"
      if [[ "$safe" == true ]]; then
        jq -r --arg component "$component" '[$component, .id, .name, (.metadata.container.tags | join(","))] | @tsv' <<< "$version"
      fi
    done
done
