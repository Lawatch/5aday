# pull-request-target-fix

GitHub blocks `pull_request_target` by default in public repositories since December 2, 2026. This tool finds the workflows that stopped, says which are safe to re-allow, and gives the fix for each.

**[Check a repository](https://lawatch.github.io/5aday/projets/pull-request-target-fix/)**: nothing to install, no account.

## The `find-prs` action

A `workflow_run` started by a fork has an empty `pull_requests` list. This action finds the open pull requests with that exact commit as head. It returns all of them when one branch targets both `main` and a release branch. It uses no checkout and no artifact, so nothing the fork wrote is trusted.

```yaml
on:
  workflow_run:
    workflows: [PR signal]
    types: [completed]
permissions:
  pull-requests: write
jobs:
  label:
    if: github.event.workflow_run.event == 'pull_request'
    runs-on: ubuntu-latest
    steps:
      - id: prs
        uses: lawatch/5aday/projets/pull-request-target-fix/find-prs@89c66860ed33b24dbe589983bc7f65dca65083f6
      - if: steps.prs.outputs.numbers != ''
        run: for n in $NUMBERS; do gh pr edit "$n" --add-label triage; done
        env:
          GH_TOKEN: ${{ github.token }}
          GH_REPO: ${{ github.repository }}
          NUMBERS: ${{ steps.prs.outputs.numbers }}
```

`numbers` is empty when a newer commit replaced this one, or when the pull request is closed.

## Limits

- It reads the workflow text. It cannot see what third-party actions or called workflows do.
- An organization policy can also apply: check Policy insights in the repository settings.

Tests: `node --test projets/pull-request-target-fix/test.js`
