#!/usr/bin/env sh
set -eu

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"

set -a
. "$SCRIPT_DIR/greenalp.env"
set +a

python3 "$SCRIPT_DIR/greenalp_to_mqtt.py"
