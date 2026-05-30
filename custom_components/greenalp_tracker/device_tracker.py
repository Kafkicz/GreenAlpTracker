from __future__ import annotations

from homeassistant.components.device_tracker import SourceType, TrackerEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER, MODEL


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([GreenAlpTrackerEntity(entry)])


class GreenAlpTrackerEntity(CoordinatorEntity, TrackerEntity):
    _attr_has_entity_name = True
    _attr_name = None
    _attr_translation_key = "tracker"

    def __init__(self, entry: ConfigEntry) -> None:
        super().__init__(entry.runtime_data.coordinator)
        self._entry = entry
        self._attr_unique_id = f"{entry.unique_id}_tracker"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id or entry.entry_id)},
            manufacturer=MANUFACTURER,
            model=MODEL,
            name=entry.title,
        )

    @property
    def latitude(self):
        return self.coordinator.data.latitude if self.coordinator.data else None

    @property
    def longitude(self):
        return self.coordinator.data.longitude if self.coordinator.data else None

    @property
    def location_accuracy(self):
        return self.coordinator.data.gps_accuracy if self.coordinator.data else None

    @property
    def source_type(self):
        return SourceType.GPS

    @property
    def extra_state_attributes(self):
        location = self.coordinator.data
        if location is None:
            return {}
        return {
            "source_accuracy": location.source_accuracy,
            "speed": location.speed,
            "server_time": location.server_time,
            "mqtt_topic": self._entry.data.get("mqtt_topic"),
        }
