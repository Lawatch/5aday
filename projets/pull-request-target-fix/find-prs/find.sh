#!/usr/bin/env bash
# workflow_run.pull_requests is empty for forks, so ask the API which open pull requests have this exact commit as head.
# One branch can have several pull requests (main and a release branch): all of them are returned.
set -euo pipefail
numbers=
if [[ -n $HEAD_OWNER && -n $HEAD_BRANCH && -n $HEAD_SHA ]]; then
  numbers=$(gh api --paginate -X GET "repos/$GITHUB_REPOSITORY/pulls" -f state=open -f per_page=100 \
    -f head="$HEAD_OWNER:$HEAD_BRANCH" --jq '.[] | select(.head.sha == env.HEAD_SHA) | .number')
fi
[[ $numbers =~ ^[0-9$'\n']*$ ]] || { echo "::error::Unexpected answer from the GitHub API"; exit 1; }
{ echo "numbers<<END_OF_NUMBERS"; [[ -z $numbers ]] || echo "$numbers"; echo "END_OF_NUMBERS"; } >> "$GITHUB_OUTPUT"
echo "Pull requests: ${numbers:-none}"
