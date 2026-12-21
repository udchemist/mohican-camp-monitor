#!/usr/bin/env bash
# Load / save the monitor's memory (state/ folder) on the `monitor-state` branch.
# The branch always holds a single commit (history lives inside state.json),
# so the repository never grows large.
#   state.sh load   -> download state into ./state (or start empty)
#   state.sh save   -> upload ./state if anything changed
set -euo pipefail
BRANCH=monitor-state
REMOTE="https://x-access-token:${GITHUB_TOKEN}@github.com/${GITHUB_REPOSITORY}.git"

case "${1:-}" in
  load)
    rm -rf state
    if git ls-remote --exit-code --heads "$REMOTE" "$BRANCH" >/dev/null 2>&1; then
      git clone --quiet --depth 1 --branch "$BRANCH" "$REMOTE" state
      echo "Loaded saved state."
    else
      mkdir -p state
      echo "No saved state yet — starting fresh (normal on the very first run)."
    fi
    ;;
  save)
    cd state
    if [ -d .git ] && [ -z "$(git status --porcelain)" ]; then
      echo "State unchanged — nothing to save."
      exit 0
    fi
    rm -rf .git
    git init --quiet
    git checkout --quiet -b "$BRANCH"
    git add -A
    git -c user.name="camp-monitor-bot" -c user.email="camp-monitor-bot@users.noreply.github.com" \
        commit --quiet -m "Monitor state $(date -u +%Y-%m-%dT%H:%MZ)"
    git push --quiet --force "$REMOTE" "$BRANCH"
    echo "State saved."
    ;;
  *)
    echo "usage: state.sh load|save" >&2
    exit 2
    ;;
esac
