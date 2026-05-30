import json
import importlib.util
from pathlib import Path
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


greenalp = load_module(
    "greenalp_component_client",
    ROOT / "custom_components" / "greenalp_tracker" / "greenalp.py",
)
mqtt_publisher = load_module(
    "greenalp_component_mqtt_publisher",
    ROOT / "custom_components" / "greenalp_tracker" / "mqtt_publisher.py",
)
const = load_module(
    "greenalp_component_const",
    ROOT / "custom_components" / "greenalp_tracker" / "const.py",
)


class GreenAlpTrackerComponentTests(unittest.TestCase):
    def test_latest_location_builds_mqtt_payload(self):
        location = greenalp.latest_location(
            {
                "loggedIn": True,
                "userdata": [
                    {
                        "lastposition": {
                            "lat": "50.1",
                            "lon": "14.2",
                            "acc": 42,
                            "speed": 3,
                            "serverTime": 123,
                        }
                    }
                ],
            },
            gps_accuracy=10,
        )

        self.assertEqual(location.latitude, 50.1)
        self.assertEqual(location.longitude, 14.2)
        self.assertEqual(location.source_accuracy, 42)
        self.assertEqual(json.loads(location.as_mqtt_payload())["gps_accuracy"], 10)

    def test_extract_json_document_rejects_login_page(self):
        with self.assertRaisesRegex(greenalp.GreenAlpError, "login page"):
            greenalp.extract_json_document('<input id="loginwidget_password" type="password">')

    def test_mqtt_config_matches_form_fields(self):
        config = mqtt_publisher.MqttConfig(
            host="core-mosquitto",
            port=1883,
            topic="greenalp/agnes/location",
            username="admin",
            password="secret",
        )

        self.assertEqual(config.host, "core-mosquitto")
        self.assertEqual(config.port, 1883)
        self.assertEqual(config.topic, "greenalp/agnes/location")

    def test_default_values_match_greenalp_env(self):
        self.assertEqual(const.DEFAULT_PHPSESSID, "")
        self.assertEqual(const.DEFAULT_USERNAME, "")
        self.assertEqual(const.DEFAULT_PASSWORD, "")
        self.assertEqual(const.DEFAULT_MQTT_USERNAME, "")
        self.assertEqual(const.DEFAULT_MQTT_PASSWORD, "")
        self.assertEqual(const.DEFAULT_MQTT_HOST, "core-mosquitto")
        self.assertEqual(const.DEFAULT_MQTT_PORT, 1883)
        self.assertEqual(const.DEFAULT_MQTT_TOPIC, "greenalp/agnes/location")


if __name__ == "__main__":
    unittest.main()
