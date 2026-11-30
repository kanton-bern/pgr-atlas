#!/usr/bin/env bash
# Reads or sets the release tag one stage runs of an image:
#   app, proxy  pgr-atlas/values.yaml: the `tag:` line that follows
#               `repository: .../pgr-atlas` or `repository: .../pgr-atlas-proxy`
#   s3tools     s3-toolbox/deployment.yaml: the `image: .../pgr-atlas-s3tools:<tag>` line
# Fails unless exactly one line matches (get) or changes (set).
#
#   image-tag.sh get proxy deploy/stages/test/pgr-atlas/values.yaml
#   image-tag.sh set app deploy/stages/test/pgr-atlas/values.yaml v0.8.8
set -euo pipefail

mode=$1
component=$2
file=$3
tag=${4:-}

case "$component" in
  app) image=pgr-atlas ;;
  proxy) image=pgr-atlas-proxy ;;
  s3tools) image=pgr-atlas-s3tools ;;
  *) echo "unknown component: $component" >&2; exit 1 ;;
esac

# Prints file $1 with the tag set (set), or only its current tag (get).
rewrite() {
  awk -v mode="$mode" -v image="$image" -v tag="$tag" '
    function found(quoted_tag) {
      if (mode == "get") {
        value = $0
        if (quoted_tag) { sub(/^[^"]*"/, "", value); sub(/".*$/, "", value) }
        else sub(/^.*:/, "", value)
        print value
      } else if (quoted_tag) sub(/"[^"]*"/, "\"" tag "\"")
      else sub(/:[^:]*$/, ":" tag)
    }
    $0 ~ ("repository: .*/" image "$") { armed = 1 }
    armed && /^[[:space:]]*tag: "/ { found(1); armed = 0 }
    $0 ~ ("^[[:space:]]*image: .*/" image ":") { found(0) }
    mode == "set" { print }
  ' "$1"
}

case "$mode" in
  get)
    current=$(rewrite "$file")
    [ "$(printf '%s\n' "$current" | grep -c .)" -eq 1 ] \
      || { echo "$file: expected one $component tag, found: ${current:-none}" >&2; exit 1; }
    echo "$current"
    ;;
  set)
    [[ "$tag" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "not a release tag: $tag" >&2; exit 1; }
    before=$(mktemp)
    cp "$file" "$before"
    rewrite "$before" > "$file"
    changed=$(diff "$before" "$file" | grep -c '^>' || true)
    rm -f "$before"
    [ "$changed" -eq 1 ] || { echo "$file: expected 1 changed line, got $changed" >&2; exit 1; }
    ;;
  *) echo "usage: image-tag.sh get|set <app|proxy|s3tools> <file> [tag]" >&2; exit 1 ;;
esac
