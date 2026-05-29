# GreenAlp to Home Assistant MQTT

Files:

- `greenalp_to_mqtt.py` fetches GreenAlp JSON, extracts `lastposition.lat/lon`, and publishes MQTT JSON.
- `greenalp.env` contains runtime configuration.
- `run_greenalp_to_mqtt.sh` runs one update.
- `publish_homeassistant_discovery.sh` creates the MQTT `device_tracker` entity in Home Assistant.
- `homeassistant_greenalp_yaml_fallback.yaml` is a manual YAML alternative if MQTT discovery is not used.

Install/use inside Home Assistant shell:

```sh
apk add --no-cache mosquitto-clients python3
chmod +x run_greenalp_to_mqtt.sh publish_homeassistant_discovery.sh
./publish_homeassistant_discovery.sh
./run_greenalp_to_mqtt.sh
```

For periodic updates, run `run_greenalp_to_mqtt.sh` every 30-60 seconds from cron, an HA shell command automation, or any scheduler you already use.

Session refresh:

- With only `GREENALP_PHPSESSID`, the script uses that session until GreenAlp rejects it.
- If `GREENALP_USERNAME` and `GREENALP_PASSWORD` are filled, the script refreshes the session before fetch every `GREENALP_REFRESH_SESSION_AFTER` seconds and also retries login after a failed session.
- GreenAlp login uses the website's challenge flow: `MD5(challenge + MD5(password))`.
