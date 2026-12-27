#!/usr/bin/env bash
# Build reproducible user packages; only the developer/CI needs Go, end users need nothing extra.
set -euo pipefail
ROOT="$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
cd "$ROOT"
command -v go >/dev/null || { echo "Go jest wymagane WYŁĄCZNIE do budowania projektu" >&2; exit 2; }
command -v zip >/dev/null || { echo "Do tworzenia ZIP wymagane jest narzędzie zip" >&2; exit 2; }
rm -rf dist/linux dist/windows
mkdir -p dist/linux/bin dist/windows/bin
go test ./...
CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build -trimpath -ldflags='-s -w' -o dist/linux/bin/anvil-saga-pl ./cmd/anvil-saga-pl
CGO_ENABLED=0 GOOS=windows GOARCH=amd64 go build -trimpath -ldflags='-s -w' -o dist/windows/bin/anvil-saga-pl.exe ./cmd/anvil-saga-pl
mkdir -p dist/linux/data dist/windows/data
cp data/translation_pl.tsv dist/linux/data/translation_pl.tsv
cp data/translation_pl.tsv dist/windows/data/translation_pl.tsv
cp install-linux.sh uninstall-linux.sh README.md dist/linux/
cp install-windows.cmd uninstall-windows.cmd README.md dist/windows/
# batch files in release archives use Windows CRLF line endings
for f in dist/windows/*.cmd; do sed -i 's/$/\r/' "$f"; done
chmod +x dist/linux/install-linux.sh dist/linux/uninstall-linux.sh dist/linux/bin/anvil-saga-pl
rm -f dist/anvil-saga-pl-linux-x64.zip dist/anvil-saga-pl-windows-x64.zip
(cd dist/linux && zip -q -r ../anvil-saga-pl-linux-x64.zip .)
(cd dist/windows && zip -q -r ../anvil-saga-pl-windows-x64.zip .)
echo "GOTOWE: dist/anvil-saga-pl-linux-x64.zip, dist/anvil-saga-pl-windows-x64.zip"
