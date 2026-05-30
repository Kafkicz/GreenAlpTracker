from __future__ import annotations

from datetime import timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_CHANGED_AFTER,
    CONF_GPS_ACCURACY,
    CONF_MQTT_HOST,
    CONF_MQTT_PASSWORD,
    CONF_MQTT_PORT,
    CONF_MQTT_TOPIC,
    CONF_MQTT_USERNAME,
    CONF_PHPSESSID,
    CONF_REFRESH_SESSION_AFTER,
    CONF_UPDATE_INTERVAL,
    DOMAIN,
)
from .greenalp import GreenAlpClient, GreenAlpError
from .mqtt_publisher import MqttConfig, publish

PLATFORMS = [Platform.DEVICE_TRACKER]
_LOGGER = logging.getLogger(__name__)


class GreenAlpRuntimeData:
    def __init__(
        self,
        coordinator: DataUpdateCoordinator,
        client: GreenAlpClient,
        mqtt_config: MqttConfig,
    ) -> None:
        self.coordinator = coordinator
        self.client = client
        self.mqtt_config = mqtt_config


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    data = entry.data
    client = GreenAlpClient(
        phpsessid=data.get(CONF_PHPSESSID, ""),
        username=data.get(CONF_USERNAME, ""),
        password=data.get(CONF_PASSWORD, ""),
        changed_after=data[CONF_CHANGED_AFTER],
        refresh_session_after=data[CONF_REFRESH_SESSION_AFTER],
        gps_accuracy=data[CONF_GPS_ACCURACY],
    )
    mqtt_config = MqttConfig(
        host=data[CONF_MQTT_HOST],
        port=data[CONF_MQTT_PORT],
        topic=data[CONF_MQTT_TOPIC],
        username=data.get(CONF_MQTT_USERNAME, ""),
        password=data.get(CONF_MQTT_PASSWORD, ""),
    )

    async def async_update_data():
        try:
            location = await hass.async_add_executor_job(client.fetch_location)
            await hass.async_add_executor_job(publish, mqtt_config, location.as_mqtt_payload())
            if client.phpsessid != entry.data.get(CONF_PHPSESSID, ""):
                hass.config_entries.async_update_entry(
                    entry,
                    data={**entry.data, CONF_PHPSESSID: client.phpsessid},
                )
            return location
        except GreenAlpError as exc:
            raise UpdateFailed(str(exc)) from exc
        except Exception as exc:
            _LOGGER.exception("GreenAlp update failed")
            raise UpdateFailed(str(exc)) from exc

    coordinator = DataUpdateCoordinator(
        hass,
        _LOGGER,
        name=entry.title,
        update_method=async_update_data,
        update_interval=timedelta(seconds=data[CONF_UPDATE_INTERVAL]),
    )
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = GreenAlpRuntimeData(coordinator, client, mqtt_config)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
