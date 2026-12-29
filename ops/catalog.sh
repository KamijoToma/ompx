#!/usr/bin/env bash
# Disposable, read-only CI job. Run the upstream compiler without maintenance secrets.
set -euo pipefail
out=${1:?output directory}
rules=packages/catalog/src/compat/rules
fork=$(git merge-base origin/main origin/patch/proxy-models)
git switch --detach upstream/main
if ! git diff --quiet "$fork" origin/patch/proxy-models -- "$rules"; then
  git diff --binary "$fork" origin/patch/proxy-models -- "$rules" | git apply --3way --index
fi
mkdir -p "$out"
git ls-files --stage -z -- "$rules" | sha256sum | cut -d' ' -f1 > "$out/inputs"
bun install --frozen-lockfile --ignore-scripts
# The compiler imports pi-utils, which loads the native addon at startup.
# This addon is used only for generation. Verification rebuilds it from source.
native=$(mktemp -d)
trap 'rm -rf "$native"' EXIT
npm install --prefix "$native" --ignore-scripts --no-audit --no-fund @oh-my-pi/pi-natives-linux-x64@19.8.16
cp "$native/node_modules/@oh-my-pi/pi-natives-linux-x64/pi_natives.linux-x64.node" packages/natives/native/
bun run gen:compat
cp "$rules.json" "$out/rules.json"
