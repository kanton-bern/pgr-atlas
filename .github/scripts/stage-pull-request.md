## What

Sets the ${STAGE} stage's ${TITLE_NAME} to `${TAG}`.

## Why

`${GIT_TAG}` is released and its image is pushed. A stage runs it only once its manifest says so.

## Changes

- `${FILE}`: `${PREVIOUS}` to `${TAG}`

## Risk and rollout

- **Rollout:** ${CHECKS} Test first: merge prod's pull request after the test stage is checked on `${TAG}`. Flux applies a merge within about ten minutes.
- **Rollout:** what `${GIT_TAG}` carries: https://github.com/${GITHUB_REPOSITORY}/compare/${GIT_PREVIOUS}...${GIT_TAG}
- **Rollback:** set the tag back to `${PREVIOUS}` and merge.

Opened by the "${GITHUB_WORKFLOW}" run of `${GIT_TAG}`. CI on this pull request waits for "Approve workflows to run".
