import logging
import xml.etree.ElementTree as ET
from urllib.parse import urlparse

import requests
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback

from .const import (
    ALL_XML_PATH,
    CONF_DEVICE_NAME,
    CONF_HOST,
    CONF_SCAN_INTERVAL,
    DEFAULT_NAME,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)
from .coordinator import DeviceMetadata, parse_device_metadata

_LOGGER = logging.getLogger(__name__)


def _normalize_host(raw_host: str) -> str:
    host = raw_host.strip()
    if "://" in host:
        parsed = urlparse(host)
        host = parsed.netloc or parsed.path
    return host.rstrip("/")


def _fetch_device_metadata(host: str) -> DeviceMetadata:
    url = f"http://{host}{ALL_XML_PATH}"
    response = requests.get(url, timeout=8)
    response.raise_for_status()

    root = ET.fromstring(response.text)
    device = root.find("Device")
    if device is None:
        return DeviceMetadata()
    return parse_device_metadata(device)


SCHEMA = vol.Schema({
    vol.Required(CONF_HOST, default=""): str,
    vol.Optional(CONF_DEVICE_NAME, default=""): str,
})


class SolarMonitorConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Solar Monitor."""

    async def _async_validate(self, user_input: dict, errors: dict):
        host = _normalize_host(user_input[CONF_HOST])
        try:
            device = await self.hass.async_add_executor_job(_fetch_device_metadata, host)
        except (requests.RequestException, ET.ParseError):
            errors["base"] = "cannot_connect"
            return host, None
        return host, device

    async def async_step_user(self, user_input=None):
        """Handle the initial step."""
        errors = {}

        if user_input is not None:
            host, device = await self._async_validate(user_input, errors)

            if not errors:
                serial_number = device.serial_number if device else None
                if serial_number:
                    await self.async_set_unique_id(serial_number)
                else:
                    _LOGGER.warning(
                        "Inverter at %s does not report a serial number; "
                        "falling back to the host address as unique id",
                        host,
                    )
                    await self.async_set_unique_id(host)
                self._abort_if_unique_id_configured()

                title = user_input.get(CONF_DEVICE_NAME) or (device.name if device else None) or DEFAULT_NAME
                data = {
                    CONF_HOST: host,
                    CONF_DEVICE_NAME: title,
                }
                return self.async_create_entry(title=title, data=data)

        return self.async_show_form(
            step_id="user",
            data_schema=SCHEMA,
            errors=errors,
        )

    async def async_step_reconfigure(self, user_input=None):
        """Let the user update the host/IP of an existing entry.

        Keeps the same config entry (and therefore the same device and
        entity history) instead of creating a duplicate entry/device the
        way re-adding the integration from scratch would.
        """
        errors = {}
        entry = self._get_reconfigure_entry()

        if user_input is not None:
            host, device = await self._async_validate(user_input, errors)

            if not errors:
                serial_number = device.serial_number if device else None
                if serial_number:
                    await self.async_set_unique_id(serial_number)
                    # Aborts if this host now belongs to a different
                    # physical inverter than the one this entry tracks,
                    # so a reconfigure can't silently reassign history.
                    self._abort_if_unique_id_mismatch()

                title = (
                    user_input.get(CONF_DEVICE_NAME)
                    or (device.name if device else None)
                    or entry.data.get(CONF_DEVICE_NAME)
                    or DEFAULT_NAME
                )
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates={
                        CONF_HOST: host,
                        CONF_DEVICE_NAME: title,
                    },
                )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema({
                vol.Required(CONF_HOST, default=entry.data.get(CONF_HOST, "")): str,
                vol.Optional(CONF_DEVICE_NAME, default=entry.data.get(CONF_DEVICE_NAME, "")): str,
            }),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return SolarMonitorOptionsFlow()


class SolarMonitorOptionsFlow(config_entries.OptionsFlow):
    """Handle options for Solar Monitor (poll interval)."""

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({
                vol.Optional(
                    CONF_SCAN_INTERVAL,
                    default=self.config_entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                ): vol.All(vol.Coerce(int), vol.Range(min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL)),
            }),
        )
