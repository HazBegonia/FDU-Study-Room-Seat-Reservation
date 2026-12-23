#!/usr/bin/env bash
# Invoked from a service directory after pytest-cov has collected all of app/.
set -euo pipefail
base=${DIFF_BASE:-}
if [[ -z "$base" || "$base" == 0000000000000000000000000000000000000000 ]]; then
  base=$(git merge-base HEAD origin/main || git hash-object -t tree /dev/null)
fi
[[ "$base" =~ ^[0-9a-f]{40}$ ]]
export DIFF_BASE="$base"
coverage json -q -o - | python -c '
import json, os, re, subprocess, sys

report = {k.replace(os.sep, "/"): v for k, v in json.load(sys.stdin)["files"].items()}
changed = subprocess.check_output(
    ["git", "diff", "--relative", "--no-renames", "--diff-filter=AM", "--name-only",
     "-z", os.environ["DIFF_BASE"], "HEAD", "--", "app/"]
).decode().split("\0")
covered = total = 0
for path in changed:
    if not path.endswith(".py"):
        continue
    lines = report[path]
    diff = subprocess.check_output(
        ["git", "diff", "--no-renames", "--unified=0", os.environ["DIFF_BASE"],
         "HEAD", "--", path], text=True)
    added = set()
    for start, count in re.findall(r"^@@ -[0-9,]+ \+(\d+)(?:,(\d+))? @@", diff, re.M):
        added.update(range(int(start), int(start) + int(count or 1)))
    hits = len(added.intersection(lines["executed_lines"]))
    covered += hits
    total += hits + len(added.intersection(lines["missing_lines"]))
print(f"Changed executable lines covered: {covered}/{total}")
if covered * 100 < total * 70:
    sys.exit("Changed-line coverage below 70%")
'
