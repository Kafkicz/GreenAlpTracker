import json
import unittest
from pathlib import Path

from greenalp_to_mqtt import build_mqtt_payload, extract_json_document, latest_location


class GreenAlpToMqttTests(unittest.TestCase):
    def test_extract_json_document_from_curl_output(self):
        response_file = Path(__file__).resolve().parents[1] / "response.txt"

        data = extract_json_document(
            response_file.read_text(encoding="utf-8", errors="replace")
        )

        self.assertIs(data["loggedIn"], True)
        self.assertEqual(data["resultCode"], "ok")

    def test_latest_location_prefers_lastposition(self):
        data = {
            "loggedIn": True,
            "userdata": [
                {
                    "trackpoints": [{"lat": 1.0, "lon": 2.0, "acc": 55}],
                    "lastposition": {"lat": 50.1, "lon": 14.2, "acc": 100, "speed": 0},
                }
            ],
        }

        location = latest_location(data)

        self.assertEqual(location["latitude"], 50.1)
        self.assertEqual(location["longitude"], 14.2)
        self.assertEqual(location["source_accuracy"], 100)

    def test_build_mqtt_payload_uses_configured_gps_accuracy(self):
        location = {"latitude": 50.1, "longitude": 14.2, "source_accuracy": 100}

        payload = build_mqtt_payload(location, gps_accuracy=10)

        self.assertEqual(
            json.loads(payload),
            {
                "latitude": 50.1,
                "longitude": 14.2,
                "gps_accuracy": 10,
            },
        )


if __name__ == "__main__":
    unittest.main()
