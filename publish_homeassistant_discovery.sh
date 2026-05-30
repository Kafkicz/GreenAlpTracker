#!/usr/bin/env sh
set -eu

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"

set -a
. "$SCRIPT_DIR/greenalp.env"
set +a

DISCOVERY_PAYLOAD="$(printf '{"name":"Agnes GreenAlp","unique_id":"agnes_greenalp","default_entity_id":"device_tracker.agnes_greenalp","json_attributes_topic":"%s","source_type":"gps"}' "$MQTT_TOPIC")"

"$MOSQUITTO_PUB" \
  -h "$MQTT_HOST" \
  -p "$MQTT_PORT" \
  -u "$MQTT_USER" \
  -P "$MQTT_PASSWORD" \
  -r \
  -t 'homeassistant/device_tracker/agnes_greenalp/config' \
  -m "$DISCOVERY_PAYLOAD"
