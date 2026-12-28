#!/usr/bin/env bash
set -euo pipefail
repo=KamijoToma/ompx
bin=${OMPX_INSTALL_DIR:-$HOME/.local/bin}
channel=nightly
case ${1:-} in
  --nightly) channel=nightly ;;
  --stable) channel=stable ;;
  --binary|'') ;;
  --uninstall)
    [[ ! -L $bin/ompx ]] || exit 1
    rm -f -- "$bin/ompx" "$bin/ompx.channel"
    exit 0 ;;
  *) echo 'Usage: bash scripts/install.sh [--stable|--nightly|--uninstall]' >&2; exit 2 ;;
esac
[[ $# -le 1 ]] || exit 2
case $(uname -sm) in
  'Linux x86_64') host=linux-x64 ;;
  'Linux aarch64'|'Linux arm64') host=linux-arm64 ;;
  'Darwin x86_64') host=darwin-x64 ;;
  'Darwin arm64') host=darwin-arm64 ;;
  *) echo 'Unsupported platform' >&2; exit 2 ;;
esac
file=ompx-$host
mkdir -p "$bin"
[[ ! -L $bin/ompx ]] || { echo 'Refusing to replace a symlink' >&2; exit 1; }
work=$(mktemp -d "$bin/.ompx-install.XXXXXXXX")
trap 'rm -rf "$work"' EXIT
key=$work/key.pem
cat > "$key" <<'PEM'
-----BEGIN PUBLIC KEY-----
MIIBojANBgkqhkiG9w0BAQEFAAOCAY8AMIIBigKCAYEArfjDD7aItNw19V6QsYbh
PN2RFurRAQzFtFxuzBp8TQfwfVwyltGa1So6aKLqQMYyFW0kroMytNKzzRpEiY2J
iUszjqPR4c/qAhL45sN8yt+9tZP8y+kDyQWuk9o8u5rcMrOJAJImjypnulYpZvtb
uf5GWYfljGZ7VmeSTSZ2I2N/5mr+TnKhrojP64wSH+6oK8inm/3xMPTYTgiTCvef
ImHwcgrFkdJFIg9BO1JzEKFxgtf3wspKp8m0fdqourg7ZruAwqRL2smguWE4JZRZ
Z+rTW6hBL6bZH3l6SASkAtBNMifBVdrTbqhEMT+JQY+AbtjKb7afHLG/QI+JCoWP
EsCO5PV6GRqDBI740AbmzqO9qu4fZM4WgtjoVvlYUzBYuRq15ucOYejYGWhRTFGx
moj8KgMvN/U0icc0SdfyOWzVDMSce3bfpmlHY6KpppIcJ7uywPCLQn5IXRDaaJYa
aVZKFhuKr5Rh3ddvpLChnnp2pK1lIQamKh6mpVN6Ca7fAgMBAAE=
-----END PUBLIC KEY-----
PEM
download() {
  if command -v gh >/dev/null && gh auth status >/dev/null 2>&1; then
    gh release download "$1" -R "$repo" -p "$2" -O "$work/$2"
  else
    curl --proto '=https' --proto-redir '=https' -fsSL "https://github.com/$repo/releases/download/$1/$2" -o "$work/$2"
  fi
}
if ! download "channel-$channel" index.json 2>"$work/error"; then
  if [[ $channel == stable ]] && grep -q '404' "$work/error"; then
    echo 'OMPX Stable is unavailable. Try --nightly.' >&2
  else
    cat "$work/error" >&2
  fi
  exit 1
fi
download "channel-$channel" index.sig
openssl dgst -sha256 -verify "$key" -signature "$work/index.sig" "$work/index.json"
version=$(jq -er --arg channel "$channel" --arg host "$host" --arg file "$file" 'select(.product == "ompx" and .channel == $channel and .assets[$host].file == $file) | .version' "$work/index.json")
[[ $version =~ ^[0-9]{4}\.[1-9][0-9]{2,3}\.[1-9][0-9]*$ ]] || exit 1
sha=$(jq -er --arg host "$host" '.assets[$host].sha256' "$work/index.json")
[[ $sha =~ ^[0-9a-f]{64}$ ]] || exit 1
download "v$version" "$file"
actual=$(openssl dgst -sha256 "$work/$file")
[[ ${actual##* } == "$sha" ]] || { echo 'SHA-256 mismatch' >&2; exit 1; }
chmod 755 "$work/$file"
[[ $("$work/$file" --version) == "ompx/$version" ]] || exit 1
[[ ! -d $bin/ompx && ! -d $bin/ompx.channel && ! -L $bin/ompx.channel ]] || exit 1
printf '%s\n' "$channel" > "$work/ompx.channel"
mv -f "$work/$file" "$bin/ompx"
mv -f "$work/ompx.channel" "$bin/ompx.channel"
printf 'Installed OMPX %s at %s/ompx\n' "$version" "$bin"
