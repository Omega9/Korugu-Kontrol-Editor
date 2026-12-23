#!/usr/bin/env bash
# Run the Korugu CLI from the project folder, e.g.: ./korugu-cli.sh info
set -e
cd "$(dirname "$(readlink -f "$0")")"
exec "${PYTHON:-python3}" -m korugu "$@"
