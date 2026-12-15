#!/usr/bin/env bash
set -euo pipefail

app=${1:?existing Compose directory required}
project=${2:?existing Compose project name required}
state=${STATE_DIRECTORY:-/var/lib/sox-trader-deploy}
repo="$state/repo.git"
github=https://github.com/Kohxax/SOX_Trader.git
workflow=https://api.github.com/repos/Kohxax/SOX_Trader/actions/workflows/ci.yml/runs

exec 9>"$state/lock"
flock -n 9 || exit 0

compose() {
  local slot=$1
  shift
  local base=(-p "$project" --env-file "$app/.env")
  if [[ $slot == existing ]]; then
    docker compose "${base[@]}" -f "$app/compose.yaml" "$@"
  else
    docker compose "${base[@]}" -f "$state/$slot/compose.yaml" \
      -f "$state/$slot/deploy-images.yaml" "$@"
  fi
}

start() {
  local slot=$1
  compose "$slot" up --no-build --wait --wait-timeout 120 || return
  local address
  address=$(compose "$slot" port web 80) || return
  local path
  for path in / /api/state; do
    curl --noproxy '*' --fail --silent --show-error --retry 15 --retry-all-errors \
      --retry-delay 2 --max-time 5 --output /dev/null "http://$address$path" || return
  done
  compose "$slot" ps --services --status running | grep -Fx engine
}

active=existing
deployed=
if [[ -f $state/active ]]; then
  read -r active deployed < "$state/active"
fi

if [[ -f $state/pending ]]; then
  read -r pending < "$state/pending"
  if [[ $pending != "$deployed" ]]; then
    echo "Restoring the previous deployment after an interrupted update"
    start "$active"
  fi
  rm -f "$state/pending"
fi

[[ -d $repo ]] || git init --bare "$repo"
git --git-dir="$repo" fetch --quiet "$github" refs/heads/main
sha=$(git --git-dir="$repo" rev-parse FETCH_HEAD)
[[ $sha != "$deployed" ]] || exit 0

run=$(curl --fail --silent --show-error --max-time 20 -G "$workflow" \
  --data-urlencode branch=main --data-urlencode "head_sha=$sha" \
  --data-urlencode status=success --data-urlencode per_page=1 |
  python3 -c 'import json, sys
runs = json.load(sys.stdin)["workflow_runs"]
if runs:
    run = runs[0]
    if run["head_sha"] == sys.argv[1] and run["event"] in ("push", "workflow_dispatch"):
        print(str(run["id"]) + "." + str(run["run_attempt"]))' "$sha")
[[ -n $run ]] || exit 0
[[ $(cat "$state/failed" 2>/dev/null || true) != "$sha $run" ]] || exit 0

slot=a
[[ $active != a ]] || slot=b
release="$state/$slot"
rm -rf -- "$release"
mkdir -- "$release"
git --git-dir="$repo" archive "$sha" | tar -x -C "$release"

cat > "$release/deploy-images.yaml" <<EOF
services:
  api:
    image: ${project}-api:deploy-$slot
  engine:
    image: ${project}-engine:deploy-$slot
  web:
    image: ${project}-web:deploy-$slot
EOF

echo "Deploying $sha (GitHub Actions run $run)"
if ! compose "$slot" build; then
  echo "$sha $run" > "$state/failed"
  exit 1
fi

printf '%s\n' "$sha" > "$state/pending"
if ! start "$slot"; then
  echo "Health check failed for $sha. Restoring the previous deployment."
  echo "$sha $run" > "$state/failed"
  start "$active"
  rm -f "$state/pending"
  exit 1
fi

printf '%s %s\n' "$slot" "$sha" > "$state/active.next"
mv -f "$state/active.next" "$state/active"
rm -f "$state/pending" "$state/failed"
echo "Deployed $sha. Web, API and engine checks passed."
