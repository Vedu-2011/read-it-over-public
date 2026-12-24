#!/bin/bash
# Brings a newer engine into the release branch and rebuilds everything made from it: the browser bundle, the baked
# New York page, the How page data, the practice reports, the site's numbers, the extension zip. Then runs every check.
#
#   bash scripts/refresh-engine.sh                 # all of it, from origin/next
#   bash scripts/refresh-engine.sh all <git ref>   # all of it, from another branch or commit
#   bash scripts/refresh-engine.sh pull|build|check [git ref]   # one part (to carry on after a stop)
#   bash scripts/refresh-engine.sh code|browser                 # one half of the checks: tests and build, or the browser tests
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

# Parts that don't need each other run side by side. Before each one it looks at how busy the computer is, and waits for
# the part it just started when there is no room for another (this Mac is shared).
CORES="$(sysctl -n hw.ncpu 2>/dev/null || echo 4)"
names=(); pids=()
part() { # part <name> <load per core that is too much> <command...>
  local name="$1" most="$2"; shift 2
  "$@" > "$TMP/$name.log" 2>&1 & names+=("$name"); pids+=($!)
  sleep 5
  if uptime | sed 's/.*averages*: *//' | awk -v c="$CORES" -v m="$most" '{ exit !($1 + 0 > m * c) }'; then wait "${pids[${#pids[@]}-1]}" || true; fi
}
finish() {
  local i bad=0
  for i in "${!pids[@]}"; do
    if wait "${pids[$i]}"; then echo "${names[$i]}: ok"; grep -E "passed|Tests " "$TMP/${names[$i]}.log" | tail -1 || true
    else echo "${names[$i]}: FAILED"; tail -40 "$TMP/${names[$i]}.log"; bad=1; fi
  done
  names=(); pids=()
  [ "$bad" = 0 ] || exit 1
}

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
  # Each one writes its own files.
  part dev-table 1 "$PY" -B -m engine.dev.dev_table
  part worksheets 1 "$PY" -B -m bench.worksheets_report
  part plain-claude 1 "$PY" -B -m engine.dev.plain_ai score
  part tagged 1 "$PY" -B -m engine.dev.tagged_practice --next "$TMP/before"
  finish

  say "5. the site's numbers"
  node web/scripts/evidence-numbers.mjs | tee "$TMP/moved.txt"

  say "6. extension zip"
  (cd extension && npm run --silent zip)
  mkdir -p web/public/downloads
  cp extension/release/read-it-over-extension.zip web/public/downloads/

  say "what changed on disk"
  git status --short
}

web_static() { cd web && npx tsc --noEmit && npm run --silent lint && npx vitest run --maxWorkers=2; }
# two halves, each with its own server and its own results folder
web_browser() { cd web && PORT="$((3120 + $1))" npx playwright test --workers=1 --shard="$1/2" --output="test-results/half-$1"; }
extension_browser() { cd extension && npm test -- --workers=1; }

code() {
  local n=0 f a=() b=()
  say "7. engine and scoring tests, types, lint, unit tests"
  node web/scripts/evidence-numbers.mjs --check
  for f in tests/engine/test_*.py; do if [ $((n++ % 2)) = 0 ]; then a+=("$f"); else b+=("$f"); fi; done
  part engine-1 2 "$PY" -B -m pytest -q -p no:cacheprovider "${a[@]}"
  # test_snap_boxes needs pymupdf, which is not in the environment.
  part engine-2 2 "$PY" -B -m pytest -q -p no:cacheprovider "${b[@]}" bench --ignore=bench/test_snap_boxes.py
  part web-static 2 web_static
  finish

  say "8. the extension zip on the site is the one these files make, and the website builds"
  (cd extension && npm run --silent zip)
  cmp extension/release/read-it-over-extension.zip web/public/downloads/read-it-over-extension.zip || { echo "The zip is old. Run: bash scripts/refresh-engine.sh build $REF"; exit 1; }
  (cd web && npm run --silent build)

}

browser() {
  say "9. in a browser: accessibility, keyboard, reduced motion, file privacy, layer memory, and the extension"
  part web-browser-1 2 web_browser 1
  part web-browser-2 2 web_browser 2
  part extension-browser 2 extension_browser
  finish
}

next_steps() {
  say "All checks passed. Now:"
  cat <<'NEXT'
  1. If step 5 said a number moved, change the same number in README.md and submission/ (the site reads it by itself).
     README.md and docs/evidence/RELEASE-CHECK.md also say how many engine tests pass (step 7 printed it).
  2. git status --short, then git add -u plus any new file you mean to keep, then git commit -m "Refresh: newer engine" && git push origin release
  3. cd web && ~/Hackathons/shared/netlify-preview.sh read-it-over release
  4. BASE_URL=https://release--read-it-over-previews.netlify.app npx playwright test --workers=1
NEXT
}

case "$PART" in
  all) pull; build; code; browser; next_steps ;;
  check) code; browser; next_steps ;;
  pull|build|code|browser) "$PART" ;;
  *) echo "usage: bash scripts/refresh-engine.sh [all|pull|build|check|code|browser] [git ref]"; exit 2 ;;
esac
