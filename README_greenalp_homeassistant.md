# GreenAlp to Home Assistant MQTT

This folder contains a small bridge from GreenAlp to Home Assistant:

- `greenalp_to_mqtt.py` fetches the current GreenAlp position and publishes GPS coordinates to MQTT.
- `greenalp.env` contains GreenAlp and MQTT settings.
- `run_greenalp_to_mqtt.sh` loads `greenalp.env` and runs one update.
- `publish_homeassistant_discovery.sh` creates the MQTT `device_tracker` entity in Home Assistant.
- `homeassistant_greenalp_yaml_fallback.yaml` is a manual YAML alternative if MQTT discovery is not used.

The expected Home Assistant entity is:

```text
device_tracker.agnes_greenalp
```

The entity becomes map-ready because the script publishes a JSON payload like this:

```json
{"latitude":50.1,"longitude":14.2,"gps_accuracy":10}
```

Home Assistant's MQTT device tracker supports location from `json_attributes_topic` when the message contains `latitude`, `longitude`, and optionally `gps_accuracy`. The Map card then displays entities that have latitude and longitude attributes.

## 1. Prepare MQTT in Home Assistant

Use either an existing MQTT broker or the official Mosquitto broker add-on.

For the Mosquitto broker add-on:

1. In Home Assistant, open **Settings -> Add-ons -> Add-on Store**.
2. Install **Mosquitto broker**.
3. Start the add-on.
4. Enable **Start on boot** and **Watchdog**.
5. Open **Settings -> Devices & services**.
6. Add or confirm the **MQTT** integration.

Create or choose MQTT credentials. The examples below assume:

```text
MQTT_HOST=localhost
MQTT_PORT=1883
MQTT_USER=admin
MQTT_PASSWORD=your_password
```

Use the actual MQTT username and password from your Home Assistant setup.

## 2. Put Files in `/config/greenalp`

Copy this folder to:

```sh
/config/greenalp
```

Then enter it:

```sh
cd /config/greenalp
chmod +x run_greenalp_to_mqtt.sh publish_homeassistant_discovery.sh
```

Do not rely on `apk add` in every Home Assistant shell. Some shells have no package manager. First check what is already available:

```sh
python3 --version
which mosquitto_pub
```

`python3` is required for all modes. `mosquitto_pub` is required only when publishing to MQTT. The `--inspect` debug mode does not need `mosquitto_pub`.

## 3. Configure `greenalp.env`

Edit:

```sh
nano /config/greenalp/greenalp.env
```

Use this shape:

```sh
GREENALP_PHPSESSID=''
GREENALP_USERNAME='your_greenalp_username'
GREENALP_PASSWORD='your_greenalp_password'
GREENALP_REFRESH_SESSION_AFTER='21600'
GREENALP_GPS_ACCURACY='10'
GREENALP_CHANGED_AFTER='0'
GREENALP_STATE_FILE='/config/greenalp_session.json'

MQTT_HOST='localhost'
MQTT_PORT='1883'
MQTT_TOPIC='greenalp/agnes/location'
MQTT_USER='admin'
MQTT_PASSWORD='your_mqtt_password'
MOSQUITTO_PUB='mosquitto_pub'
```

Recommended setup:

- Fill `GREENALP_USERNAME` and `GREENALP_PASSWORD`. The script can then refresh the GreenAlp session automatically.
- Leave `GREENALP_PHPSESSID` empty unless you want to use a manually copied session.
- Keep `MQTT_TOPIC='greenalp/agnes/location'` unless you want to use a different MQTT location topic. `publish_homeassistant_discovery.sh` reads the same `MQTT_TOPIC` value from `greenalp.env`.

## 4. Test GreenAlp Fetch Without MQTT

Run:

```sh
cd /config/greenalp
set -a
. ./greenalp.env
set +a
python3 ./greenalp_to_mqtt.py --inspect
```

This prints two parts:

```text
GreenAlp response:
...raw response from GreenAlp...

MQTT payload:
{"latitude":50.1,"longitude":14.2,"gps_accuracy":10}
```

If this works, GreenAlp login/fetch is working.

Common problems:

- `GreenAlp returned the login page`: username/password/session is wrong or expired.
- `GreenAlp returned loggedIn=false`: GreenAlp rejected the session.
- `Response does not contain GreenAlp position JSON`: GreenAlp did not return the expected API response.

## 5. Create the MQTT Device Tracker Entity

Run:

```sh
cd /config/greenalp
./publish_homeassistant_discovery.sh
```

This publishes retained MQTT discovery config to:

