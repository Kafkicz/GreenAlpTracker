from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import callback
from homeassistant.helpers import selector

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
    DEFAULT_CHANGED_AFTER,
    DEFAULT_GPS_ACCURACY,
    DEFAULT_MQTT_HOST,
    DEFAULT_MQTT_PORT,
    DEFAULT_MQTT_TOPIC,
    DEFAULT_NAME,
    DEFAULT_REFRESH_SESSION_AFTER,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
    DEFAULT_PHPSESSID,
    DEFAULT_USERNAME,
    DEFAULT_PASSWORD,
    DEFAULT_MQTT_USERNAME,
    DEFAULT_MQTT_PASSWORD,
)
from .greenalp import GreenAlpError, login


def _schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    defaults = defaults or {}
    return vol.Schema(
        {
            vol.Optional(CONF_PHPSESSID, default=defaults.get(CONF_PHPSESSID, DEFAULT_PHPSESSID)): str,
            vol.Optional(CONF_USERNAME, default=defaults.get(CONF_USERNAME, DEFAULT_USERNAME)): str,
            vol.Optional(CONF_PASSWORD, default=defaults.get(CONF_PASSWORD, DEFAULT_PASSWORD)): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
            ),
            vol.Required(
                CONF_REFRESH_SESSION_AFTER,
                default=defaults.get(CONF_REFRESH_SESSION_AFTER, DEFAULT_REFRESH_SESSION_AFTER),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=0, max=86400, step=60, mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Required(
                CONF_CHANGED_AFTER,
                default=defaults.get(CONF_CHANGED_AFTER, DEFAULT_CHANGED_AFTER),
            ): str,
            vol.Required(
                CONF_GPS_ACCURACY,
                default=defaults.get(CONF_GPS_ACCURACY, DEFAULT_GPS_ACCURACY),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=1, max=1000, step=1, mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Required(CONF_MQTT_HOST, default=defaults.get(CONF_MQTT_HOST, DEFAULT_MQTT_HOST)): str,
            vol.Required(CONF_MQTT_PORT, default=defaults.get(CONF_MQTT_PORT, DEFAULT_MQTT_PORT)): int,
            vol.Required(CONF_MQTT_TOPIC, default=defaults.get(CONF_MQTT_TOPIC, DEFAULT_MQTT_TOPIC)): str,
            vol.Optional(CONF_MQTT_USERNAME, default=defaults.get(CONF_MQTT_USERNAME, DEFAULT_MQTT_USERNAME)): str,
            vol.Optional(CONF_MQTT_PASSWORD, default=defaults.get(CONF_MQTT_PASSWORD, DEFAULT_MQTT_PASSWORD)): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
            ),
            vol.Required(
                CONF_UPDATE_INTERVAL,
                default=defaults.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=10, max=3600, step=10, mode=selector.NumberSelectorMode.BOX)
            ),
        }
    )


class GreenAlpConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        if user_input is not None:
            normalized_input = await self._async_normalize_input(user_input, errors)
            if not errors:
                await self.async_set_unique_id("agnes_greenalp")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=DEFAULT_NAME, data=normalized_input)

        return self.async_show_form(
            step_id="user",
            data_schema=_schema(),
            errors=errors,
        )

    async def _async_normalize_input(
        self, user_input: dict[str, Any], errors: dict[str, str]
    ) -> dict[str, Any]:
        data = dict(user_input)
        username = data.get(CONF_USERNAME, "")
        password = data.get(CONF_PASSWORD, "")

        if username and password:
            try:
                data[CONF_PHPSESSID] = await self.hass.async_add_executor_job(
                    login, username, password
                )
            except GreenAlpError:
                errors["base"] = "cannot_connect"
        elif not data.get(CONF_PHPSESSID):
            errors["base"] = "missing_session"

        return data

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return GreenAlpOptionsFlow(config_entry)


class GreenAlpOptionsFlow(config_entries.OptionsFlow):
    def __init__(self, config_entry) -> None:
        self._config_entry = config_entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        if user_input is not None:
            errors: dict[str, str] = {}
            data = dict(user_input)
            username = data.get(CONF_USERNAME, "")
            password = data.get(CONF_PASSWORD, "")
            if username and password:
                try:
                    data[CONF_PHPSESSID] = await self.hass.async_add_executor_job(
                        login, username, password
                    )
                except GreenAlpError:
                    errors["base"] = "cannot_connect"
            elif not data.get(CONF_PHPSESSID):
                errors["base"] = "missing_session"

            if not errors:
                self.hass.config_entries.async_update_entry(
                    self._config_entry,
                    data=data,
                )
                return self.async_create_entry(title="", data={})

            return self.async_show_form(
                step_id="init",
                data_schema=_schema(data),
                errors=errors,
            )

        return self.async_show_form(
            step_id="init",
            data_schema=_schema(dict(self._config_entry.data)),
        )
