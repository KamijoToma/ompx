#!/usr/bin/env bash
# Run from a trusted OMP-X checkout. The public key ships with that checkout.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
key=$root/packages/coding-agent/src/cli/ompx-release.pem
repo=KamijoToma/ompx
bin=${OMPX_INSTALL_DIR:-$HOME/.local/bin}
channel=stable
case ${1:-} in
  --nightly) channel=nightly ;;
  --stable|--binary|'') ;;
  --uninstall)
    [[ ! -L $bin/ompx ]] || exit 1
    rm -f -- "$bin/ompx"
    exit 0 ;;
  *) echo 'Usage: bash scripts/install.sh [--stable|--nightly|--uninstall]' >&2; exit 2 ;;
esac
[[ $# -le 1 && $(uname -sm) == 'Linux x86_64' && -s $key ]] || exit 2
mkdir -p "$bin"
[[ ! -L $bin/ompx ]] || { echo 'Refusing to replace a symlink' >&2; exit 1; }
work=$(mktemp -d "$bin/.ompx-install.XXXXXXXX")
trap 'rm -rf "$work"' EXIT
download() {
  if command -v gh >/dev/null && gh auth status >/dev/null 2>&1; then
    gh release download "$1" -R "$repo" -p "$2" -O "$work/$2"
  else
    curl --proto '=https' --proto-redir '=https' -fsSL "https://github.com/$repo/releases/download/$1/$2" -o "$work/$2"
  fi
}
download "channel-$channel" index.json
download "channel-$channel" index.sig
openssl dgst -sha256 -verify "$key" -signature "$work/index.sig" "$work/index.json"
version=$(jq -er --arg channel "$channel" 'select(.product == "ompx" and .channel == $channel and .assets["linux-x64"].file == "ompx-linux-x64") | .version' "$work/index.json")
[[ $version =~ ^[0-9]{4}\.[1-9][0-9]{2,3}\.[1-9][0-9]*$ ]] || exit 1
sha=$(jq -er '.assets["linux-x64"].sha256' "$work/index.json")
[[ $sha =~ ^[0-9a-f]{64}$ ]] || exit 1
download "v$version" ompx-linux-x64
(cd "$work" && echo "$sha  ompx-linux-x64" | sha256sum --check -)
chmod 755 "$work/ompx-linux-x64"
[[ $("$work/ompx-linux-x64" --version) == "ompx/$version" ]] || exit 1
mv -T "$work/ompx-linux-x64" "$bin/ompx"
printf 'Installed OMP-X %s at %s/ompx\n' "$version" "$bin"
