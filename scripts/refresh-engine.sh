#!/bin/bash
# Brings a newer engine into the release branch and rebuilds everything made from it: the browser bundle, the baked
# New York page, the How page data, the practice reports, the site's numbers, the extension zip. Then runs every check.
#
#   bash scripts/refresh-engine.sh                 # all of it, from origin/next
#   bash scripts/refresh-engine.sh all <git ref>   # all of it, from another branch or commit
#   bash scripts/refresh-engine.sh pull|build|check [git ref]   # one part (to carry on after a stop)
#
# It stops at the first thing that fails and changes nothing on the internet: no push, no publish, no paid call.
# It never opens a frozen file: every report below reads practice files only, and refuses the others.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
PART="${1:-all}"
REF="${2:-origin/next}"
PY="${PY:-$HOME/Hackathons/ForgeHacks/.venv/bin/python}"
BEFORE_TAGS=1e0ab0f   # the last engine that could not write into tagged pages: the "before" in tagged-practice.json
export PYTHONDONTWRITEBYTECODE=1
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
say() { printf '\n== %s\n' "$*"; }

pull() {
  say "1. merge $REF"
  [ -z "$(git status --porcelain)" ] || { echo "This folder has changes that are not committed. Commit them first."; exit 1; }
  [ "$(git branch --show-current)" != main ] || { echo "Not on main. Use the release branch."; exit 1; }
  git fetch -q origin
  # The work log is joined line by line (.gitattributes), so only a real clash stops here.
  if ! git merge --no-ff -m "Merge $REF ($(git rev-parse --short "$REF")) into release" "$REF"; then
    echo "The merge clashes in these files. Keep the engine from $REF, fix the rest, commit, then run: bash scripts/refresh-engine.sh build $REF"
    git diff --name-only --diff-filter=U
    exit 1
  fi
}

build() {
  say "2. the engine in this folder is the one from $REF"
  git diff --quiet "$REF" -- engine ':!engine/dev' || { echo "engine/ is not the same as in $REF:"; git diff --stat "$REF" -- engine ':!engine/dev'; exit 1; }

  say "3. browser bundle, baked New York page, How page data"
  (cd web && node scripts/sync-engine.mjs "$REF")
  (cd web/public && "$PY" -B ../scripts/bake-sample.py)
  "$PY" -B web/scripts/how-story.py

  say "4. practice reports (offline, free)"
  mkdir -p "$TMP/before" && git archive "$BEFORE_TAGS" engine | tar -x -C "$TMP/before"
  # Each one writes its own files, so they run side by side.
  local names=() pids=() bad=0 i
  report() { local n="$1"; shift; "$PY" -B -m "$@" > "$TMP/$n.log" 2>&1 & names+=("$n"); pids+=($!); }
  report dev-table engine.dev.dev_table
  report worksheets bench.worksheets_report
  report plain-claude engine.dev.plain_ai score
  report tagged engine.dev.tagged_practice --next "$TMP/before"
  for i in "${!pids[@]}"; do
    if wait "${pids[$i]}"; then echo "${names[$i]}: done"; else echo "${names[$i]}: FAILED"; tail -20 "$TMP/${names[$i]}.log"; bad=1; fi
  done
  [ "$bad" = 0 ] || exit 1

  say "5. the site's numbers"
  node web/scripts/evidence-numbers.mjs | tee "$TMP/moved.txt"

  say "6. extension zip"
  (cd extension && npm run --silent zip)
  mkdir -p web/public/downloads
  cp extension/release/read-it-over-extension.zip web/public/downloads/

  say "what changed on disk"
  git status --short
}

check() {
  say "7. engine and scoring tests"
  # test_snap_boxes needs pymupdf, which is not in the environment.
  "$PY" -B -m pytest -q -p no:cacheprovider --ignore=bench/test_snap_boxes.py | tail -4
  say "8. website: numbers, types, lint, unit tests, build"
  node web/scripts/evidence-numbers.mjs --check
  (cd web && npx tsc --noEmit && npm run --silent lint && npx vitest run --maxWorkers=2 && npm run --silent build)
  say "9. website in a browser: accessibility, keyboard, reduced motion, file privacy, layer memory"
  (cd web && npx playwright test --workers=1)
  say "10. extension in a browser"
  (cd extension && npm test -- --workers=1)
  say "All checks passed. Now:"
  cat <<'NEXT'
  1. If step 5 said a number moved, change the same number in README.md and submission/ (the site reads it by itself).
  2. git add -A && git commit -m "Refresh: newer engine" && git push origin release
  3. cd web && ~/Hackathons/shared/netlify-preview.sh read-it-over release
  4. BASE_URL=https://release--read-it-over-previews.netlify.app npx playwright test --workers=1
NEXT
}

case "$PART" in
  all) pull; build; check ;;
  pull|build|check) "$PART" ;;
  *) echo "usage: bash scripts/refresh-engine.sh [all|pull|build|check] [git ref]"; exit 2 ;;
esac
