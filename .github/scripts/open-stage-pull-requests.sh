#!/usr/bin/env bash
# Opens one pull request per Bedag stage that sets an image's release tag
# (deployment-process.md, section 5). Runs in the release job of the image's
# build workflow, after the image is pushed, so a stage is never pointed at
# an image that doesn't exist:
#   app      build-and-push.yml    "Test stage: image v1.2.3"
#   proxy    build-proxy.yml       "Test stage: proxy v0.1.5"
#   s3tools  build-s3tools.yml     "Test stage: s3tools v0.1.7"
# The pull requests are the workflow bot's, so one maintainer's approval
# merges them. A stage that runs the version already, or whose branch exists
# already, is skipped.
#
#   open-stage-pull-requests.sh proxy v0.1.5
#
# Needs GH_TOKEN, GITHUB_REPOSITORY, GITHUB_WORKFLOW and ACTOR (who pushed
# the tag; assigned to the pull requests). Pushes from a checkout of main.
set -euo pipefail

component=$1
tag=$2

[[ "$tag" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "not a release tag: $tag" >&2; exit 1; }

scripts=$(dirname "$0")
case "$component" in
  app)
    manifest=pgr-atlas/values.yaml
    title_name=image
    git_tag_prefix=""
    # The pull requests don't run the release tests again (section 5).
    checks="Merge only when the \"E2E\" and \"AppTest\" runs of tag \`${tag}\` are green."
    ;;
  proxy)
    manifest=pgr-atlas/values.yaml
    title_name=proxy
    git_tag_prefix=proxy-
    checks="Its build scanned the image (Trivy) before pushing it."
    ;;
  s3tools)
    manifest=s3-toolbox/deployment.yaml
    title_name=s3tools
    git_tag_prefix=s3tools-
    checks="Its build scanned the image (Trivy) before pushing it."
    ;;
  *) echo "unknown component: $component" >&2; exit 1 ;;
esac

gh auth setup-git
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"

for stage in test prod; do
  file="deploy/stages/${stage}/${manifest}"
  branch="release/${stage}-${git_tag_prefix}${tag}"
  title="${stage^} stage: ${title_name} ${tag}"
  if [ -n "$(git ls-remote --heads origin "$branch")" ]; then
    echo "${branch} exists already, skipped"
    continue
  fi
  previous=$("$scripts/image-tag.sh" get "$component" "$file")
  if [ "$previous" = "$tag" ]; then
    echo "${stage} runs ${title_name} ${tag} already, skipped"
    continue
  fi
  git switch --quiet --create "$branch" origin/main
  "$scripts/image-tag.sh" set "$component" "$file" "$tag"
  git commit --quiet --all --message "$title"
  git push --quiet origin "$branch"
  url=$(STAGE="$stage" TAG="$tag" PREVIOUS="$previous" FILE="$file" TITLE_NAME="$title_name" \
    GIT_TAG="${git_tag_prefix}${tag}" GIT_PREVIOUS="${git_tag_prefix}${previous}" CHECKS="$checks" \
    envsubst < "$scripts/stage-pull-request.md" \
    | gh pr create --base main --head "$branch" --title "$title" --body-file -)
  echo "${stage}: ${url}"
  # An actor that can't be assigned (a bot) must not fail the release.
  gh api --silent --method POST "repos/${GITHUB_REPOSITORY}/issues/${url##*/}/assignees" \
    -f "assignees[]=${ACTOR}" || echo "::warning::could not assign ${ACTOR}"
done
