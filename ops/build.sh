#!/usr/bin/env bash
# Run in a disposable checkout on the target OS and architecture.
set -euo pipefail
version=${1:?expected release version YYYY.MDD.N}
target=${2:?expected platform-architecture}
[[ $version =~ ^[0-9]{4}\.[1-9][0-9]{2,3}\.[1-9][0-9]*$ ]] || exit 2
[[ $(bun -e 'process.stdout.write(process.platform+"-"+process.arch)') == "$target" ]] || exit 2
case $target in
    linux-x64|linux-arm64|darwin-x64|darwin-arm64) suffix=$target ;;
    win32-x64) suffix=windows-x64.exe ;;
    *) exit 2 ;;
esac
bun install --frozen-lockfile --ignore-scripts
OMP_NATIVE_CARGO_PROFILE=ci bun run build:native
if [[ $target == darwin-* ]]; then
    codesign --force --sign - "packages/natives/native/pi_natives.$target.node"
fi
manifest=packages/utils/package.json
scratch=$(mktemp -d)
cp "$manifest" "$scratch/package.json"
trap 'cp "$scratch/package.json" "$manifest"; rm -rf "$scratch"' EXIT
jq --arg version "$version" '.version = $version' "$scratch/package.json" > "$manifest"
bun run ci:release:build-binaries --targets="$target"
binary=$PWD/packages/coding-agent/binaries/ompx-$suffix
mv "packages/coding-agent/binaries/omp-$suffix" "$binary"
if [[ $target == darwin-* ]]; then codesign --verify --strict "$binary"; fi
(
    cd "$scratch"
    export HOME="$scratch/home" XDG_DATA_HOME="$scratch/xdg"
    mkdir -p "$HOME" "$XDG_DATA_HOME"
    if [[ $target == win32-* ]]; then export USERPROFILE="$(cygpath -w "$HOME")"; fi
    actual=$("$binary" --version)
    [[ ${actual%$'\r'} == "ompx/$version" ]] || { echo "Unexpected version: $actual"; exit 1; }
    "$binary" --smoke-test
)
