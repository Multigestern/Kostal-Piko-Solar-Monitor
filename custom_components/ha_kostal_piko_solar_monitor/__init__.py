from datetime import timedelta

from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr

from .const import CONF_HOST, CONF_MEASUREMENTS_URL, CONF_SCAN_INTERVAL, CONF_URL, DEFAULT_SCAN_INTERVAL, DOMAIN
from .coordinator import KostalPikoCoordinator, build_urls

PLATFORMS = ["sensor"]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up the ha_kostal_piko_solar_monitor component."""
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up ha_kostal_piko_solar_monitor from a config entry."""
    urls = build_urls(
        entry.data.get(CONF_HOST),
        entry.data.get(CONF_URL),
        entry.data.get(CONF_MEASUREMENTS_URL),
    )
    scan_interval = entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)

    coordinator = KostalPikoCoordinator(hass, entry, urls, timedelta(seconds=scan_interval))
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload the entry when its options (e.g. the poll interval) change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_config_entry_device(
    hass: HomeAssistant, config_entry: ConfigEntry, device_entry: dr.DeviceEntry
) -> bool:
    """Allow manual removal of this integration's device from the UI.

    This integration manages exactly one device per config entry and has
    no device inventory to diff against, so there is no way to tell
    automatically whether a given device is "still valid" versus stale
    (e.g. left over after the inverter's host/IP changed before a
    reconfigure). Always allowing removal lets the user clean this up
    themselves from the device page.
    """
    return True
