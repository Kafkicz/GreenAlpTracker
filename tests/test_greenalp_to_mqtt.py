import contextlib
import io
import json
import os
import unittest
from unittest import mock
from pathlib import Path

from greenalp_to_mqtt import (
    LOGIN_POST_URL,
    GreenAlpError,
    build_mqtt_payload,
    extract_json_document,
    latest_location,
    main,
)


class GreenAlpToMqttTests(unittest.TestCase):
    def test_extract_json_document_from_curl_output(self):
        response_file = Path(__file__).resolve().parents[1] / "response.txt"

        data = extract_json_document(
            response_file.read_text(encoding="utf-8", errors="replace")
        )

        self.assertIs(data["loggedIn"], True)
        self.assertEqual(data["resultCode"], "ok")

    def test_extract_json_document_rejects_login_page(self):
        login_page = """
        <html>
          <script type="application/ld+json">
          {
            "@context": "https://schema.org",
            "@type": "SoftwareApplication",
            "name": "Greenalp Real-Time GPS Tracker"
          }
          </script>
        </html>
        """

        with self.assertRaisesRegex(GreenAlpError, "GreenAlp position JSON"):
            extract_json_document(login_page)

    def test_login_posts_to_authenticate_endpoint(self):
        self.assertTrue(LOGIN_POST_URL.endswith("/authenticate.php"))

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

    def test_inspect_prints_response_and_payload_without_publishing(self):
        raw_response = json.dumps(
            {
                "loggedIn": True,
                "userdata": [
                    {
                        "lastposition": {
                            "lat": 50.1,
                            "lon": 14.2,
                            "acc": 100,
                            "speed": 0,
                        }
                    }
                ],
                "resultCode": "ok",
            }
        )

        stdout = io.StringIO()
        with mock.patch.dict(os.environ, {}, clear=True), mock.patch(
            "greenalp_to_mqtt.fetch_response_with_session", return_value=raw_response
        ), mock.patch("greenalp_to_mqtt.publish_mqtt") as publish:
            with contextlib.redirect_stdout(stdout):
                main(["--inspect", "--gps-accuracy", "10"])

        output = stdout.getvalue()
        self.assertIn("GreenAlp response:", output)
        self.assertIn(raw_response, output)
        self.assertIn("MQTT payload:", output)
        self.assertIn('{"latitude":50.1,"longitude":14.2,"gps_accuracy":10}', output)
        publish.assert_not_called()


if __name__ == "__main__":
    unittest.main()