```text
homeassistant/device_tracker/agnes_greenalp/config
```

With this config:

```json
{
  "name": "Agnes GreenAlp",
  "unique_id": "agnes_greenalp",
  "default_entity_id": "device_tracker.agnes_greenalp",
  "json_attributes_topic": "greenalp/agnes/location",
  "source_type": "gps"
}
```

Then send one real location update:

```sh
./run_greenalp_to_mqtt.sh
```

The discovery message is retained in the MQTT broker so Home Assistant can rediscover the entity after a restart. The location payload itself is not retained by this script; periodic updates are expected to refresh it.

In Home Assistant, check:

1. Open **Developer tools -> States**.
2. Search for `device_tracker.agnes_greenalp`.
3. Confirm it has attributes:
   - `latitude`
   - `longitude`
   - `gps_accuracy`

If the entity does not appear, restart Home Assistant once or reload the MQTT integration, then run `publish_homeassistant_discovery.sh` again.

## 6. Add It to a Map in Home Assistant

UI method:

1. Open the dashboard where you want the map.
2. Click **Edit dashboard**.
3. Click **Add card**.
4. Choose **Map**.
5. In **Entities**, add:

```text
device_tracker.agnes_greenalp
```

6. Save the card.

YAML card example:

```yaml
type: map
title: Agnes
auto_fit: true
hours_to_show: 12
entities:
  - device_tracker.agnes_greenalp
```

`hours_to_show` draws the previous path on the map. Use `0` if you only want the current marker.

The map marker appears only after Home Assistant has received at least one payload with `latitude` and `longitude`.

## 7. Optional: Attach Tracker to a Person

If this location should represent a person:

1. Open **Settings -> People**.
2. Select or create the person.
3. Under tracked devices, add:

```text
device_tracker.agnes_greenalp
```

Then you can put the `person.*` entity on a map too. For debugging, use the `device_tracker.agnes_greenalp` entity directly because it shows the raw tracker attributes.

## 8. Run It Periodically

The script sends one update per run. Run it every 30-60 seconds.

Option A: Home Assistant automation with `shell_command`

Add this to `/config/configuration.yaml`:

```yaml
shell_command:
  greenalp_update: /config/greenalp/run_greenalp_to_mqtt.sh
```

Then add this automation:

```yaml
alias: GreenAlp MQTT update
mode: single
trigger:
  - platform: time_pattern
    seconds: "/60"
action:
  - service: shell_command.greenalp_update
```

Restart Home Assistant after adding `shell_command`.

Option B: Cron or another scheduler

If your environment has cron or another scheduler, run:

```sh
/config/greenalp/run_greenalp_to_mqtt.sh
```

every 30-60 seconds.

## 9. Manual YAML Fallback

MQTT discovery is the recommended path. If discovery is disabled, add this to `configuration.yaml` instead:

```yaml
mqtt:
  - device_tracker:
      name: "Agnes GreenAlp"
      unique_id: "agnes_greenalp"
      default_entity_id: device_tracker.agnes_greenalp
      json_attributes_topic: "greenalp/agnes/location"
      source_type: gps
```

Restart Home Assistant, then run:

```sh
cd /config/greenalp
./run_greenalp_to_mqtt.sh
```

## 10. Debug Commands

Show raw GreenAlp response and the MQTT payload without publishing:

```sh
cd /config/greenalp
set -a
. ./greenalp.env
set +a
python3 ./greenalp_to_mqtt.py --inspect
```

Show only the MQTT payload without publishing:

```sh
cd /config/greenalp
set -a
. ./greenalp.env
set +a
python3 ./greenalp_to_mqtt.py --dry-run
```

Publish discovery again:

```sh
cd /config/greenalp
./publish_homeassistant_discovery.sh
```

Publish one real location:

```sh
cd /config/greenalp
./run_greenalp_to_mqtt.sh
```

## 11. Expected Data Flow

```text
GreenAlp
  -> greenalp_to_mqtt.py
  -> MQTT topic greenalp/agnes/location
  -> Home Assistant MQTT device_tracker
  -> device_tracker.agnes_greenalp
  -> Map card
```

If the map is empty, check in this order:

1. `python3 ./greenalp_to_mqtt.py --inspect` prints valid latitude and longitude.
2. `./publish_homeassistant_discovery.sh` succeeds.
3. `./run_greenalp_to_mqtt.sh` succeeds.
4. `device_tracker.agnes_greenalp` exists in **Developer tools -> States**.
5. The entity has `latitude` and `longitude` attributes.
6. The Map card contains `device_tracker.agnes_greenalp`.
