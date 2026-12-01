#!/bin/sh
# Downloads the released OSS and PRO Centrifugo binaries named in maintainers/centrifugo/versions.json into
# tools/.bin/ (used by CI). Locally you can instead point the checks at binaries you built from the release tags:
#   CENTRIFUGO_OSS_BIN=... CENTRIFUGO_PRO_BIN=... python3 tools/centrifugo/check_config_refs.py
set -eu
cd "$(dirname "$0")/../.."
ver() { python3 -c "import json;print(json.load(open('maintainers/centrifugo/versions.json'))['components']['$1']['verified'].lstrip('v'))"; }
os=$(uname -s | tr '[:upper:]' '[:lower:]')
arch=$(uname -m); case "$arch" in x86_64) arch=amd64 ;; aarch64|arm64) arch=arm64 ;; esac
mkdir -p tools/.bin
for edition in centrifugo centrifugo-pro; do
  v=$(ver "$edition")
  out="tools/.bin/$edition"
  url="https://github.com/centrifugal/$edition/releases/download/v$v/${edition}_${v}_${os}_${arch}.tar.gz"
  tmp=$(mktemp -d)
  echo "fetch $url"
  curl -fsSL "$url" | tar -xz -C "$tmp"
  mv "$tmp/centrifugo" "$out"
  rm -rf "$tmp"
  "$out" version
done
