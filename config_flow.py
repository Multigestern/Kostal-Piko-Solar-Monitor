import logging
import re
from urllib.parse import urlparse

import requests
import voluptuous as vol

from homeassistant import config_entries
from .const import ALL_XML_PATH, CONF_DEVICE_NAME, CONF_HOST, DEFAULT_NAME, DOMAIN

_LOGGER = logging.getLogger(__name__)


def _normalize_host(raw_host: str) -> str:
    host = raw_host.strip()
    if "://" in host:
        parsed = urlparse(host)
        host = parsed.netloc or parsed.path
    return host.rstrip("/")


def _fetch_device_name(host: str) -> str | None:
    url = f"http://{host}{ALL_XML_PATH}"
    response = requests.get(url, timeout=8)
    response.raise_for_status()

    match = re.search(r"<Device[^>]*Name='([^']+)'", response.text)
    if match:
        return match.group(1)
    match = re.search(r'<Device[^>]*Name="([^"]+)"', response.text)
    if match:
        return match.group(1)
    return None

class SolarMonitorConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Solar Monitor."""

    async def async_step_user(self, user_input=None):
        """Handle the initial step."""
        errors = {}

        if user_input is not None:
            host = _normalize_host(user_input[CONF_HOST])

            try:
                device_name = await self.hass.async_add_executor_job(_fetch_device_name, host)
            except requests.RequestException:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(host)
                self._abort_if_unique_id_configured()

                title = user_input.get(CONF_DEVICE_NAME) or device_name or DEFAULT_NAME
                data = {
                    CONF_HOST: host,
                    CONF_DEVICE_NAME: title,
                }
                return self.async_create_entry(title=title, data=data)

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({
                vol.Required(CONF_HOST, default="10.0.67.81"): str,
                vol.Optional(CONF_DEVICE_NAME, default=""): str,
            }),
            errors=errors,
        )