"""Data update coordinator for the Kostal Piko Solar Monitor integration."""

import logging
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import timedelta

from aiohttp import ClientError, ClientTimeout

from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    ALL_XML_PATH,
    CONSECUTIVE_FAILURES_BEFORE_UNAVAILABLE,
    DERIVED_SENSOR_UNITS,
    DOMAIN,
    MEASUREMENTS_XML_PATH,
)

_LOGGER = logging.getLogger(__name__)


@dataclass
class MeasurementMetadata:
    unit: str | None = None


@dataclass
class DeviceMetadata:
    name: str | None = None
    serial_number: str | None = None
    manufacturer: str | None = None
    model: str | None = None
    sw_version: str | None = None
    hw_version: str | None = None


@dataclass
class SolarMonitorPollData:
    """One successfully parsed snapshot of the inverter's XML data."""

    measurements: dict = field(default_factory=dict)
    metadata: dict = field(default_factory=dict)
    device: DeviceMetadata = field(default_factory=DeviceMetadata)
    device_name: str | None = None
    last_source_url: str | None = None


def _safe_float(value):
    if value in (None, "", "nan"):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def normalize_host(host: str | None) -> str | None:
    if not host:
        return None
    host = host.strip()
    host = re.sub(r"^https?://", "", host)
    return host.rstrip("/")


def build_urls(host: str | None, url: str | None, measurements_url: str | None) -> list[str]:
    if host:
        normalized_host = normalize_host(host)
        return [
            f"http://{normalized_host}{ALL_XML_PATH}",
            f"http://{normalized_host}{MEASUREMENTS_XML_PATH}",
        ]

    urls = []
    if url:
        urls.append(url)
    if measurements_url:
        urls.append(measurements_url)
    return urls


def parse_device_metadata(device: ET.Element) -> DeviceMetadata:
    """Parse the <Device>'s <Versions> section into DeviceMetadata.

    Shared by the coordinator and the config flow so both agree on what
    identifies a physical inverter (notably the serial number).
    """
    software_versions = []
    versions = device.find("Versions")
    if versions is not None:
        for software in versions.findall("Software"):
            software_device = software.attrib.get("Device")
            software_name = software.attrib.get("Name")
            version = software.attrib.get("Version")
            if software_device and software_name and version:
                software_versions.append(f"{software_device} {software_name} {version}")

    hw_versions = []
    if versions is not None:
        for hardware in versions.findall("Hardware"):
            hardware_device = hardware.attrib.get("Device")
            version = hardware.attrib.get("Version")
            if hardware_device and version:
                hw_versions.append(f"{hardware_device} {version}")

    return DeviceMetadata(
        name=device.attrib.get("Name"),
        serial_number=device.attrib.get("Serial") or device.attrib.get("OEMSerial"),
        manufacturer="KOSTAL",
        model=device.attrib.get("Name") or device.attrib.get("Type"),
        sw_version=", ".join(software_versions) if software_versions else None,
        hw_version=", ".join(hw_versions) if hw_versions else None,
    )


