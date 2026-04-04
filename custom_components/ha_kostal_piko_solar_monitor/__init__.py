from homeassistant.helpers import config_validation as cv

from .const import DOMAIN

PLATFORMS = ["sensor"]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass, config):
    """Set up the ha_kostal_piko_solar_monitor component."""
    return True


async def async_setup_entry(hass, entry):
    """Set up ha_kostal_piko_solar_monitor from a config entry."""
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass, entry):
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
