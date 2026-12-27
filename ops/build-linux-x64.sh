#!/usr/bin/env bash
# Run from the repository root in a disposable checkout with Bun and rustup.
set -euo pipefail

version=${1:?expected release version YYYY.MDD.N}
[[ $version =~ ^[0-9]{4}\.[1-9][0-9]{2,3}\.[1-9][0-9]*$ ]] || exit 2
[[ $(uname -sm) == 'Linux x86_64' ]] || exit 2

bun install --frozen-lockfile --ignore-scripts
OMP_NATIVE_CARGO_PROFILE=ci bun run build:native

manifest=packages/utils/package.json
scratch=$(mktemp -d)
cp "$manifest" "$scratch/package.json"
trap 'cp "$scratch/package.json" "$manifest"; rm -rf "$scratch"' EXIT
jq --arg version "$version" '.version = $version' "$scratch/package.json" > "$manifest"
bun run ci:release:build-binaries --targets=linux-x64

binary=$PWD/packages/coding-agent/binaries/ompx-linux-x64
mv packages/coding-agent/binaries/omp-linux-x64 "$binary"
(
    cd "$scratch"
    export HOME="$scratch/home" XDG_DATA_HOME="$scratch/xdg"
    mkdir -p "$HOME" "$XDG_DATA_HOME"
    actual=$("$binary" --version)
    if [[ $actual != "ompx/$version" ]]; then
        echo "Expected ompx/$version, got $actual" >&2
        exit 1
    fi
    "$binary" --smoke-test
)
