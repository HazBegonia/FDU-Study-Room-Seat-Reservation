#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 || "${1:-}" != /* ]]; then
  echo "Usage: $0 /absolute/path/secrets.env" >&2
  exit 2
fi

env_file=$1
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
if [[ ! -f "$env_file" ]]; then
  echo "Environment file not found: $env_file" >&2
  exit 1
fi

compose=(docker compose --project-name campus-demo --env-file "$env_file" -f "$script_dir/docker-compose.yml")
"${compose[@]}" config --quiet
"${compose[@]}" up -d --build --wait
"${compose[@]}" ps
