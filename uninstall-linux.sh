#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
EXEC="$SCRIPT_DIR/bin/anvil-saga-pl"
if [[ ! -x "$EXEC" ]]; then
  echo "BŁĄD: Brakuje programu $EXEC" >&2
  echo "Pobierz kompletne wydanie Linux z GitHub Releases (nie samo archiwum kodu źródłowego)." >&2
  exit 2
fi
exec "$EXEC" uninstall "$@"
