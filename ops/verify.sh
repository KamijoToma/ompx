#!/usr/bin/env bash
set -euo pipefail
if [[ ${TRIAL:-false} == true ]]; then
    for file in rex.ts request.ts; do
        bun build --target=bun --no-bundle "packages/coding-agent/src/subprocess/terminal-launch/$file" --outdir "$RUNNER_TEMP/compiled"
    done
    exit 0
fi
bash ops/build.sh "$(date -u +%Y.%-m%d).$GITHUB_RUN_NUMBER" linux-x64
bun run gen:compat
git diff --exit-code HEAD -- packages/catalog/src/compat/rules.json
jq -er '.[].tests[]' ops/patches.json > "$RUNNER_TEMP/tests"
mapfile -t tests < "$RUNNER_TEMP/tests"
test "${#tests[@]}" -gt 0
for file in "${tests[@]}"; do test -f "$file"; done
bun test "${tests[@]}"
