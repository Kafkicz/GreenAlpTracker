from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class MqttConfig:
    host: str
    port: int
    topic: str
    username: str
    password: str


def publish(config: MqttConfig, payload: str) -> None:
    import paho.mqtt.client as mqtt

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    if config.username:
        client.username_pw_set(config.username, config.password or None)
    client.connect(config.host, int(config.port), keepalive=30)
    client.loop_start()
    try:
        result = client.publish(config.topic, payload, qos=0, retain=False)
        result.wait_for_publish(timeout=10)
        if result.rc != mqtt.MQTT_ERR_SUCCESS:
            raise RuntimeError(f"MQTT publish failed with code {result.rc}")
    finally:
        client.loop_stop()
        client.disconnect()
