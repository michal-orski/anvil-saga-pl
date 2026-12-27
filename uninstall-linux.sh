#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
if ! command -v perl >/dev/null 2>&1; then
  echo 'BŁĄD: Brak interpretera Perl. Deinstalator Linux wymaga Perla z modułami standardowymi.' >&2
  exit 2
fi
exec perl "$DIR/scripts/linux/patcher.pl" uninstall "$@"
