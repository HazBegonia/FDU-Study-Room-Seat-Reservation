#!/usr/bin/env bash
set -euo pipefail
export DOCKER_CONFIG
DOCKER_CONFIG=$(mktemp -d)
trap 'docker logout ghcr.io >/dev/null 2>&1 || true; rm -f "$DOCKER_CONFIG/config.json"; rmdir "$DOCKER_CONFIG" || true' EXIT
printf '%s' "$GH_TOKEN" | docker login ghcr.io -u "$GITHUB_ACTOR" --password-stdin
unset GH_TOKEN
prefix="ghcr.io/${GITHUB_REPOSITORY,,}"
schema=$(git rev-parse HEAD:migrations/versions)
jq -n --arg sha "$GITHUB_SHA" --arg schema "$schema" \
  '{sha: $sha, schema: $schema, images: {}}' >release.json
for service in d-common m1-seat-booking m2-room-booking m3-repair web; do
  container=$(docker compose -f deploy/docker/docker-compose.yml ps -q "$service")
  image=$(docker inspect --format '{{.Image}}' "$container")
  repo="$prefix/$service"
  ref="$repo:$GITHUB_SHA-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
  docker tag "$image" "$ref"
  docker push "$ref"
  pinned=$(docker image inspect "$ref" --format '{{json .RepoDigests}}' |
    jq -er --arg prefix "$repo@" '[.[] | select(startswith($prefix))] | unique | if length == 1 then .[0] else error("ambiguous digest") end')
  jq --arg svc "$service" --arg ref "$pinned" '.images[$svc]=$ref' release.json >release.tmp
  mv release.tmp release.json
done
echo '### Tested images' >>"$GITHUB_STEP_SUMMARY"
jq -r '.images[] | "- `" + . + "`"' release.json >>"$GITHUB_STEP_SUMMARY"
