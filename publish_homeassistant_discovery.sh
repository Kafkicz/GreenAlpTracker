#!/usr/bin/env sh
set -eu

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"

set -a
. "$SCRIPT_DIR/greenalp.env"
set +a

mosquitto_pub \
  -h "$MQTT_HOST" \
  -p "$MQTT_PORT" \
  -u "$MQTT_USER" \
  -P "$MQTT_PASSWORD" \
  -t 'homeassistant/device_tracker/agnes_greenalp/config' \
  -m '{"name":"Agnes GreenAlp","unique_id":"agnes_greenalp","json_attributes_topic":"greenalp/agnes/location","source_type":"gps"}'