class KostalPikoCoordinator(DataUpdateCoordinator[SolarMonitorPollData]):
    """Fetch and parse data from the Solar Monitor's XML interface."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        urls: list[str],
        update_interval: timedelta,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=update_interval,
        )
        self._urls = [u for u in urls if u]
        self._session = async_get_clientsession(hass)
        # Number of polls in a row that failed to reach any configured URL.
        # Entities only go unavailable once this crosses
        # CONSECUTIVE_FAILURES_BEFORE_UNAVAILABLE, so a single dropped
        # request doesn't flip every sensor to "unavailable".
        self._consecutive_failures = 0
        # Battery power sign tracking carries over between polls, so it
        # lives on the coordinator (one instance per config entry, same as
        # the data it tracks).
        self._battery_power_sign = 1
        self._last_battery_soc = None

    def _derive_measurements(self, raw_measurements: dict) -> dict:
        derived = {}

        battery_soc = _safe_float(raw_measurements.get("BMS_BAT_SoC"))
        if battery_soc is not None:
            derived["BatteryStateOfCharge"] = battery_soc

        bms_power = _safe_float(raw_measurements.get("BMS_BAT_Power"))
        if bms_power is None:
            bms_power = _safe_float(raw_measurements.get("BDC_BAT_Power"))
        if bms_power is not None:
            if battery_soc is not None and self._last_battery_soc is not None:
                soc_delta = battery_soc - self._last_battery_soc
                # Update sign only when trend and power are meaningful.
                if abs(soc_delta) >= 0.05 and abs(bms_power) >= 20:
                    if soc_delta < 0:
                        self._battery_power_sign = -1 if bms_power > 0 else 1
                    else:
                        self._battery_power_sign = 1 if bms_power > 0 else -1

            normalized_battery_power = bms_power * self._battery_power_sign
            derived["BatteryChargingPower"] = max(normalized_battery_power, 0.0)
            derived["BatteryDischargingPower"] = max(-normalized_battery_power, 0.0)

        if battery_soc is not None:
            self._last_battery_soc = battery_soc

        grid_consumed = _safe_float(raw_measurements.get("GridConsumedPower"))
        grid_injected = _safe_float(raw_measurements.get("GridInjectedPower"))
        grid_power = _safe_float(raw_measurements.get("GridPower"))

        if grid_consumed is not None:
            derived["GridImportPower"] = max(grid_consumed, 0.0)
        if grid_injected is not None:
            derived["GridExportPower"] = max(grid_injected, 0.0)

        # Fallback if dedicated import/export channels are empty.
        if grid_power is not None:
            derived.setdefault("GridImportPower", max(grid_power, 0.0))
            derived.setdefault("GridExportPower", max(-grid_power, 0.0))

        ac_power = _safe_float(raw_measurements.get("AC_Power"))
        if ac_power is None:
            ac_power = _safe_float(raw_measurements.get("AC_Power_fast"))
        if ac_power is not None:
            derived["SolarProductionPower"] = max(ac_power, 0.0)

        own_consumed = _safe_float(raw_measurements.get("OwnConsumedPower"))
        if own_consumed is not None:
            derived["HouseConsumptionPower"] = max(own_consumed, 0.0)
        elif (
            derived.get("SolarProductionPower") is not None
            and derived.get("GridImportPower") is not None
            and derived.get("GridExportPower") is not None
        ):
            # Approximation when OwnConsumedPower is not provided.
            derived["HouseConsumptionPower"] = max(
                derived["SolarProductionPower"] + derived["GridImportPower"] - derived["GridExportPower"],
                0.0,
            )

        return derived

    async def _async_update_data(self) -> SolarMonitorPollData:
        for url in self._urls:
            try:
                async with self._session.get(url, timeout=ClientTimeout(total=8)) as response:
                    if response.status != 200:
                        _LOGGER.warning("Error fetching data from %s, status code: %s", url, response.status)
                        continue
                    text = await response.text()
            except (ClientError, TimeoutError) as ex:
                _LOGGER.warning("Error fetching data from %s: %s", url, ex)
                continue

            try:
                root = ET.fromstring(text)
            except ET.ParseError as ex:
                _LOGGER.warning("Error parsing XML from %s: %s", url, ex)
                continue

            device = root.find("Device")
            if device is None:
                _LOGGER.warning("No 'Device' section found in XML from %s.", url)
                continue

            device_metadata = parse_device_metadata(device)

            parsed_measurements: dict = {}
            parsed_metadata: dict = {}

            measurements = device.find("Measurements")
            if measurements is not None:
                for measurement in measurements.findall("Measurement"):
                    measurement_type = measurement.attrib.get("Type")
                    if not measurement_type:
                        continue

                    unit = measurement.attrib.get("Unit")
                    raw_value = measurement.attrib.get("Value")
                    numeric_value = _safe_float(raw_value)
                    # Non-numeric values (status/enum fields) are kept as
                    # text instead of being discarded, so their sensor
                    # isn't permanently "unknown". A genuinely absent
                    # Value attribute still becomes None, same as before.
                    value = numeric_value if numeric_value is not None else (raw_value or None)

                    parsed_measurements[measurement_type] = value
                    parsed_metadata[measurement_type] = MeasurementMetadata(unit=unit)

            yields = device.find("Yields")
            if yields is not None:
                for yield_elem in yields.findall("Yield"):
                    yield_type = yield_elem.attrib.get("Type")
                    slot = yield_elem.attrib.get("Slot")
                    unit = yield_elem.attrib.get("Unit")
                    value_elem = yield_elem.find("YieldValue")

                    if not yield_type or value_elem is None:
                        continue

                    value = _safe_float(value_elem.attrib.get("Value"))
                    output_unit = unit
                    if value is not None and unit == "Wh":
                        value = value / 1000
                        output_unit = "kWh"

                    key = f"{yield_type}_Yield"
                    parsed_measurements[key] = value
                    parsed_metadata[key] = MeasurementMetadata(unit=output_unit)

                    if slot:
                        slot_key = f"{yield_type}_{slot}_Yield"
                        parsed_measurements[slot_key] = value
                        parsed_metadata[slot_key] = MeasurementMetadata(unit=output_unit)

            derived = self._derive_measurements(parsed_measurements)
            parsed_measurements.update(derived)
            for key in derived:
                parsed_metadata[key] = MeasurementMetadata(unit=DERIVED_SENSOR_UNITS.get(key))

            self._consecutive_failures = 0
            return SolarMonitorPollData(
                measurements=parsed_measurements,
                metadata=parsed_metadata,
                device=device_metadata,
                device_name=device.attrib.get("Name"),
                last_source_url=url,
            )

        self._consecutive_failures += 1
        if self.data is not None and self._consecutive_failures < CONSECUTIVE_FAILURES_BEFORE_UNAVAILABLE:
            # Tolerate a couple of transient misses: keep the last known
            # snapshot instead of immediately flipping every sensor to
            # "unavailable".
            _LOGGER.warning(
                "Poll failed (%s/%s), keeping last known values",
                self._consecutive_failures,
                CONSECUTIVE_FAILURES_BEFORE_UNAVAILABLE,
            )
            return self.data

        raise UpdateFailed("Could not fetch valid solar monitor data from any configured URL.")
